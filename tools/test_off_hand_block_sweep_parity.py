#!/usr/bin/env python3
"""Blocks clicked with an item in the off hand, the main hand empty: one block of each class."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep
from tools.test_item_on_block_sweep_parity import used

ITEMS = ['iron_hoe', 'iron_axe', 'shears', 'bone_meal', 'honeycomb', 'water_bucket', 'bucket', 'glass_bottle', 'flint_and_steel', 'brush',
         'glow_ink_sac', 'red_dye', 'apple', 'book', 'candle', 'torch', 'oak_slab', 'music_disc_cat', 'poppy', 'ender_eye', 'lead']


def groups():
    yield sweep.setup()
    yield from used([(b, i) for i in ITEMS for b in sweep.blocks(1)], 230_000, True)


if __name__ == '__main__':
    sweep.run('off_hand_block_sweep', groups())
