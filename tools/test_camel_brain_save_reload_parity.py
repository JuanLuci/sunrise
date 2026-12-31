#!/usr/bin/env python3
"""The brain of a camel and of a happy ghast keeps its cooldowns and its panic when the world is saved and loaded again.

Camels, camel husks, happy ghasts and ghastlings are summoned with and without these memories, the world is saved and reloaded
(tools/entity_save_reload.py), and each `Brain` is read with `/data get` on vanilla's server and Sunrise's.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import entity_save_reload as harness

KINDS = {'camel': 'camel', 'camel_husk': 'camel_husk', 'happy_ghast': 'happy_ghast', 'ghastling': 'happy_ghast'}
MEMORIES = {'temptation_cooldown_ticks': '33', 'gaze_cooldown_ticks': '170', 'is_panicking': '1b'}
SAVED = 'Brain:{memories:{%s}}' % ','.join(f'"minecraft:{name}":{{value:{value}}}' for name, value in MEMORIES.items())
CASES = [('all', SAVED), ('empty', 'Brain:{memories:{}}'), ('none', '')]
KEEP = 'NoAI:1b,NoGravity:1b,Silent:1b,PersistenceRequired:1b'

AGE = {'ghastling': ',Age:-24000,AgeLocked:1b'}
# Only a camel has the memory of its last gaze.
KEPT = {name: [m for m in MEMORIES if 'camel' in name or not m.startswith('gaze')] for name in KINDS}

SETUP = [f'summon minecraft:{kind} {3 + 5 * i}.5 -60 {2 + 5 * k}.5 {{Tags:["{name}_{tag}"],{KEEP}{AGE.get(name, "")}{"," + data if data else ""}}}'
         for k, (name, kind) in enumerate(KINDS.items()) for i, (tag, data) in enumerate(CASES)]
PROBES = [(f'{name} {tag} {memory}', f'data get entity @e[tag={name}_{tag},limit=1] Brain.memories."minecraft:{memory}"')
          for name in KINDS for tag, _ in CASES[:1] for memory in KEPT[name]]
PROBES += [(f'{name} no gaze', f'execute unless data entity @e[tag={name}_all,limit=1] Brain.memories."minecraft:gaze_cooldown_ticks"')
           for name in KINDS if len(KEPT[name]) < len(MEMORIES)]
PROBES += [(f'{name} {tag}', f'data get entity @e[tag={name}_{tag},limit=1] Brain') for name in KINDS for tag, _ in CASES[1:]]


def main():
    return harness.main('camel-brain', SETUP, PROBES, __doc__)


if __name__ == '__main__':
    raise SystemExit(main())
