#!/usr/bin/env python3
"""Projectiles of the player land on blocks: the blocks, what is left of the projectiles, drops, sounds and particles."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

SHOTS = {
    'arrow': 'arrow {{Motion:[0d,-1.5d,0d],Owner:{owner}}}', 'burning arrow': 'arrow {{Motion:[0d,-1.5d,0d],Fire:200s,Owner:{owner}}}',
    'snowball': 'snowball {{Motion:[0d,-1d,0d],Owner:{owner}}}', 'trident': 'trident {{Motion:[0d,-1.5d,0d],Owner:{owner}}}',
    'wind charge': 'wind_charge {{Motion:[0d,-1d,0d],Owner:{owner}}}', 'small fireball': 'small_fireball {{Motion:[0d,-1d,0d],Owner:{owner}}}',
    'water potion': 'splash_potion {{Motion:[0d,-0.6d,0d],Owner:{owner},Item:{{id:"minecraft:splash_potion",components:{{"minecraft:potion_contents":{{potion:"minecraft:water"}}}}}}}}',
    'pearl': 'ender_pearl {{Motion:[0d,-1d,0d]}}', 'experience bottle': 'experience_bottle {{Motion:[0d,-1d,0d]}}',
    'egg': 'egg {{Motion:[0d,-1d,0d],Owner:{owner}}}', 'llama spit': 'llama_spit {{Motion:[0d,-1d,0d]}}',
    'wither skull': 'wither_skull {{Motion:[0d,-1d,0d]}}', 'spectral arrow': 'spectral_arrow {{Motion:[0d,-1.5d,0d],Owner:{owner}}}',
    'shulker bullet': 'shulker_bullet {{Motion:[0d,-1d,0d]}}',
}


def groups():
    yield sweep.setup()
    owner = sweep.ints(sweep.PLAYER)
    cases = [(s, b) for s in SHOTS for b in sweep.blocks(2)]
    cells = [(x, z) for z in (1, 7, 13) for x in (1, 7, 13)]
    for index, shots in sweep.rounds(cases, cells):
        ops = sweep.clear()
        for n, (x, z), (shot, block) in shots:
            ops += sweep.quiet(f'/setblock {x} 200 {z} {block}')
        ops += sweep.tick(1) + sweep.sent('', False)
        for n, (x, z), (shot, block) in shots:
            kind, _, nbt = SHOTS[shot].format(owner=owner).partition(' ')
            ops += sweep.sync(n) + sweep.quiet(f'/summon {kind} {x}.5 202.5 {z}.5 {nbt}')
        names = f'round {shots[0][0]}: ' + '; '.join(f'{x},{z} {shot} on {block}' for _, (x, z), (shot, block) in shots)
        for wait in (1, 1, 1, 1, 8):
            ops += sweep.tick(wait) + sweep.dump(f'+{wait} ' + names) + sweep.sent(f'+{wait} ' + names) + sweep.entities(f'+{wait} ' + names)
        yield ops


if __name__ == '__main__':
    sweep.run('mob_projectile_block_sweep', groups())
