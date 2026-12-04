"""AF-20261203-15 (g): alpha's non-fund one-day closes below 0.65x since 2021 with no factor, liquid that day.
Looks each up in TEJ (paced, stops at the first refusal). Read-only. Run from bharat_alpha/ with U set."""
import csv, datetime as dt, os, sys, time
import psycopg, requests
c = psycopg.connect(os.environ['U'].rsplit('/', 1)[0] + '/bharat_alpha'); c.read_only = True
c.execute("set statement_timeout='500s'")
rows = c.execute("""with x as (select b.instrument_id, b.trade_date, b.series, b.close::float8 c, b.open::float8 o, lag(b.close::float8) over w pc,
   avg(b.turnover_inr::float8) over (partition by instrument_id order by trade_date rows 19 preceding) adt from alpha.daily_bar b window w as (partition by instrument_id order by trade_date))
 select x.instrument_id, (select symbol from alpha.symbol_history h where h.instrument_id=x.instrument_id and x.trade_date >= h.valid_from order by valid_from desc limit 1) sym,
        x.trade_date, x.c/x.pc, x.o/x.pc
 from x join alpha.instrument i using (instrument_id) left join alpha.adjustment a on a.instrument_id=x.instrument_id and a.ex_date=x.trade_date
 where x.trade_date>='2021-01-01' and x.c<0.65*x.pc and a.instrument_id is null and coalesce(left(i.isin,3),'')<>'INF'
   and x.c>=10 and x.adt>=1e7 and x.series in ('EQ','BE','BZ') order by 3""").fetchall()
out = csv.writer(open(sys.argv[1], 'w', newline='', encoding='utf-8'))
out.writerow(['instrument_id', 'symbol', 'date', 'close_ratio', 'open_ratio', 'tej_type', 'tej_ex', 'tej_subject', 'tej_ratio'])
for iid, sym, d, cr, orr in rows:
    r = requests.get(f'https://api.tejhq.dev/v1/actions/{sym}', timeout=30, headers={'User-Agent': 'research-client'})
    if r.status_code in (403, 429):
        print('TEJ refused', r.status_code, 'at', sym); break
    near = [x for x in (r.json().get('data') or []) if x.get('type') != 'dividend' and abs((dt.date.fromisoformat(x['ex_date']) - d).days) <= 5] if r.ok else []
    for x in near or [{}]:
        ratio = x.get('ratio') or (f"{x.get('face_value_from')}->{x.get('face_value_to')}" if x.get('face_value_from') else x.get('bonus_ratio'))
        out.writerow([iid, sym, d, round(cr, 4), round(orr, 4), x.get('type'), x.get('ex_date'), (x.get('raw_subject') or '')[:60], ratio])
    print(sym, d, round(cr, 3), [(x.get('type'), x.get('ex_date')) for x in near], flush=True)
    time.sleep(2.5)
