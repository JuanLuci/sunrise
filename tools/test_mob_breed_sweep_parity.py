#!/usr/bin/env python3
"""A survival player feeds two of every mob, with their AI, and they are watched while they breed; then a lone hurt or young one."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

FOOD = {'cow': 'wheat', 'mooshroom': 'wheat', 'sheep': 'wheat', 'goat': 'wheat', 'pig': 'carrot', 'chicken': 'wheat_seeds', 'rabbit': 'dandelion',
        'wolf': 'beef', 'cat': 'cod', 'ocelot': 'cod', 'fox': 'sweet_berries', 'horse': 'golden_carrot', 'donkey': 'golden_apple',
        'llama': 'hay_block', 'trader_llama': 'hay_block', 'turtle': 'seagrass', 'panda': 'bamboo', 'bee': 'poppy', 'hoglin': 'crimson_fungus',
        'strider': 'warped_fungus', 'axolotl': 'tropical_fish_bucket', 'frog': 'slime_ball', 'camel': 'cactus', 'sniffer': 'torchflower_seeds',
        'armadillo': 'spider_eye', 'nautilus': 'pufferfish', 'happy_ghast': 'snowball', 'polar_bear': 'cod', 'parrot': 'wheat_seeds',
        'villager': 'bread', 'dolphin': 'cod', 'tadpole': 'slime_ball', 'piglin': 'gold_ingot', 'allay': 'cookie', 'copper_golem': 'honeycomb',
        'skeleton_horse': 'apple', 'zombie_horse': 'red_mushroom', 'camel_husk': 'rabbit_foot', 'mule': 'golden_carrot', 'sulfur_cube': 'slime_ball',
        'zombie_nautilus': 'pufferfish', 'snow_golem': 'shears', 'iron_golem': 'iron_ingot'}


def scene(n, mob, nbt, food, pair, waits):
    label = f'{"two" if pair else "one"} {mob}{{{nbt}}} fed {food}'
    ops = sweep.clear('grass_block') + sweep.quiet('/fill 5 200 5 11 203 11 glass strict', '/fill 6 200 6 10 202 10 air strict')
    ops += sweep.sync(n)
    ids = []
    for i in range(1 + pair):
        ids.append(f'00000007-0000-0000-0000-{2 * n + i:012x}')
        ops += sweep.quiet(f'/summon {mob} {7.5 + 2 * i} 200 8.5 {{PersistenceRequired:1b,UUID:[I;7,0,0,{2 * n + i}]{nbt}}}')
    ops += sweep.tick(1) + sweep.sent('', False)
    for who in ids:
        ops += sweep.quiet(f'/item replace entity @s weapon.mainhand with {food} 2') + [{'op': 'mob_interact', 'uuid': who}]
        ops += sweep.shown(label, '/data get entity @s Inventory')
    ops += [{'op': 'close_menu'}] + sweep.quiet('/ride @s dismount', '/tp @s 8.5 211 8.5 0 0', '/clear @s')
    for wait in waits:
        ops += sweep.tick(wait) + sweep.entities(f'+{wait} {label}') + sweep.sent(f'+{wait} {label}') + sweep.dump(f'+{wait} {label}')
    return ops


def groups():
    yield sweep.setup()
    n = 0
    owner = sweep.ints(sweep.PLAYER)
    for nbt, pair, waits in (('', True, (1, 19, 40, 40, 60)), (f',Tame:1b,Owner:{owner}', True, (1, 19, 40, 40, 60)),
                             (',Age:-24000', False, (1, 39)), (',Health:2f', False, (1, 39))):
        for mob, food in FOOD.items():
            n += 1
            yield scene(n, mob, nbt, food, pair, waits)


if __name__ == '__main__':
    sweep.run('mob_breed_sweep', groups())
