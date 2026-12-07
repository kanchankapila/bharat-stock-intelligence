"""Copy two passing scripts with ONLY their entry signal made uninformative; every exit line is untouched.

    python -I make_entry_controls.py <corpus_dir> <out_corpus_dir>     (out dir must be outside this repo)

The copies are third-party code under the corpus licences, so they are generated, never committed.
"""
import shutil
import sys
from pathlib import Path

corpus, out = Path(sys.argv[1]), Path(sys.argv[2])
RANDOM = "(bar_index % 5 == int(close * 20) % 5)"
EDITS = {
    "pure_morning_2_0_candlestick_pattern_doji_strategy_TsR0HZC3": [
        ("    if el_cond:\n", f"    if {RANDOM}:\n"),
        ("    if el_cond_02:\n", "    if False:\n"),
    ],
    # long signal made random; no adds, no shorts
    "super_8_30m_btc_zFPZofwt": [
        ("(longCond or BB_long01)", RANDOM),
        ("if BB_long02 and strategy.position_size > 0 and (", "if False and ("),
        ("(shortCond or BB_short01)", "False"),
        ("if BB_short02 and strategy.position_size < 0 and (", "if False and ("),
    ],
}

(out / "scripts").mkdir(parents=True, exist_ok=True)
if (corpus / "scripts" / "lib").is_dir():
    shutil.copytree(corpus / "scripts" / "lib", out / "scripts" / "lib", dirs_exist_ok=True)

for name, edits in EDITS.items():
    text = (corpus / "scripts" / f"strategy_{name}.py").read_text(encoding="utf-8")
    for old, new in edits:
        assert old in text, (name, old)
        text = text.replace(old, new)
    head, sep, tail = text.partition('"""\nfrom ') if text.startswith("from ") else text.partition('\nfrom pynecore')
    assert sep, name
    text = head + "\nfrom pynecore.lib import bar_index, close" + sep + tail
    (out / "scripts" / f"strategy_ctl_random_entry_{name.split('_2_0')[0].split('_30m')[0]}.py").write_text(
        text, encoding="utf-8", newline="\n")
    print("wrote", name, "edits", len(edits))
