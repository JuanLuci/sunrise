#!/usr/bin/env python3
"""A projectile changes a block only if its owner, as it is now, may.

`Projectile.mayInteract`: a player's shot needs the player to be allowed there (the world border here; spawn
protection needs a dedicated server), a shot of any other loaded entity needs `mob_griefing`, and a shot of nobody's, or
of an owner that is gone, needs nothing. TNT also refuses an adventure player's shot unless the arrow's item can break
it. Burning shots at TNT, campfires, cauldrons, powder snow, pots and chorus flowers are compared in vanilla and in
Sunrise; a candle asks nobody.
"""
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

Y = 200
# UUIDUtil.createOfflinePlayerUUID("Player")
_digest = bytearray(hashlib.md5(b'OfflinePlayer:Player').digest())
_digest[6] = _digest[6] & 0x0f | 0x30
_digest[8] = _digest[8] & 0x3f | 0x80
PLAYER = ','.join(str(n) for n in struct.unpack('>4i', bytes(_digest)))
BLOCKS = ['tnt', 'campfire[lit=false]', 'candle', 'water_cauldron[level=3]', 'powder_snow', 'decorated_pot',
          'chorus_flower']
STATES = ['tnt', 'campfire[lit=true]', 'candle[lit=true]', 'water_cauldron[level=3]', 'water_cauldron[level=2]',
          'powder_snow', 'decorated_pot', 'chorus_flower', 'air']
# The owner's entity, and whether it comes before the shot, after it, or is gone by the time it hits.
OWNERS = {'cow': ('cow', 'before'), 'stand': ('armor_stand', 'before'), 'late cow': ('cow', 'after'),
          'late stand': ('armor_stand', 'after'), 'gone stand': ('armor_stand', 'gone'), 'gone cow': ('cow', 'gone'),
          'cow in the Nether': ('cow', 'nether')}
ITEMS = {'': '', 'plain': ',item:{id:"arrow",count:1}',
         'breaks tnt': ',item:{id:"arrow",count:1,components:{can_break:{blocks:"tnt"}}}',
         'may break pots and chorus': ',can_break:{blocks:["decorated_pot","chorus_flower"]}',
         'may break stone': ',can_break:{blocks:"stone"}',
         'breaks stone': ',item:{id:"arrow",count:1,components:{can_break:{blocks:"stone"}}}'}


def cases():
    """block, projectile, owner, mob_griefing, inside the border, game mode, arrow item."""
    for block in BLOCKS:
        # A burning trident lights nothing in Sunrise yet, whoever threw it.
        lights = block in ('tnt', 'campfire[lit=false]', 'candle')
        others = ('snowball',) if lights else ('snowball', 'trident')
        for owner in ['', 'player', *OWNERS]:
            for griefing in (True, False):
                yield block, 'arrow', owner, griefing, True, 'creative', ''
        for kind in others:
            for owner in ['', 'player', *OWNERS]:
                yield block, kind, owner, False, True, 'creative', ''
        for kind in ('arrow', *others):
            for owner in ('', 'player', 'cow'):
                yield block, kind, owner, True, False, 'creative', ''
    for block in ('tnt', 'campfire[lit=false]'):
        for mode in ('adventure', 'survival'):
            for item in ('plain', 'breaks tnt', 'breaks stone'):
                yield block, 'arrow', 'player', True, True, mode, item
            yield block, 'snowball', 'player', True, True, mode, ''
    for block in ('decorated_pot', 'chorus_flower'):
        for item in ('', 'may break pots and chorus', 'may break stone'):
            for owner in ('', 'player', 'cow', 'gone cow'):
                for mode in ('adventure', 'survival', 'creative by default adventure'):
                    yield block, 'arrow', owner, True, True, mode, item
        for kind in ('snowball', 'trident'):
            for mode in ('adventure', 'survival'):
                yield block, kind, 'player', True, True, mode, ''


