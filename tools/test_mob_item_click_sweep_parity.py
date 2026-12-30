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


def clicked(cases, first, off_hand=False):
    # The cow of a shorn mooshroom meets a taken UUID under sync_randoms.
    cases = [c for c in cases if not (c[0] == 'mooshroom' and c[2] == 'shears')]
    for index, batch in sweep.rounds(cases, sweep.WIDE):
        ops = sweep.clear()
        for n, (x, z), (mob, nbt, item) in batch:
            ops += sweep.sync(first + n)
            ops += sweep.quiet(f'/summon {mob} {x}.5 200 {z}.5 {{NoAI:1b,PersistenceRequired:1b,UUID:[I;7,0,0,{first + n}]{nbt}}}')
        ops += sweep.tick(1) + sweep.sent('', False)
        for n, (x, z), (mob, nbt, item) in batch:
            label = f'{item} on {mob}{{{nbt}}}'
            hand = f'/item replace entity @s weapon.{"offhand" if off_hand else "mainhand"} with {item}'
            # The second fails for an unstackable item, which stays single.
            ops += sweep.sync(first + n) + sweep.quiet(hand, *[hand + ' 2'] * (item != 'air'))
            click = {'op': 'entity_interact', 'off_hand': True} if off_hand else {'op': 'mob_interact'}
            ops += [{**click, 'uuid': f'00000007-0000-0000-0000-{first + n:012x}'}, {'op': 'close_menu'}]
            ops += sweep.shown(label, '/data get entity @s Inventory', *['/data get entity @s equipment'] * off_hand, '/execute on vehicle run data get entity @s Pos')
            ops += sweep.quiet('/ride @s dismount', '/tp @s 8.5 211 8.5 0 0', '/clear @s')
        names = f'round {first + batch[0][0]}: ' + '; '.join(f'{x},{z} {item} on {mob}{{{nbt}}}' for _, (x, z), (mob, nbt, item) in batch)
        yield ops + sweep.entities(names) + sweep.tick(1) + sweep.entities('+1 ' + names) + sweep.sent(names)


def groups():
    yield sweep.setup()
    mobs = sweep.mobs()
    yield from clicked([(m, '', i) for m in mobs for i in ITEMS], 0)
    yield from clicked([(m, ',Age:-24000', i) for m in mobs for i in ITEMS[:1] + ['wheat', 'carrot', 'beef', 'cod', 'golden_dandelion', 'saddle',
                        'shears', 'bucket', 'lead', 'slime_ball', 'wheat_seeds', 'golden_apple', 'hay_block', 'seagrass', 'warped_fungus', 'cactus']], 20_000)
    yield from clicked([(m, f',Tame:1b,Owner:{sweep.ints(sweep.PLAYER)},Health:3f', i) for m in TAMED for i in ITEMS], 40_000)


if __name__ == '__main__':
    sweep.run('mob_item_click_sweep', groups())
