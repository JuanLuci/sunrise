#!/usr/bin/env python3
"""The order `/data get entity` lists an entity's fields in.

`CompoundTag` is a Java hash map: two keys that share a bucket are listed as they were written, so the text shows which
one the entity wrote first: the fields of every entity, of a living one, of a mob, then those of its type. Each entity
type is summoned with as many of the common fields as it takes, and some ride another. The order of the fields both games list is compared, not
their values.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import lab, test_command_exec_parity as driver  # noqa: E402

# A player and a fishing bobber can't be summoned; a dragon and a wither break the floor, and lightning is gone at once.
LEFT_OUT = {'player', 'fishing_bobber', 'ender_dragon', 'wither', 'lightning_bolt'}
GIVEN = {'item': 'Item:{id:"stick"},PickupDelay:32767s,', 'item_frame': 'Facing:1b,Fixed:1b,', 'glow_item_frame': 'Facing:1b,Fixed:1b,',
         'falling_block': 'BlockState:{Name:"stone"},', 'painting': 'variant:"kebab",', 'cushion': 'Fixed:1b,'}
COMMON = ('Tags:["t"],NoGravity:1b,Silent:1b,Glowing:1b,CustomName:"n",CustomNameVisible:1b,data:{a:1},TicksFrozen:9,HasVisualFire:1b,'
          'Invulnerable:1b,PortalCooldown:7')
MOB = ',NoAI:1b,PersistenceRequired:1b,Age:0,LeftHanded:1b'
# Sunrise keeps these fields on them, though the types don't know them; more fields make a larger table, in another order.
NO_MOB_FIELDS = {'chest_minecart', 'cushion', 'fireball', 'firework_rocket', 'furnace_minecart', 'hopper_minecart', 'interaction',
                 'minecart', 'painting', 'shulker_bullet', 'tnt', 'tnt_minecart'}
RIDERS = ('chicken', 'cow', 'pig', 'sheep', 'zombie')
READ = '/data get entity @e[tag=t,limit=1]'
READ_RIDER = '/data get entity @e[tag=t,limit=1] Passengers[0]'


def kinds():
    report = json.loads((lab.RESOURCES / 'registries.json').read_text(encoding='utf-8'))
    report = report.get('registries', report)
    entries = report['minecraft:entity_type']
    names = entries['entries'] if isinstance(entries, dict) and 'entries' in entries else entries
    return sorted(name.removeprefix('minecraft:') for name in names if name.removeprefix('minecraft:') not in LEFT_OUT)


def groups():
    setup = ['/forceload add 0 0', '/gamerule spawn_mobs false', '/gamerule mob_drops false', '/fill 0 199 0 5 199 5 stone']
    ops = [{'op': 'cmd', 'cmd': cmd, 'label': 'setup'} for cmd in setup] + [{'op': 'tick', 'n': 40, 'label': 'setup'}]
    for kind in kinds():
        given = GIVEN.get(kind, '') + COMMON + ('' if kind in NO_MOB_FIELDS else MOB)
        for command in (f'/summon {kind} 2.5 200 2.5 {{{given}}}', READ, '/tag @e[tag=t,limit=1] add more', READ):
            ops.append({'op': 'cmd', 'cmd': command, 'label': kind})
        ops.append({'op': 'cmd', 'cmd': '/kill @e[type=!player]', 'label': kind, 'record': False, 'trace': True})
        ops.append({'op': 'tick', 'n': 21, 'label': kind})
    for kind in RIDERS:
        given = f'Tags:["t"],NoGravity:1b,NoAI:1b,Passengers:[{{id:{kind},{COMMON.replace('"t"', '"r"')}{MOB}}}]'
        for command in (f'/summon cow 2.5 200 2.5 {{{given}}}', READ, READ_RIDER, '/tag @e[tag=r,limit=1] add more', READ_RIDER):
            ops.append({'op': 'cmd', 'cmd': command, 'label': f'{kind} rides'})
        ops.append({'op': 'cmd', 'cmd': '/kill @e[type=!player]', 'label': kind, 'record': False, 'trace': True})
        ops.append({'op': 'tick', 'n': 21, 'label': kind})
    # Asleep: each reads where it sleeps, and both games list it.
    for kind in ('villager', 'zombie', 'cow'):
        for part, z in (('foot', 3), ('head', 2)):
            ops.append({'op': 'cmd', 'cmd': f'/setblock 2 200 {z} red_bed[facing=north,part={part},occupied=true] strict', 'label': 'setup'})
        given = 'Tags:["t"],NoAI:1b,Silent:1b,PersistenceRequired:1b,Age:0,sleeping_pos:[I;2,200,2]'
        for command in (f'/summon {kind} 2.5 200.5625 2.5 {{{given}}}', READ, f'{READ} sleeping_pos', '/tag @e[tag=t,limit=1] add more', READ):
            ops.append({'op': 'cmd', 'cmd': command, 'label': f'{kind} asleep'})
        ops.append({'op': 'cmd', 'cmd': '/kill @e[type=!player]', 'label': kind, 'record': False, 'trace': True})
        ops.append({'op': 'tick', 'n': 21, 'label': kind})
    return [('entity field order', ops)]


def fields(record):
    """The names of the outermost compound of the text, in order."""
    text = ''.join(part[0] for message in record['messages'] for part in message)
    names, depth, quote, word = [], 0, None, ''
    for char in text[text.find('{'):]:
        if quote:
            quote = None if char == quote else quote
        elif char in '"\'':
            quote = char
        elif char in '{[':
            depth, word = depth + 1, ''
        elif char in '}]':
            depth -= 1
        elif depth == 1 and char == ':':
            names.append(word.strip())
        elif char == ',':
            word = ''
        else:
            word += char
    return names


def main():
    driver.corpus_module.groups = groups
    whole = driver.compare

    def compare(v, r, comparison=None):
        if v['cmd'] not in (READ, READ_RIDER) or comparison:
            return whole(v, r, comparison)
        left, right = fields(v), fields(r)
        if not left or not right:
            return 'no fields' if left != right else None
        return None if [n for n in left if n in right] == [n for n in right if n in left] else 'order'
    driver.compare = compare
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
