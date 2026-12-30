#!/usr/bin/env python3
"""Everything that falls more than 2.5 blocks lands on powder snow before it sinks in.

`PowderSnowBlock.getCollisionShape` is a 0.9 high box for any entity whose `fallDistance` is above 2.5, not only for
living ones. Each entity is dropped over powder snow from a short, a middle and a long way up, in vanilla and in
Sunrise, and `Pos`, `Motion`, `OnGround` and `fall_distance` are compared after every tick. `sync_randoms` gives both
sides the same entity ids: an item at rest moves on the ticks its id picks.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

Y = 200
STILL = 'PersistenceRequired:1b,Silent:1b,attributes:[{id:"minecraft:movement_speed",base:0.0d}]'
BOOTS = 'equipment:{feet:{id:"minecraft:leather_boots",count:1}}'
BODIES = [
    ('item', 'item', 'Item:{id:"minecraft:stone",count:1}'),
    ('item 2', 'item', 'Item:{id:"minecraft:stick",count:1}'),
    ('item 3', 'item', 'Item:{id:"minecraft:apple",count:1}'),
    ('item 4', 'item', 'Item:{id:"minecraft:dirt",count:1}'),
    ('sliding item', 'item', 'Item:{id:"minecraft:egg",count:1},Motion:[0.05d,0.0d,0.03d]'),
    ('orb', 'experience_orb', 'Value:3s'),
    ('boat', 'oak_boat', ''),
    ('chest boat', 'oak_chest_boat', ''),
    ('minecart', 'minecart', ''),
    ('chest minecart', 'chest_minecart', ''),
    ('tnt minecart', 'tnt_minecart', ''),
    ('tnt', 'tnt', 'fuse:300s,Motion:[0.0d,0.0d,0.0d]'),
    ('falling block', 'falling_block', 'BlockState:{id:"minecraft:anvil"},Time:1'),
    ('cow', 'cow', STILL),
    ('zombie', 'zombie', STILL),
    ('zombie in leather boots', 'zombie', f'{STILL},{BOOTS}'),
    ('endermite', 'endermite', STILL),
    ('mannequin', 'mannequin', ''),
    ('chicken', 'chicken', STILL),
    ('horse', 'horse', STILL),
    ('spider', 'spider', STILL),
    ('slime', 'slime', f'Size:0,{STILL}'),
    ('raft', 'bamboo_raft', ''),
    ('hopper minecart', 'hopper_minecart', ''),
    ('arrow', 'arrow', 'Motion:[0.0d,-0.1d,0.0d]'),
    ('snowball', 'snowball', ''),
]
# Blocks above the snow, ticks to watch.
DROPS = [(2.25, 20), (4.0, 32), (12.0, 48)]
FIELDS = ('Pos', 'Motion', 'OnGround', 'fall_distance')


def program():
    ops = []

    def cmd(text, label, result=None):
        op = {'op': 'cmd', 'cmd': text, 'label': label}
        if result is not None:
            op['expect_result'] = result
        ops.append(op)

    for rule in ('spawn_mobs', 'advance_time', 'advance_weather', 'mob_griefing', 'mob_drops', 'entity_drops'):
        cmd(f'/gamerule {rule} false', rule)
    cmd('/gamerule random_tick_speed 0', 'random ticks')
    cmd('/forceload add 0 0 31 31', 'force', 4)
    ops.append({'op': 'settle', 'required_chunks': [[0, 0], [1, 0], [0, 1], [1, 1]]})
    for n, (drop, ticks) in enumerate(DROPS):
        cmd(f'/fill 0 {Y - 3} 0 31 {Y - 3} 31 stone', f'{drop}: floor')
        cmd(f'/fill 0 {Y - 2} 0 31 {Y - 1} 31 powder_snow', f'{drop}: snow', None if n else 2048)
        ops.append({'op': 'sync_randoms', 'uniquifier': 4100 + n, 'entity_id': 4_100_000 + 1000 * n,
                    'level_seed': 4100 + n})
        for i, (name, kind, data) in enumerate(BODIES):
            x, z = 2 + 5 * (i % 6) + 0.5, 3 + 6 * (i // 6) + 0.5
            tags = f'Tags:["b{i}"]' + (',' + data if data else '')
            cmd(f'/summon {kind} {x} {Y + drop} {z} {{{tags}}}', f'{drop}: summon {name}', 1)
        for tick in range(1, ticks + 1):
            ops.append({'op': 'tick', 'n': 1})
            for i, (name, _, _) in enumerate(BODIES):
                for field in FIELDS:
                    cmd(f'/data get entity @e[tag=b{i},limit=1] {field}', f'{drop}: {name} tick {tick} {field}')
        cmd(f'/kill @e[type=!player,x=0,y={Y - 8},z=0,dx=32,dy=80,dz=32]', f'{drop}: kill')
        ops.append({'op': 'tick', 'n': 30})
        cmd(f'/kill @e[type=!player,x=0,y={Y - 8},z=0,dx=32,dy=80,dz=32]', f'{drop}: kill the drops')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'powder-snow-landing-motion')]
    driver.corpus_module.groups = lambda: [('powder snow landing', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
