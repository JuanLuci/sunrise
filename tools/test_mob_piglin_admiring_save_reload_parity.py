#!/usr/bin/env python3
"""A piglin saved while it admires an item still admires it after the world is loaded again, and one that refuses gold
after a hit still refuses it.

Piglins without AI keep their memories as saved, so the time left is compared too. One with AI is asked only whether
it still holds the item. The world is saved and loaded by tools/entity_save_reload.py on both servers.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import entity_save_reload as harness

ADMIRING = '"minecraft:admiring_item":{value:1b%s}'
DISABLED = '"minecraft:admiring_disabled":{value:1b,ttl:300L}'
INGOT = 'equipment:{offhand:{id:"minecraft:gold_ingot",count:1}}'
# (tag, memories, more)
CASES = [('held', ADMIRING % ',ttl:40L', INGOT + ',NoAI:1b'), ('forever', ADMIRING % '', INGOT + ',NoAI:1b'),
         ('seen', ADMIRING % ',ttl:40L', 'NoAI:1b'), ('baby', ADMIRING % ',ttl:40L', INGOT + ',NoAI:1b,IsBaby:1b'),
         ('refuses', DISABLED, 'NoAI:1b'), ('both', ADMIRING % ',ttl:40L' + ',' + DISABLED, INGOT + ',NoAI:1b'),
         ('awake', ADMIRING % ',ttl:100000L', INGOT)]
SETUP = [f'summon minecraft:piglin {2 + 2 * i}.5 -60 2.5 {{Tags:["{tag}"],PersistenceRequired:1b,'
         f'IsImmuneToZombification:1b,Brain:{{memories:{{{memories}}}}},{more}}}'
         for i, (tag, memories, more) in enumerate(CASES)]
PROBES = [(tag, f'data get entity @e[tag={tag},limit=1] Brain') for tag, *_ in CASES if tag != 'awake']
PROBES += [('awake memory', 'execute if data entity @e[tag=awake,limit=1] Brain.memories."minecraft:admiring_item"'),
           ('awake hand', 'data get entity @e[tag=awake,limit=1] equipment')]


def main():
    return harness.main('piglin-admiring', SETUP, PROBES, __doc__)


if __name__ == '__main__':
    raise SystemExit(main())
