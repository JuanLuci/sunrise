#!/usr/bin/env python3
"""Every effect, damage type, element and bolt on every mob without AI: its data, drops, sounds and events."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

ELEMENTS = ['water', 'lava', 'powder_snow', 'cactus', 'sweet_berry_bush[age=3]', 'cobweb', 'fire', 'soul_fire', 'campfire', 'wither_rose', 'honey_block',
            'nether_portal', 'sand', 'bubble_column[drag=false]', 'magma_block', 'poppy', 'water_cauldron[level=3]', 'lava_cauldron', 'potent_sulfur',
            'open_eyeblossom', 'light']


def each(cases, first):
    """`cases`: (label, mob, extra NBT, commands before, commands with {who} after a tick, ticks to look at)."""
    for index, cells in sweep.rounds(cases, sweep.WIDE):
        ops = sweep.clear('stone')
        for n, (x, z), (label, mob, nbt, before, after, waits) in cells:
            ops += sweep.quiet(*[c.format(x=x, z=z) for c in before]) + sweep.sync(first + n)
            ops += sweep.quiet(f'/summon {mob} {x}.5 200 {z}.5 {{NoAI:1b,PersistenceRequired:1b,UUID:[I;7,0,0,{first + n}]{nbt}}}')
        ops += sweep.tick(1) + sweep.sent('', False)
        for n, (x, z), (label, mob, nbt, before, after, waits) in cells:
            ops += sweep.sync(first + n) + sweep.quiet(*[c.format(x=x, z=z, who=f'00000007-0000-0000-0000-{first + n:012x}') for c in after])
        names = f'round {first + cells[0][0]}: ' + '; '.join(f'{x},{z} {case[0]}' for _, (x, z), case in cells)
        for wait in cells[0][2][5]:
            ops += sweep.tick(wait) + sweep.entities(f'+{wait} ' + names) + sweep.sent(f'+{wait} ' + names)
        yield ops


def groups():
    yield sweep.setup('creative')
    mobs = [m for m in sweep.mobs()]
    effects = sorted(k.removeprefix('minecraft:') for k in sweep.table('registries.json')['minecraft:mob_effect']['entries']
                     # sync_randoms gives every silverfish of a round the same UUID.
                     if k != 'minecraft:infested')
    damages = sorted(k.removeprefix('minecraft:') for k in sweep.table('damage-types.json'))
    yield from each([(f'{e} on {m}', m, '', [], ['/effect give {who} ' + e + ' 2 1'], [1, 1, 24, 20]) for e in effects for m in mobs], 0)
    yield from each([(f'{d} on {m}', m, '', [], ['/damage {who} 3 ' + d], [1, 12]) for d in damages for m in mobs], 20_000)
    yield from each([(f'{e} around {m}', m, '', ['/setblock {x} 200 {z} ' + e], [], [1, 9, 30, 60]) for e in ELEMENTS for m in mobs], 40_000)
    yield from each([(f'bolt at {m}', m, '', [], ['/summon lightning_bolt {x}.5 200 {z}.5'], [1, 5]) for m in mobs], 60_000)
    yield from each([(f'{how} kills {m}', m, '', [], ['/damage {who} 1000 ' + how], [1, 1, 20, 1])
                     for how in ('player_attack by @p', 'fall', 'in_fire') for m in mobs], 70_000)


if __name__ == '__main__':
    sweep.run('mob_effect_sweep', groups())
