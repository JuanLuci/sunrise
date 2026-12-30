#!/usr/bin/env python3
"""Clicks from the off hand that put gear on a mob or feed a nautilus from a bucket, with the main hand empty and full."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

TAME = ',Tame:1b'
# A nautilus is tame when it has an owner.
OWNED = ',Owner'
# mob, its data, slot, the off hand's gear, other gear for the main hand
GEAR = [
    ('pig', '', 'saddle', 'saddle', 'saddle'), ('strider', '', 'saddle', 'saddle', 'saddle'),
    ('horse', TAME, 'saddle', 'saddle', 'saddle'), ('camel', '', 'saddle', 'saddle', 'saddle'),
    ('horse', TAME, 'body', 'iron_horse_armor', 'golden_horse_armor'),
    ('nautilus', OWNED, 'saddle', 'saddle', 'saddle'), ('zombie_nautilus', OWNED, 'saddle', 'saddle', 'saddle'),
    ('nautilus', OWNED, 'body', 'iron_nautilus_armor', 'golden_nautilus_armor'),
    ('zombie_nautilus', OWNED, 'body', 'iron_nautilus_armor', 'golden_nautilus_armor'),
    ('llama', TAME, 'body', 'white_carpet', 'blue_carpet'), ('trader_llama', TAME, 'body', 'white_carpet', 'blue_carpet'),
    ('happy_ghast', '', 'body', 'red_harness', 'blue_harness'), ('sulfur_cube', '', 'body', 'dirt', 'oak_planks'),
]
# A main hand these mobs pass on, so a player's client goes on to click with the off hand.
PASSING = ('pig', 'strider', 'happy_ghast')
FED = [('baby', ',Age:-24000', 'tropical_fish_bucket'), ('hurt', ',Health:3f' + OWNED, 'tropical_fish_bucket'),
       ('full', OWNED, 'tropical_fish_bucket'), ('wild', '', 'pufferfish_bucket')]

worn = 0


def quiet(*commands):
    return [{'op': 'cmd', 'cmd': c, 'record': False} for c in commands]


def scene(n, mob, nbt, mode, main, off, hands, reads):
    who = f'0000000b-0000-0000-0000-{n:012x}'
    ops = quiet('/kill @e[type=!player]') + [{'op': 'tick', 'n': 21}] + quiet('/kill @e[type=!player]', '/clear @s', f'/gamemode {mode} @s')
    ops += quiet(f'/summon {mob} 8.5 200 8.5 {{NoAI:1b,PersistenceRequired:1b,UUID:[I;11,0,0,{n}]{nbt.removesuffix(OWNED)}}}',
                 *[f'/data modify entity {who} Owner set from entity @s UUID'] * nbt.endswith(OWNED),
                 f'/item replace entity @s weapon.mainhand with {main}', f'/item replace entity @s weapon.offhand with {off}')
    ops += [{'op': 'tick', 'n': 1}]
    for hand in hands:
        ops += [{'op': 'entity_interact', 'uuid': who, **({'off_hand': True} if hand == 'off' else {})}]
    ops += [{'op': 'cmd', 'cmd': c} for c in [f'/data get entity {who} {path}' for path in reads]
            + [f'/execute if data entity {who} equipment', '/data get entity @s Inventory', '/data get entity @s equipment']]
    return ops + quiet('/ride @s dismount', '/tp @s 8.5 200 13.5 180 0')


def groups():
    yield 'setup', quiet(
        '/forceload add 0 0', '/gamerule spawn_mobs false', '/gamerule mob_drops false', '/gamerule advance_time false', '/tp @s 8.5 200 13.5 180 0') + [
        {'op': 'wait_chunks', 'chunks': [[0, 0]]}, {'op': 'settle'}] + quiet(
        '/fill 0 199 0 15 199 15 stone', '/fill 0 200 0 15 208 15 air', '/attribute @s minecraft:entity_interaction_range base set 32')
    n = 0
    for mob, nbt, slot, gear, other in GEAR:
        ops = []
        for mode in ('survival', 'creative'):
            for main in ('air', 'stone 5', f'{other}[custom_name="Main"]'):
                for hands in (('off',), ('main', 'off')) if mob in PASSING and main in ('air', 'stone 5') else (('off',),):
                    n += 1
                    ops += scene(n, mob, nbt, mode, main, f'{gear}[custom_name="Off"]', hands, [f'equipment.{slot}'])
        yield f'{gear} on {mob}', ops
    for label, nbt, bucket in FED:
        ops = []
        for mode in ('survival', 'creative'):
            for main in ('air', 'stone 5', 'water_bucket'):
                for hands in (('off',), ('off', 'off')) if mode == 'creative' else (('off',),):
                    n += 1
                    ops += scene(n, 'nautilus', nbt, mode, main, bucket, hands, ['Health', 'Age'])
            n += 1
            ops += scene(n, 'nautilus', nbt, mode, bucket, 'stone 5', ('main',), ['Health', 'Age'])
        yield f'{bucket} on a {label} nautilus', ops


def main():
    compare = driver.compare

    def counted(v, r, *rest):
        global worn
        worn += v['cmd'].startswith('/execute if data entity') and v['results'] == [[True, 1]]
        return compare(v, r, *rest)

    driver.compare = counted
    scenes = list(groups())
    driver.corpus_module.groups = lambda: scenes
    dressed = sum(op.get('cmd', '').startswith('/execute if data entity') for name, ops in scenes if 'nautilus' not in name or 'bucket' not in name for op in ops)
    try:
        driver.main()
    finally:
        # Every click with gear dresses the mob, or the scenes prove nothing.
        assert worn == dressed, f'vanilla dressed the mob in {worn} of {dressed} scenes'


if __name__ == '__main__':
    main()
