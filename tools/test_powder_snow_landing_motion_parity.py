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
EXPLOSIONS = 'explosions:[{shape:"small_ball",colors:[I;255]}]'
VINE = [(0, Y, -1, 'stone'), (0, Y, 0, 'vine[north=true]')]
WALL = [(1, y, 0, 'stone') for y in range(Y - 2, Y + 2)]
SUNK = f'{STILL},Motion:[0.3d,0.0d,0.0d]'


def rocket(motion, extra=''):
    return (f'ShotAtAngle:1b,LifeTime:80,Motion:[{motion}],FireworksItem:{{id:"minecraft:firework_rocket",count:1,'
            f'components:{{"minecraft:fireworks":{{flight_duration:1b{extra}}}}}}}')


def rails(end):
    # Six rails on stone in the snow's top layer, then `end`.
    return ([(x, Y - 1, 0, 'stone') for x in range(-1, 5)]
            + [(x, Y, 0, 'rail[shape=east_west]') for x in range(-1, 5)] + end)


ON_RAILS = 'Motion:[0.4d,0.0d,0.0d]'
SLOPE = [(-1, Y, 0, 'stone'), (-1, Y + 1, 0, 'rail[shape=east_west]'), (0, Y - 1, 0, 'stone'),
         (0, Y, 0, 'rail[shape=ascending_west]'), (1, Y - 1, 0, 'stone'), (1, Y, 0, 'rail[shape=east_west]'),
         (2, Y, 0, 'powder_snow'), (3, Y, 0, 'powder_snow')]
SNOW_ON_TRACK = [(x, Y, 0, 'powder_snow') for x in range(5, 7)]
# Name, entity, its data, how far from its cell's corner it starts, how high over the snow, the blocks of the scene.
SCENES = [
    ('rocket down', 'firework_rocket', rocket('0.0d,-0.45d,0.0d'), 0.5, 6.0, []),
    ('rocket down aslant', 'firework_rocket', rocket('0.2d,-0.6d,0.1d'), 0.5, 7.0, []),
    ('rocket down from low', 'firework_rocket', rocket('0.0d,-0.45d,0.0d'), 0.5, 1.5, []),
    ('loaded rocket down', 'firework_rocket', rocket('0.0d,-0.45d,0.0d', ',' + EXPLOSIONS), 0.5, 6.0, []),
    ('loaded rocket aslant', 'firework_rocket', rocket('0.2d,-0.6d,0.1d', ',' + EXPLOSIONS), 0.5, 7.0, []),
    ('loaded rocket from low', 'firework_rocket', rocket('0.0d,-0.45d,0.0d', ',' + EXPLOSIONS), 0.5, 1.5, []),
    ('booted against a wall', 'zombie', f'{SUNK},{BOOTS}', 0.35, -1.5, WALL),
    ('endermite against a wall', 'endermite', SUNK, 0.4, -1.5, WALL),
    ('bare against a wall', 'zombie', SUNK, 0.35, -1.5, WALL),
    ('cart off the rails', 'minecart', ON_RAILS, 0.5, 0.0625, rails([])),
    ('cart into snow', 'minecart', ON_RAILS, 0.5, 0.0625, rails(SNOW_ON_TRACK)),
    ('hopper cart into snow', 'hopper_minecart', ON_RAILS, 0.5, 0.0625, rails(SNOW_ON_TRACK)),
    ('tnt cart into snow', 'tnt_minecart', ON_RAILS, 0.5, 0.0625, rails(SNOW_ON_TRACK)),
    ('cart downhill into snow', 'minecart', 'Motion:[0.2d,0.0d,0.0d]', -0.5, 1.0625, SLOPE),
    ('cart through a vine', 'minecart', 'Motion:[0.0d,-1.6d,0.0d]', 0.5, 5.0, VINE),
    ('rocket through a vine', 'firework_rocket', rocket('0.0d,-1.6d,0.0d'), 0.5, 5.3, VINE),
    ('item through a vine', 'item', 'Item:{id:"minecraft:stone",count:1},Motion:[0.0d,-1.6d,0.0d]', 0.5, 5.0, VINE),
    ('orb through a vine', 'experience_orb', 'Value:3s,Motion:[0.0d,-1.6d,0.0d]', 0.5, 5.0, VINE),
]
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
    cmd('/forceload add 32 0 47 47', 'force more', 3)
    cmd('/forceload add 0 32 31 47', 'force more', 2)
    ops.append({'op': 'settle', 'required_chunks': [[x, z] for x in range(3) for z in range(3)]})
    cmd(f'/fill 0 {Y - 3} 0 47 {Y - 3} 47 stone', 'scenes: floor')
    cmd(f'/fill 0 {Y - 2} 0 47 {Y - 1} 47 powder_snow', 'scenes: snow')
    ops.append({'op': 'sync_randoms', 'uniquifier': 4150, 'entity_id': 4_150_000, 'level_seed': 4150})
    for i, (name, kind, data, side, up, blocks) in enumerate(SCENES):
        x, z = 4 + 11 * (i % 4), 4 + 9 * (i // 4)
        for dx, y, dz, block in blocks:
            cmd(f'/setblock {x + dx} {y} {z + dz} {block}', f'{name}: {block}')
        cmd(f'/summon {kind} {x + side} {Y + up} {z + 0.5} {{Tags:["s{i}"],{data}}}', f'summon {name}', 1)
    for tick in range(1, 33):
        ops.append({'op': 'tick', 'n': 1})
        for i, (name, *_) in enumerate(SCENES):
            for field in FIELDS:
                cmd(f'/data get entity @e[tag=s{i},limit=1] {field}', f'{name} tick {tick} {field}')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'powder-snow-landing-motion')]
    driver.corpus_module.groups = lambda: [('powder snow landing', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
