"""AF-20261203-15 (g): factors for alpha's legacy-era one-day falls that TEJ declares as a split, bonus or
demerger on that exact date, under any symbol the instrument has carried. Factor: product of TEJ's distinct split (to/from face value) and bonus
(den/(num+den)) ratios; a demerger uses the ex-date open / last close (the rule bharat_intel's declared seams
and alpha's native demergers use). Kept only if the adjusted ex-date close stays inside NSE's widest price
band (+-20%, +0.5% rounding). Inserts source 'tej_action', never overwrites. Preview unless --apply.
Run from bharat_alpha/ with U set:  python ../research/out/af-20261203-07/tej_factors_alpha.py [--apply]"""
import csv, datetime as dt, os, sys, time
import psycopg, requests

BAND = (0.795, 1.205)
apply = "--apply" in sys.argv
rows = {}
for r in csv.DictReader(open('../research/out/af-20261203-07/legacy_falls_tej.csv', encoding='utf-8')):
    if r['date'] < '2026-09-29' and not r['symbol'].endswith(('-RE', '-RE1')):
        rows[(int(r['instrument_id']), r['symbol'], r['date'])] = (float(r['close_ratio']), float(r['open_ratio']))
c = psycopg.connect(os.environ['U'].rsplit('/', 1)[0] + '/bharat_alpha')
out, cache = [], {}
for (iid, sym, d), (cr, orr) in sorted(rows.items(), key=lambda x: x[0][2]):
    names = [x[0] for x in c.execute("SELECT symbol FROM alpha.symbol_history WHERE instrument_id = %s", (iid,))]
    for n in names:   # TEJ files an action under the symbol it carries today (MINDAIND -> UNOMINDA)
        if n not in cache:
            cache[n] = requests.get(f'https://api.tejhq.dev/v1/actions/{n}', timeout=30,
                                    headers={'User-Agent': 'research-client'}).json().get('data') or []
            time.sleep(2.5)
    acts = {(a['type'], a.get('ratio_num'), a.get('ratio_den'), a.get('face_value_from'), a.get('face_value_to'))
            for n in names for a in cache[n] if a['ex_date'] == d and a['type'] in ('split', 'bonus', 'demerger')}
    f, why = 1.0, []
    for t, n, den, fr, to in acts:
        if t == 'split' and fr and to:
            f *= to / fr; why.append(f'split {fr}->{to}')
        elif t == 'bonus' and n and den:
            f *= den / (n + den); why.append(f'bonus {n}:{den}')
        elif t == 'demerger':
            f *= orr; why.append('demerger open')
        else:
            why.append(f'{t} no ratio')
    ok = why and all('no ratio' not in w for w in why) and BAND[0] <= cr / f <= BAND[1]
    print(f"{sym:12s} {d} raw {cr:.4f} factor {f:.4f} adjusted move {cr / f - 1:+.1%} {'+'.join(sorted(set(why)))} {'KEEP' if ok else 'SKIP'}")
    if ok:
        out.append((iid, d, f))
if apply:
    with c.cursor() as cur:
        n = 0
        for iid, d, f in out:
            cur.execute("INSERT INTO alpha.adjustment (instrument_id, ex_date, factor, source) VALUES (%s, %s, %s, 'tej_action') "
                        "ON CONFLICT (instrument_id, ex_date) DO NOTHING", (iid, d, f))
            n += cur.rowcount
    c.commit()
    print('inserted', n)
print('keep', len(out), 'of', len(rows))
