#!/usr/bin/env python3
"""A copper golem read back from its saved data with a stack in its hand: does it still carry it?"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

GOLEM = '/summon copper_golem 4.5 200 8.5 {{UUID:[I;7,0,0,{n}],PersistenceRequired:1b,equipment:{{mainhand:{{id:"minecraft:cobblestone",count:16}}}}}}'
CHEST = '/setblock 10 200 8 chest'
COPPER = '/setblock 4 200 11 copper_chest{Items:[{Slot:0b,id:"minecraft:iron_ingot",count:40}]}'


def groups():
    yield sweep.setup()
    for n, (name, blocks) in enumerate([('a chest', [CHEST]), ('a copper chest', [COPPER]), ('both', [CHEST, COPPER]), ('nothing', [])]):
        ops = sweep.clear() + sweep.sync(300_000 + n) + sweep.quiet(*blocks, GOLEM.format(n=300_000 + n)) + sweep.sent('', False)
        for wait in range(12):
            label = f'+{100 * wait + 100} loaded golem near {name}'
            ops += sweep.tick(100) + sweep.shown(label, '/data get entity @e[type=copper_golem,limit=1] equipment',
                                                 *['/data get block 10 200 8 Items'] * (CHEST in blocks), *['/data get block 4 200 11 Items'] * (COPPER in blocks))
        yield ops + sweep.entities(name)
    ops = sweep.clear() + sweep.sync(300_010) + sweep.quiet(GOLEM.format(n=300_010).replace('UUID', 'NoAI:1b,UUID')) + sweep.tick(1)
    ops += [{'op': 'mob_interact', 'uuid': f'00000007-0000-0000-0000-{300_010:012x}'}]
    yield ops + sweep.entities('empty hand on a loaded golem')


if __name__ == '__main__':
    sweep.run('loaded_golem', groups())
