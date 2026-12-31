#!/usr/bin/env python3
"""Certain drops and a mooshroom shorn, with the random numbers left alone: only what is there is asked."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

# Mobs that always leave the item.
CERTAIN = {'tropical_fish': 'tropical_fish', 'cod': 'cod', 'salmon': 'salmon', 'pufferfish': 'pufferfish', 'evoker': 'totem_of_undying',
           'iron_golem': 'iron_ingot', 'wither_skeleton': None, 'mooshroom': 'beef', 'cow': 'beef', 'pig': 'porkchop', 'sheep': 'mutton'}


def groups():
    yield sweep.setup()
    for turn in range(3):
        for mob, item in CERTAIN.items():
            for how in ('player_attack by @p', 'fall', 'arrow'):
                label = f'{turn} {mob} killed by {how}'
                ops = sweep.clear() + sweep.quiet(f'/summon {mob} 7.5 200 7.5 {{NoAI:1b,Tags:["it"]}}') + sweep.tick(1)
                ops += sweep.quiet('/damage @e[tag=it,limit=1] 1000 ' + how) + sweep.tick(2)
                if item:
                    ops += sweep.shown(label, f'/execute if entity @e[type=item,nbt={{Item:{{id:"minecraft:{item}"}}}}]' if mob in ('tropical_fish', 'cod', 'salmon', 'pufferfish', 'evoker')
                                       else f'/execute if items entity @e[type=item,limit=1] contents minecraft:{item}')
                yield ops
        ops = sweep.clear() + sweep.quiet('/summon mooshroom 7.5 200 7.5 {NoAI:1b,UUID:[I;7,0,0,' + str(400_000 + turn) + ']}',
                                          '/item replace entity @s weapon.mainhand with shears') + sweep.tick(1)
        ops += [{'op': 'mob_interact', 'uuid': f'00000007-0000-0000-0000-{400_000 + turn:012x}'}] + sweep.tick(1)
        yield ops + sweep.shown(f'{turn} shorn', '/execute if entity @e[type=cow]', '/execute if entity @e[type=mooshroom]', '/execute if entity @e[type=item]')


if __name__ == '__main__':
    sweep.run('unsynced_drops', groups())
