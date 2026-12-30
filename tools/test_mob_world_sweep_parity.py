#!/usr/bin/env python3
"""Every mob with its AI alone in a small pen for ten seconds, by day and by night, on grass, in water and beside the blocks some mobs use."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

PENS = {'grass': [], 'water': ['/fill 6 200 6 10 201 10 water strict'],
        'farm': ['/fill 6 199 6 10 199 10 farmland[moisture=7] strict', '/fill 6 200 6 10 200 10 carrots[age=7] strict'],
        'eggs': ['/setblock 8 200 8 turtle_egg'], 'bush': ['/setblock 8 200 8 sweet_berry_bush[age=3]'], 'rain': ['/weather rain'],
        'night': ['/time set 18000'], 'snow': ['/fill 6 200 6 10 200 10 snow strict'], 'item': []}


def groups():
    yield sweep.setup('creative')
    n = 0
    for pen, commands in PENS.items():
        for mob in sweep.mobs():
            n += 1
            label = f'{mob} in {pen}'
            ops = sweep.clear('grass_block') + sweep.quiet('/weather clear', '/time set 6000')
            ops += sweep.quiet('/fill 5 200 5 11 204 11 glass strict', '/fill 6 200 6 10 203 10 air strict', *commands) + sweep.sync(n)
            ops += sweep.quiet(f'/summon {mob} 8.5 200 8.5 {{PersistenceRequired:1b,UUID:[I;7,0,0,{n}]}}')
            if pen == 'item':
                ops += sweep.quiet(*[f'/summon item {x}.5 200 6.5 {{PickupDelay:0s,Item:{{id:"minecraft:{i}",count:3}}}}' for x, i in
                                     enumerate(('gold_ingot', 'iron_helmet', 'bread', 'cod', 'sweet_berries'), 6)])
            ops += sweep.tick(1) + sweep.sent('', False)
            for wait in (1, 9, 40, 50, 100):
                ops += sweep.tick(wait) + sweep.entities(f'+{wait} {label}') + sweep.sent(f'+{wait} {label}') + sweep.dump(f'+{wait} {label}')
            yield ops


if __name__ == '__main__':
    sweep.run('mob_world_sweep', groups())
