#!/usr/bin/env python3
"""What happens to every block when its support goes, water or lava comes, a piston moves it, power comes and goes, or a tool breaks it."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

TOOLS = ['air', 'iron_pickaxe[enchantments={"minecraft:silk_touch":1}]', 'diamond_pickaxe[enchantments={"minecraft:fortune":3}]', 'shears', 'iron_axe',
         'iron_shovel', 'iron_hoe', 'iron_sword']


def look(names, waits):
    ops = []
    for wait in waits:
        ops += sweep.tick(wait) + sweep.dump(f'+{wait} {names}', 206, 198) + sweep.sent(f'+{wait} ' + names) + sweep.entities(f'+{wait} ' + names)
    return ops


def scene(what, first, blocks, before, after, waits, floor='dirt', cells=sweep.CELLS):
    for index, found in sweep.rounds(blocks, cells):
        ops = sweep.clear(floor, 198) + sweep.sync(first + index)
        for n, (x, z), block in found:
            ops += sweep.quiet(*[c.format(x=x, z=z, e=x + 1, block=block) for c in before])
        ops += sweep.tick(1) + sweep.sent('', False)
        names = f'{what} {index}: ' + '; '.join(f'{x},{z} {block}' for _, (x, z), block in found)
        steps = [after] if not isinstance(after[0], (list, tuple)) else after
        for i, step in enumerate(steps):
            for n, (x, z), block in found:
                ops += sweep.quiet(*[c.format(x=x, z=z, e=x + 1, block=block) for c in step])
            ops += look(f'step {i} ' + names, waits)
        yield ops


def broken(first):
    for t, tool in enumerate(TOOLS):
        for index, found in sweep.rounds(sweep.blocks(None if t < 3 else 2)):
            ops = sweep.clear()
            for n, (x, z), block in found:
                ops += sweep.quiet(f'/setblock {x} 200 {z} {block}')
            ops += sweep.quiet(f'/item replace entity @s weapon.mainhand with {tool}') + sweep.tick(1) + sweep.sent('', False)
            for n, (x, z), block in found:
                ops += sweep.sync(first + 5000 * t + n) + [{'op': 'break', 'pos': [x, 200, z]}]
            names = f'break with {tool} {index}: ' + '; '.join(f'{x},{z} {block}' for _, (x, z), block in found)
            yield ops + sweep.shown(names, '/data get entity @s Inventory') + look(names, (1,))


def groups():
    yield sweep.setup()
    one, two, every = sweep.blocks(1), sweep.blocks(2), sweep.blocks()
    yield from scene('support gone', 0, every, ['/setblock {x} 200 {z} dirt', '/setblock {x} 201 {z} {block}'], ['/setblock {x} 200 {z} air'], (1, 4, 20))
    yield from scene('piston', 2000, every, ['/setblock {x} 199 {z} sticky_piston[facing=up]', '/setblock {x} 200 {z} {block}'],
                     [['/setblock {x} 198 {z} redstone_block'], ['/setblock {x} 198 {z} dirt']], (1, 2, 1, 1, 6))
    yield from scene('power', 4000, every, ['/setblock {x} 200 {z} {block}'],
                     [['/setblock {e} 200 {z} redstone_block'], ['/setblock {e} 200 {z} air']], (1, 2, 8))
    for fluid in ('water', 'lava'):
        yield from scene(fluid + ' over', 6000 if fluid == 'water' else 8000, every,
                         ['/fill 0 200 0 15 201 15 glass strict', '/setblock {x} 200 {z} {block}', '/setblock {x} 201 {z} air'],
                         ['/setblock {x} 201 {z} ' + fluid], (1, 5, 40))
    yield from scene('powder snow and fire', 10_000, two, ['/setblock {x} 200 {z} {block}'], ['/setblock {e} 200 {z} fire'], (1, 40, 120, 200))
    yield from scene('comparator', 12_000, every, ['/setblock {x} 200 {z} {block}', '/setblock {e} 200 {z} comparator[facing=west]'],
                     ['/setblock {x} 203 {z} stone'], (4,))
    yield from scene('cow falls on', 14_000, two, ['/setblock {x} 200 {z} {block}'],
                     ['/summon cow {x}.5 204 {z}.5 {{NoAI:0b,Silent:0b,attributes:[{{id:"minecraft:movement_speed",base:0d}},{{id:"minecraft:jump_strength",base:0d}}]}}'],
                     (8, 4, 8, 20))
    yield from scene('item falls on', 16_000, two, ['/setblock {x} 200 {z} {block}'],
                     ['/summon item {x}.5 202 {z}.5 {{Motion:[0d,0d,0d],Item:{{id:"minecraft:oak_log",count:1}}}}'], (8, 12, 20))
    yield from broken(20_000)


if __name__ == '__main__':
    sweep.run('loot_block_events_sweep', groups())
