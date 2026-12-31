#!/usr/bin/env python3
"""A survival player right-clicks blocks with items: blocks, inventory, entities, sounds and particles after it."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

TOOLS = ['air', 'iron_hoe', 'iron_shovel', 'iron_axe', 'shears', 'bone_meal', 'honeycomb', 'water_bucket', 'bucket', 'glass_bottle',
         'flint_and_steel', 'brush', 'glow_ink_sac', 'red_dye', 'potion[potion_contents={potion:"minecraft:water"}]', 'fire_charge']
PLACED = ['lava_bucket', 'powder_snow_bucket', 'wheat_seeds', 'torch', 'oak_slab', 'candle', 'apple', 'paper', 'armor_stand', 'item_frame',
          'painting', 'oak_sign', 'red_cushion', 'string', 'redstone', 'resin_clump', 'ink_sac', 'lead', 'snow', 'sea_pickle', 'turtle_egg',
          'oak_hanging_sign', 'lantern', 'glow_lichen', 'vine', 'pointed_dripstone', 'oak_sapling', 'bamboo', 'sweet_berries', 'cocoa_beans',
          'nether_wart', 'lily_pad', 'minecart', 'end_crystal', 'ender_eye', 'music_disc_cat', 'book', 'written_book', 'compass', 'map',
          'cod_bucket', 'pig_spawn_egg', 'glowstone', 'white_banner', 'poppy', 'pink_petals', 'leaf_litter', 'scaffolding', 'oak_door',
          'white_bed', 'chest', 'copper_chest', 'shears', 'debug_stick', 'firework_rocket', 'bell', 'skeleton_skull', 'big_dripleaf',
          'small_dripleaf', 'moss_carpet', 'pale_moss_carpet', 'hanging_roots', 'spore_blossom', 'shelf_mushroom', 'sulfur_spike',
          'string', 'dried_ghast', 'copper_golem_statue', 'acacia_shelf', 'trial_key', 'honey_bottle', 'milk_bucket', 'bowl']


def used(cases, first, off_hand=False):
    for index, cells in sweep.rounds(cases):
        ops = sweep.clear()
        for n, (x, z), (block, item) in cells:
            ops += sweep.quiet(f'/setblock {x} 200 {z} {block}')
        ops += sweep.tick(1) + sweep.sent('', False)
        for n, (x, z), (block, item) in cells:
            label = f'{item} on {block}'
            ops += sweep.sync(first + n) + sweep.quiet(f'/item replace entity @s weapon.{"offhand" if off_hand else "mainhand"} with {item}{"" if item == "air" else " 1"}')
            ops += [{'op': 'use_block', 'pos': [x, 200, z], 'face': 1, 'sequence': first + n, **({'off_hand': True} if off_hand else {})}, {'op': 'close_menu'}]
            ops += sweep.shown(label, '/data get entity @s Inventory', *['/data get entity @s equipment'] * off_hand) + sweep.quiet('/clear @s')
        names = f'round {first + cells[0][0]}: ' + '; '.join(f'{x},{z} {item} on {block}' for _, (x, z), (block, item) in cells)
        ops += sweep.dump(names) + sweep.tick(1) + sweep.dump('+1 ' + names) + sweep.entities(names) + sweep.sent(names)
        yield ops


def groups():
    yield sweep.setup()
    yield from used([(b, i) for i in TOOLS for b in sweep.blocks(3)], 0)
    yield from used([(b, i) for i in PLACED for b in sweep.blocks(1)], 100_000)


if __name__ == '__main__':
    sweep.run('item_on_block_sweep', groups())
