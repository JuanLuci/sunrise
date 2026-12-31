#!/usr/bin/env python3
"""A trader and an endermite whose time is up are not in the saved world.

They are summoned next to ones with time left, the world is saved and reloaded (tools/entity_save_reload.py), and each kind is counted on
vanilla's server and Sunrise's.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import entity_save_reload as harness

CASES = [(f'{kind}_{when}{"" if no_ai else "_ai"}', kind, f'{data},NoAI:{no_ai}b')
         for kind, over, left in (('wandering_trader', 'DespawnDelay:1', 'DespawnDelay:47000'),
                                  ('trader_llama', 'DespawnDelay:1', 'DespawnDelay:47000'),
                                  ('endermite', 'Lifetime:2399', 'Lifetime:0,PersistenceRequired:1b'))
         for when, data in (('over', over), ('left', left)) for no_ai in (1, 0)]
SETUP = ['scoreboard objectives add count dummy',
         'summon minecraft:marker 8.5 -60 8.5 {Tags:["here"]}']
SETUP += [f'summon minecraft:{kind} {2 + n}.5 -60 {4 + n % 3 * 3}.5 {{Tags:["{tag}"],Silent:1b,{data}}}' for n, (tag, kind, data) in enumerate(CASES)]
PROBES = [('the world is loaded', 'data get entity @e[tag=here,limit=1] Tags')]
for tag, _, _ in CASES:
    PROBES += [(f'{tag} from 0', f'scoreboard players set {tag} count 0'),
               (f'{tag} counted', f'execute as @e[tag={tag}] run scoreboard players add {tag} count 1'),
               (f'{tag} is', f'scoreboard players get {tag} count')]


def main():
    return harness.main('discarded-mob', SETUP, PROBES, __doc__)


if __name__ == '__main__':
    raise SystemExit(main())
