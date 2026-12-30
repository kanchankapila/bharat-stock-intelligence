"""Every index in the releases, not only the broad ones: runs the first test's parse.py and events.py with two lines changed.
python events_all.py <dir with parse.py, events.py> <pdfs> <ref> <px.pkl> <work dir>"""
import pathlib, subprocess, sys
d, pdfs, ref, px, w = sys.argv[1:]; w = pathlib.Path(w)
def patched(name, pairs):
    t = (pathlib.Path(d) / name).read_text(encoding='utf8')
    for a, b in pairs: assert t.count(a) == 1, (name, a); t = t.replace(a, b)
    (w / ('all_' + name)).write_text(t, encoding='utf8'); return str(w / ('all_' + name))
subprocess.run([sys.executable, '-I', patched('parse.py', [(" else 'other'\n", " else s\n"), ("if q[0] != 'other'", "if q[0]")]), pdfs, str(w / 'ev_all.csv')], check=True)
subprocess.run([sys.executable, patched('events.py', [("isin(['other', 'none'])", "isin(['none'])")]), str(w / 'ev_all.csv'), ref, px, str(w / 'events_all.pkl')], check=True)
