"""Parsed rows -> clean events: fills missing symbols by company name, follows renames, drops repeats. events.py <ev.csv> <ref dir> <px.pkl> <out.pkl>. Counts only."""
import csv, re, sys, difflib
import pandas as pd
ev = pd.read_csv(sys.argv[1], dtype=str, keep_default_na=False); ref = sys.argv[2]
px = pd.read_pickle(sys.argv[3])[['date', 'symbol']]; span = px.groupby('symbol').date.agg(['min', 'max']); known = set(span.index)
def norm(s):
    s = re.sub(r'\(.*?\)', ' ', s.lower()).replace('&', ' and '); s = re.sub(r'[^a-z0-9 ]', '', s)
    return re.sub(r'\s+', ' ', re.sub(r'\b(ltd|limited|the|co|company|corporation|corp|india|of|and)\b', ' ', s)).strip()
names = {}
for r in csv.reader(open(ref + '/EQUITY_L.csv', encoding='utf8', errors='replace')): names.setdefault(norm(r[1]), r[0].strip())
for r in csv.reader(open(ref + '/namechange.csv', encoding='utf8', errors='replace')):
    if len(r) >= 3: names.setdefault(norm(r[1]), r[0].strip()); names.setdefault(norm(r[2]), r[0].strip())
for s, n in ev[ev.symbol != ''][['symbol', 'name']].itertuples(index=False): names[norm(n)] = s
names.update({norm(k): v for k, v in {'Glaxo Smithkline Consumer': 'GSKCONS', 'Pipavav Defence and Offshore Engineering': 'PIPAVAVDOC', 'Pipavav Shipyard Ltd.': 'PIPAVAVYD', 'Sesa Goa Ltd.': 'SESAGOA'}.items()})
chg = []
for r in csv.reader(open(ref + '/symbolchange.csv', encoding='utf8', errors='replace')):
    if len(r) >= 4 and re.match(r'\d', r[-1].strip()):
        chg.append((pd.to_datetime(r[-1].strip(), format='%d-%b-%Y').strftime('%Y-%m-%d'), r[-3].strip(), r[-2].strip()))
        if len(r) == 4: names.setdefault(norm(r[0]), r[2].strip())
ev = ev[~ev['index'].isin(['other', 'none'])].copy(); ev.loc[(ev.file == 'ind_prs23012015.pdf') & (ev['index'] != 'NIFTY MIDCAP 50'), 'effective'] = '2015-02-02'   # one release, two dates
blank = ev.symbol == ''; miss = []
def find(n):
    k = norm(n)
    if k in names: return names[k]
    c = difflib.get_close_matches(k, names, 1, .9)
    if not c: miss.append(n); return ''
    fuzzy.append((n, names[c[0]])); return names[c[0]]
fuzzy = []; ev.loc[blank, 'symbol'] = ev.name[blank].map(find)
print('rows', len(ev), 'without a symbol', int(blank.sum()), 'unresolved', sorted(set(miss)), '\nfuzzy', sorted(set(fuzzy)))
# rename map: old -> new when the old symbol stops and the new one starts around the change date
day = lambda a, b: abs((pd.Timestamp(a) - pd.Timestamp(b)).days)
hop = {o: n for d, o, n in sorted(chg) if o in known and n in known and o != n and day(span['max'][o], d) <= 15 and day(span['min'][n], d) <= 15}
def cur(s, k=0): return cur(hop[s], k + 1) if s in hop and k < 8 else s
pd.Series({s: cur(s) for s in hop}).to_pickle(sys.argv[4] + '.renames')
chain = {o: n for d, o, n in chg}
def fix(s):   # a release may print a symbol that is newer or older than the price file's
    if s in known: return cur(s)
    t = chain.get(s); return cur(t) if t in known else s
ev['sym'] = ev.symbol.map(fix); un = ev[~ev.sym.isin(known)]; print('symbols without any price', un.symbol.nunique(), sorted(un.symbol.unique())[:60])
ev['ann'] = ev[['listed', 'pdf_date']].apply(lambda r: max(x for x in r if x) if abs((pd.Timestamp(r.listed) - pd.Timestamp(r.pdf_date or r.listed)).days) < 20 else r.pdf_date, axis=1)
def stamp(f):
    m = re.search(r'prs(\d\d)(\d\d)(\d{4})', f); return f'{m[3]}-{m[2]}-{m[1]}' if m else ''
off = ev[ev.file.map(stamp) != ev.ann]; print('announcement date differs from the file name'); print(off.groupby(['file', 'listed', 'pdf_date', 'ann', 'effective']).size().to_string())
ev = ev[(ev.ann >= '2010-10-01')].drop_duplicates(['file', 'index', 'side', 'sym'])
gap = (pd.to_datetime(ev.effective) - pd.to_datetime(ev.ann)).dt.days; w = ev[(gap < 0) | (gap > 70) | gap.isna()]
print('odd dates'); print(w.groupby(['file', 'listed', 'pdf_date', 'effective'], dropna=False).size().to_string())
bal = ev.groupby(['file', 'index', 'side']).size().unstack(fill_value=0); print('unbalanced releases'); print(bal[bal['in'] != bal['out']].to_string())
both = ev.groupby(['file', 'index', 'sym']).side.nunique(); print('same stock both sides', both[both > 1].to_dict())
# a stock added twice in a row, or removed twice, without the opposite in between
seq = ev.sort_values('ann').groupby(['index', 'sym']).side.agg(list); bad = seq[seq.map(lambda l: any(a == b for a, b in zip(l, l[1:])))]; print('sequence breaks', len(bad), 'of', len(seq)); print(bad.head(40).to_string())
ev = ev[ev.sym != ''].sort_values(['index', 'sym', 'ann']); k = ev.groupby(['index', 'sym'])   # a change restated within 60 days is not new; February 2020's were cancelled and reviewed again in June
again = (ev.side == k.side.shift()) & ((pd.to_datetime(ev.ann) - pd.to_datetime(k.ann.shift())).dt.days <= 60); print('restated within 60 days, dropped', int(again.sum())); ev = ev[~again]
print(ev.groupby(['index', 'side']).agg(events=('sym', 'size'), releases=('ann', 'nunique'), first=('ann', 'min')).to_string())
ev.to_pickle(sys.argv[4])
