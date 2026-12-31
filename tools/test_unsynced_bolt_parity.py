#!/usr/bin/env python3
"""A summoned lightning bolt and a nether portal on a mob, with the random numbers left alone."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep


def groups():
    yield sweep.setup()
    for mob in ('pig', 'creeper', 'villager', 'mooshroom', 'cow', 'iron_golem'):
        for what in ('/summon lightning_bolt 7.5 200 7.5', '/setblock 7 200 7 nether_portal'):
            ops = sweep.clear() + sweep.quiet('/difficulty hard', f'/summon {mob} 7.5 200 7.5 {{NoAI:1b,PersistenceRequired:1b}}') + sweep.tick(2)
            ops += sweep.shown(f'{mob} {what}', what)
            for n in (1, 5, 30):
                ops += sweep.tick(n) + sweep.shown(f'+{n} {mob} {what}', *[f'/execute if entity @e[type={t}]' for t in (mob, 'zombified_piglin', 'witch', 'lightning_bolt')],
                                                  f'/data get entity @e[type={mob},limit=1] Health', f'/data get entity @e[type={mob},limit=1] powered', f'/data get entity @e[type={mob},limit=1] Type')
            yield ops


if __name__ == '__main__':
    sweep.run('unsynced_bolt', groups())
