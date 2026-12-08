"""
Safe batch UPDATE against a compressed TimescaleDB hypertable (stock_ohlcv, intraday_ohlcv).

A predicate-wide UPDATE/DELETE against either of these tables forces Timescale to decompress
every chunk it might touch before it can apply the write -- on stock_ohlcv that has hit
"tuple decompression limit exceeded" at 2.2M tuples, and even short of that limit it
permanently destroys the chunk's compression ratio once decompressed. The fix (set the
decompression-limit override to unlimited for this transaction, then update by explicit
(symbol, date) key so only the chunks actually touched decompress) was, until now, a
tribal-knowledge comment repeated by hand at each of its two call sites (ohlcv_quality.py,
data_integrity_repair.py) rather than an enforced code path -- exactly the gap a new writer
against either table has no way to discover except by hitting the limit in production first.

Callers must not leave unrelated writes pending: a deadlock rolls back the transaction,
and only the current keyed batch is replayed.
"""
import time
from typing import Callable, Sequence, Tuple, Optional

# A keyed UPDATE can lose a deadlock to TimescaleDB's own compression policy, which takes an
# AccessExclusiveLock on each chunk it compresses (ohlcv_quality.py, 2026-12-08). The policy moves
# on, and the keyed UPDATEs are idempotent, so the rolled-back transaction is replayed.
DEADLOCK_ATTEMPTS = 3


def _is_deadlock(exc: BaseException) -> bool:
    orig = getattr(exc, "orig", exc)
    return getattr(orig, "pgcode", None) == "40P01" or getattr(orig, "sqlstate", None) == "40P01"


def _in_transaction(conn, work: Callable[[], None]) -> None:
    for attempt in range(1, DEADLOCK_ATTEMPTS + 1):
        try:
            # SET is transactional, so it is re-issued after every rollback.
            conn.execute("SET timescaledb.max_tuples_decompressed_per_dml_transaction = 0")
            work()
            conn.commit()
            return
        except Exception as exc:
            if not _is_deadlock(exc) or attempt == DEADLOCK_ATTEMPTS:
                raise
            conn.rollback()
            print(f"[hypertable_safe_write] deadlock (attempt {attempt}/{DEADLOCK_ATTEMPTS}); replaying")
            time.sleep(2.0 * attempt)


def safe_keyed_update(conn, sql: str, params_list: Sequence[Tuple], *,
                       batch_size: Optional[int] = None) -> int:
    """Apply `sql` (an UPDATE with ? placeholders, e.g.
    "UPDATE stock_ohlcv SET is_suspect=1 WHERE symbol=? AND date=?") once per tuple in
    `params_list`, against a compressed hypertable, without ever attempting a predicate-wide
    write. Returns the number of rows submitted (not necessarily the number matched).

    `batch_size=None` (the default) submits every row in a single executemany + one commit --
    matches ohlcv_quality.py's original unbatched call exactly. Pass an explicit batch_size to
    commit incrementally instead -- matches data_integrity_repair.py's original 50-row-batch
    loop, useful when the write set is large enough that holding one long transaction open is
    itself undesirable.
    """
    if not params_list:
        return 0

    items = list(params_list)
    if batch_size is None:
        _in_transaction(conn, lambda: conn.executemany(sql, items))
        return len(items)

    done = 0
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]

        def _apply(batch=batch):
            for params in batch:
                conn.execute(sql, params)

        _in_transaction(conn, _apply)
        done += len(batch)
    return done
