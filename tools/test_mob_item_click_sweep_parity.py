#!/usr/bin/env python3
"""A survival player right-clicks every mob with items: the mob, the inventory, drops, sounds and events after it."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

ITEMS = ['air', 'shears', 'bucket', 'water_bucket', 'bowl', 'name_tag[custom_name="Bob"]', 'lead', 'saddle', 'wheat', 'carrot',
         'golden_carrot', 'golden_apple', 'enchanted_golden_apple', 'apple', 'wheat_seeds', 'bone', 'beef', 'cooked_chicken', 'rotten_flesh',
         'cod', 'salmon', 'tropical_fish', 'tropical_fish_bucket', 'pufferfish', 'slime_ball', 'brush', 'honeycomb', 'iron_axe',
         'flint_and_steel', 'fire_charge', 'red_dye', 'diamond_horse_armor', 'wolf_armor', 'iron_nautilus_armor', 'leather_helmet',
         'iron_ingot', 'gold_ingot', 'poppy', 'dandelion', 'golden_dandelion', 'cornflower', 'hay_block', 'bamboo', 'sweet_berries',
         'glow_berries', 'spider_eye', 'cactus', 'crimson_fungus', 'warped_fungus', 'seagrass', 'torchflower_seeds', 'pitcher_pod',
         'poisonous_potato', 'cookie', 'sugar', 'melon_slice', 'melon_seeds', 'beetroot', 'potato', 'snowball', 'chest', 'copper_ingot',
         'red_harness', 'white_carpet', 'mushroom_stew', 'magma_cream', 'tnt', 'oak_planks', 'iron_sword', 'milk_bucket', 'honey_bottle',
         'glass_bottle', 'dried_kelp', 'red_mushroom', 'copper_block', 'pumpkin', 'lily_of_the_valley', 'open_eyeblossom', 'phantom_membrane']
TAMED = ['wolf', 'cat', 'parrot', 'horse', 'donkey', 'mule', 'llama', 'trader_llama', 'skeleton_horse', 'zombie_horse', 'camel', 'camel_husk',
         'nautilus', 'zombie_nautilus', 'fox', 'ocelot', 'happy_ghast']


def clicked(cases, first):
    for index, batch in sweep.rounds(cases, [None] * 20):
        ops = sweep.clear()
        for n, _, (mob, nbt, item) in batch:
            n += first
            label = f'{item} on {mob}{{{nbt}}}'
            who = f'00000007-0000-0000-0000-{n:012x}'
            ops += sweep.sync(n) + sweep.quiet(f'/summon {mob} 8.5 200 8.5 {{NoAI:1b,PersistenceRequired:1b,UUID:[I;7,0,0,{n}]{nbt}}}',
                                               f'/item replace entity @s weapon.mainhand with {item}{"" if item == "air" else " 2"}')
            ops += sweep.tick(1) + sweep.sent('', False) + [{'op': 'mob_interact', 'uuid': who}, {'op': 'close_menu'}]
            ops += sweep.shown(label, '/data get entity @s Inventory', '/execute on vehicle run data get entity @s Pos')
            ops += sweep.quiet('/ride @s dismount', '/tp @s 8.5 211 8.5 0 0') + sweep.tick(1)
            ops += sweep.entities(label) + sweep.sent(label)
            ops += sweep.quiet('/clear @s', '/execute as @e[type=!player] run data merge entity @s {DeathTime:19s,Size:0}', '/kill @e[type=!player]',
                               '/kill @e[type=!player]') + sweep.tick(2) + sweep.quiet('/kill @e[type=!player]') + sweep.tick(1)
        yield ops


def groups():
    yield sweep.setup()
    mobs = sweep.mobs()
    yield from clicked([(m, '', i) for m in mobs for i in ITEMS], 0)
    yield from clicked([(m, ',Age:-24000', i) for m in mobs for i in ITEMS[:1] + ['wheat', 'carrot', 'beef', 'cod', 'golden_dandelion', 'saddle',
                        'shears', 'bucket', 'lead', 'slime_ball', 'wheat_seeds', 'golden_apple', 'hay_block', 'seagrass', 'warped_fungus', 'cactus']], 20_000)
    yield from clicked([(m, f',Tame:1b,Owner:{sweep.ints(sweep.PLAYER)},Health:3f', i) for m in TAMED for i in ITEMS], 40_000)


if __name__ == '__main__':
    sweep.run('mob_item_click_sweep', groups())
