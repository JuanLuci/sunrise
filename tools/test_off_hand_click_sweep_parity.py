#!/usr/bin/env python3
"""The same clicks from the off hand, the main hand empty, on every mob."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep
from tools.test_mob_dressed_click_sweep_parity import HANDS, dressed
from tools.test_mob_item_click_sweep_parity import ITEMS, TAMED, clicked


def groups():
    yield sweep.setup()
    yield from clicked([(m, '', i) for m in sweep.mobs() for i in ITEMS[1:]], 200_000, True)
    yield from clicked([(m, f',Tame:1b,Owner:{sweep.ints(sweep.PLAYER)},Health:3f', i) for m in TAMED for i in ITEMS[1:]], 210_000, True)
    yield from clicked([(mob, nbt, hand) for mob, nbt in dressed() for hand in HANDS[1:]], 220_000, True)


if __name__ == '__main__':
    sweep.run('off_hand_click_sweep', groups())
