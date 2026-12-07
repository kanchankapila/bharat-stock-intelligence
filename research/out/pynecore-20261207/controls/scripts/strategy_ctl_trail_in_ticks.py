"""
@pyne edge

Control: entries carry no information (about one bar in five, keyed on the close's last digits).
Exit: the same trailing stop with the distance converted to ticks
"""
from pynecore.lib import bar_index, close, script, strategy, syminfo, ta


@script.strategy("ctl trail_in_ticks", overlay=True)
def main():
    atr = ta.atr(14)
    if bar_index % 5 == int(close * 20) % 5:
        strategy.entry('L', strategy.long)
    strategy.exit('X', from_entry='L', trail_points=atr * 2.0 / syminfo.mintick, trail_offset=atr * 2.0 / syminfo.mintick)
