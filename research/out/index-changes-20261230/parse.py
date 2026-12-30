"""Turn NSE Indices press releases into index-change events. parse.py <pdf dir> <out.csv>
One row per (release, index, symbol, in/out) with the announcement and effective dates."""
import csv, json, pathlib, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

MON = r'(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sep|Oct|Nov|Dec)[a-z]*'
DATE = re.compile(rf'({MON})\.?\s*(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(\d{{4}})', re.I)
WEF = re.compile(r'(?:effective|w\.?\s?e\.?\s?f\.?)[^;]{0,70}', re.I)
NUM = re.compile(r'^(\d{1,3})\.?\s+(\S.*)$')
SYM = re.compile(r'^(.*\S)\s+((?=[A-Z0-9&\-]*[A-Z])[A-Z0-9][A-Z0-9&\-]{1,14})\*{0,2}$')
SIDE = re.compile(r'\b(exclu|delet|remov|inclu|addition|added)', re.I)
PROSE = re.compile(r'\b(following|have|has|been|will|shall|is|are|from|to|of|for|on|in|its|by)\b', re.I)


def dates(s):
    out = []; s = re.sub(rf'\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({MON}),?\s+(\d{{4}})', r'\2 \1, \3', s, flags=re.I)
    for m, d, y in DATE.findall(s):
        try: out.append(datetime.strptime(f'{m[:3].title()} {d} {y}', '%b %d %Y').date().isoformat())
        except ValueError: pass
    return out


def index_name(line):
    """Canonical broad index named by a heading line, 'other' for another index, None when the line is no heading."""
    s = re.sub(r'^\W*(?:\(?[A-Za-z0-9]{1,4}[\).]\s*)+', '', line)
    s = re.sub(r'\s*\(.*?\)\s*', ' ', s); s = re.sub(r'\b(index|indices|the)\b', '', s, flags=re.I)
    s = re.sub(r'[^A-Za-z0-9&:\- ]', '', s); s = re.sub(r'\s+', ' ', s).strip(' :-').upper().replace('SP CNX', 'CNX').replace('S&P ', '')
    if not re.match(r'(CNX|NIFTY|LIX|NV20|NSE|NI15)', s) or len(s) > 70: return None
    s = s.replace('CNX NIFTY JUNIOR', 'NIFTY NEXT 50').replace('NIFTY JUNIOR', 'NIFTY NEXT 50').replace('CNX NIFTY', 'NIFTY').replace('CNX', 'NIFTY')
    s = re.sub(r'^NIFTY\s?(\d)', r'NIFTY \1', s).replace('SMALL CAP', 'SMALLCAP').replace('MID CAP', 'MIDCAP').replace('FREE FLOAT ', '').replace('FULL ', '')
    s = re.sub(r'(MIDCAP|SMALLCAP|NEXT)(\d)', r'\1 \2', s)
    s = {'NIFTY': 'NIFTY 50', 'NIFTY MIDCAP': 'NIFTY MIDCAP 100', 'NIFTY SMALLCAP': 'NIFTY SMALLCAP 100'}.get(s, s)
    return s if re.fullmatch(r'NIFTY (50|NEXT 50|100|200|500|MIDCAP (50|100|150)|SMALLCAP (50|100|250))', s) else 'other'