def program():
    ops = []

    def cmd(text, label, **more):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label, **more})

    for rule in ('spawn_mobs', 'advance_time', 'advance_weather', 'spawn_phantoms'):
        cmd(f'/gamerule {rule} false', rule)
    cmd('/gamerule random_tick_speed 0', 'random ticks')
    cmd('/gamemode creative', 'mode', record=False)
    cmd('/worldborder damage amount 0', 'border damage')
    cmd('/forceload add 0 0', 'force')
    cmd('/execute in the_nether run forceload add 0 0', 'force the Nether')
    cmd(f'/setblock 1 {Y + 12} 1 barrier', 'perch')
    cmd(f'/tp @s 1.5 {Y + 13} 1.5', 'perch the player', record=False)
    ops.append({'op': 'settle', 'required_chunks': [[0, 0]]})
    for n, (block, kind, owner, griefing, inside, mode, item) in enumerate(cases()):
        name = (f'{kind} at {block}, owner {owner or "none"}, griefing {griefing}, '
                f'{"inside" if inside else "outside"}, {mode} {item}').rstrip()
        cmd('/worldborder center 0 0', f'{name}: border', record=False)
        cmd('/kill @e[type=!player]', f'{name}: kill', record=False)
        cmd('/execute in the_nether run kill @e[type=cow,distance=0..]', f'{name}: kill in the Nether', record=False)
        cmd(f'/fill 0 {Y - 1} 0 15 {Y + 8} 15 air strict', f'{name}: clear', record=False)
        ops.append({'op': 'tick', 'n': 3})
        cmd('/kill @e[type=!player]', f'{name}: kill', record=False)
        cmd(f'/fill 0 {Y - 1} 0 15 {Y - 1} 15 {"end_stone" if block == "chorus_flower" else "stone"}', f'{name}: floor')
        cmd(f'/setblock 8 {Y} 8 {block}', f'{name}: block', expect_result=1)
        cmd(f'/gamerule mob_griefing {str(griefing).lower()}', f'{name}: rule', record=False)
        cmd(f'/defaultgamemode {"adventure" if "default" in mode else "survival"}', f'{name}: default mode', record=False)
        cmd(f'/gamemode {mode.split()[0]}', f'{name}: mode', record=False)
        cmd(f'/worldborder set {1000 if inside else 100}', f'{name}: border size', record=False)
        if not inside:
            cmd('/worldborder center 500 500', f'{name}: border away', record=False)
        uuid, summon, when = PLAYER, None, None
        if owner in OWNERS:
            entity, when = OWNERS[owner]
            uuid = f'1,2,3,{n}'
            summon = f'summon {entity} 13.5 {Y} 13.5 {{NoAI:1b,Silent:1b,UUID:[I;{uuid}]}}'
            if when == 'nether':
                summon = 'execute in the_nether run ' + summon
        if when in ('before', 'nether', 'gone'):
            cmd('/' + summon, f'{name}: owner', expect_result=1)
        ops.append({'op': 'tick', 'n': 1})
        ops.append({'op': 'sync_randoms', 'uniquifier': 8600 + n, 'entity_id': 8_600_000 + 256 * n, 'level_seed': 8600 + n})
        # A cow takes 20 ticks to die and go: that shot falls slowly from higher up.
        slow = owner == 'gone cow'
        nbt = ('Motion:[0d,-0.2d,0d],NoGravity:1b' if slow else 'Motion:[0d,-0.9d,0d]') + ',Fire:200s' + (f',Owner:[I;{uuid}]' if owner else '') + ITEMS[item]
        cmd(f'/summon {kind} 8.5 {Y + (6.4 if slow else 3.4)} 8.5 {{{nbt}}}', f'{name}: shoot', expect_result=1)
        if when == 'after':
            cmd('/' + summon, f'{name}: owner', expect_result=1)
        if when == 'gone':
            cmd(f'/kill @e[type={entity}]', f'{name}: owner gone')
        if slow:
            ops.append({'op': 'tick', 'n': 24})
            cmd('/execute if entity @e[type=cow]', f'{name}: the owner is gone')
            cmd(f'/execute if entity @e[type={kind}]', f'{name}: the shot still flies')
            cmd(f'/execute if block 8 {Y} 8 {block.split("[")[0]}', f'{name}: before the hit')
            ops.append({'op': 'tick', 'n': 9})
        for tick in (3, 6):
            ops.append({'op': 'tick', 'n': 3})
            for state in STATES:
                cmd(f'/execute if block 8 {Y} 8 {state}', f'{name} tick {tick} {state}')
            cmd('/execute if entity @e[type=tnt]', f'{name} tick {tick} primed')
    cmd('/gamerule mob_griefing true', 'reset', record=False)
    cmd('/gamemode creative', 'reset', record=False)
    cmd('/defaultgamemode survival', 'reset', record=False)
    cmd('/worldborder center 0 0', 'reset', record=False)
    cmd('/worldborder set 59999968', 'reset', record=False)
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'item-projectile-owner-permission')]
    driver.corpus_module.groups = lambda: [('projectile owner permission', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