def parse(text):
    """Headings queue up as (index, side, effective date). A table starts at row 1 and takes the oldest heading, because the
    old files print every heading of a page before its tables. Leftovers are returned in `bad`."""
    text = re.sub(r'\(\s*close\s+of[^)]*\)', '', text)   # "effective March 28 (close of March 27)"
    head = dates(' '.join(re.findall(r'Date\s*:.*', text))) or dates(' '.join(text.split('\n')[:14]))
    found = [dates(m)[0] for m in WEF.findall(re.sub(r'\s+', ' ', text)) if dates(m)]
    eff, idx, queue, cur, rows, bad, note = (found or [None])[0], None, [], None, [], [], False
    pages = text.split('\f'); again = [m.start() for m in re.finditer(r'INDIA INDEX SERVICES & PRODUCTS LIMITED', pages[0])]
    if len(again) > 1: pages[0] = pages[0][:again[1]]   # a hidden second text layer repeats page 1 without row numbers
    text = re.sub(r'\n(\d{1,3})\n(?=[A-Z])(?!The |Note|Sr|About|Press|NIFTY|Nifty|CNX|S&P)', r'\n\1 ', '\n'.join(pages))
    lines = [re.sub(r'\s+', ' ', l).strip() for l in text.split('\n')]; lines = [l for l in lines if l]; n = 0
    while n < len(lines):
        l = lines[n]; low = l.lower(); n += 1
        if re.match(r'notes?\b', low): note = True
        nm = index_name(l)
        if nm and not PROSE.search(low) and (not note or re.match(r'\W*[A-Za-z0-9]{1,4}[\).]', l)): idx, note = nm, False; continue
        s = SIDE.search(low)
        if s and len(l) < 130 and not NUM.match(l) and re.search(r'(following|below).*(compan|scrip|securit|stock)|^compan\w+ (being )?(in|ex)clud' + ('' if note else r'|^(exclusion|inclusion)s? (from|in|to)\b'), low):
            named = re.search(r'(?:from|in|to)\s+(.*?)\s*:?$', l) if re.match(r'(in|ex)clusion', low) else None
            if named and index_name(named.group(1)): idx = index_name(named.group(1))
            queue.append((idx, 'in' if s.group(1)[:2] in ('in', 'ad') else 'out', eff)); note = False; continue
        if re.match(r'the following compan', low) and len(l) < 45:   # damaged files lose the end of the heading: exclusions always come first
            last = queue[-1] if queue else cur[0] if cur else None
            queue.append((idx, 'in' if last and last[0] == idx and last[1] == 'out' else 'out', eff)); note = False; continue
        if WEF.search(low) and not note:
            d = [x for m in WEF.findall(' '.join(lines[n - 1:n + 2])) for x in dates(m)[:1]]
            if d: eff = d[0]
        m = NUM.match(l)
        if not m: continue
        k, body = int(m.group(1)), m.group(2)
        own = re.search(r'\s+' + DATE.pattern + r'$', body, re.I)   # a few releases give each stock its own date
        if own: body = body[:own.start()]
        if cur is None or k != cur[1] + 1:
            if k != 1 or note: cur = None; continue
            if not queue:
                if re.search(r'Ltd|Limited', l): bad.append(('table without heading', l[:60]))
                cur = None; continue
            cur = [queue.pop(0), 0]
        elif note and queue: continue
        j = n
        while not SYM.match(body) and j < min(n + 3, len(lines)) and not NUM.match(lines[j]) and not not index_name(lines[j]) and not re.match(r'(sr\.|note|the |page|place|date|\()', lines[j], re.I):
            body += ' ' + lines[j]; j += 1
        r = SYM.match(body); cur[1] = k
        if not r:
            name = m.group(2)
            if re.search(r'\bnifty', name, re.I): continue
            rows.append((cur[0][0] or 'none', cur[0][1], '', name, cur[0][2])); continue
        if re.search(r'\bnifty', r.group(1), re.I): continue
        if not own and body != m.group(2): n = j
        i, side, e = cur[0]; rows.append((i or 'none', side, r.group(2), r.group(1), dates(own.group(0))[0] if own else e))
    bad += [('heading without table', q) for q in queue if q[0] != 'other']
    return (head or [None])[0], rows, bad


def text_of(p): return subprocess.run(['pdftotext', '-raw', '-enc', 'UTF-8', str(p), '-'], capture_output=True).stdout.decode('utf8', 'replace').replace('\r', '')


if __name__ == '__main__':
    d = pathlib.Path(sys.argv[1]); meta = json.load(open(d / 'index.json')); files = [f for f in meta if (d / f).exists()]
    with ThreadPoolExecutor(6) as ex: texts = dict(zip(files, ex.map(lambda f: text_of(d / f), files)))
    out, odd = [], []
    for f in files:
        if len(texts[f].strip()) < 200: odd.append((f, 'NO TEXT', meta[f]['title'])); continue
        pdf, rows, bad = parse(texts[f]); title = [dates(m)[0] for m in WEF.findall(meta[f]['title']) if dates(m)]
        rows = [(*r[:4], r[4] or (title or [None])[0]) for r in rows]
        if bad: odd.append((f, len(bad), bad[:3]))
        if not rows and re.search(r'chang|replac', meta[f]['title'], re.I): odd.append((f, 'NO ROWS', meta[f]['title']))
        for r in rows: out.append((f, meta[f]['listed'], pdf, r[4], *r[:4]))
    w = csv.writer(open(sys.argv[2], 'w', newline='', encoding='utf8')); w.writerow('file listed pdf_date effective index side symbol name'.split()); w.writerows(out)
    print('files', len(files), 'rows', len(out), 'broad', sum(r[4] not in ('other', 'none') for r in out)); print(*odd, sep='\n')
