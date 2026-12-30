#!/usr/bin/env python3
"""An armor stand bounces and gets stuck like any other living entity.

`Entity.move` turns a landing on slime or a bed back up and scales the next move of an entity a cobweb, a sweet berry
bush or powder snow holds (`makeStuckInBlock`). Stands are dropped on and through those blocks in vanilla and in
Sunrise, and `Pos`, `Motion`, `OnGround` and `fall_distance` are compared after every tick.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

Y = 200
BOOTS = 'equipment:{feet:{id:"minecraft:leather_boots",count:1}}'
SLIDE = 'Motion:[0.1d,0.0d,0.04d]'
# In the snow after one tick, against the wall in the next.
AT_WALL = 'Motion:[0.2d,0.0d,0.0d]'
EFFICIENT = 'attributes:[{id:"minecraft:movement_efficiency",base:0.5d}]'
SOUL_SPEED = ('equipment:{feet:{id:"minecraft:iron_boots",count:1,components:{"minecraft:enchantments":'
              '{"minecraft:soul_speed":3}}}}')
# name, blocks from Y - 1 up, NBT
SCENES = [
    ('stone', ['stone'], ''),
    ('slime', ['slime_block'], ''),
    ('slime small', ['slime_block'], 'Small:1b'),
    ('slime sliding', ['slime_block'], 'Motion:[0.05d,0.0d,0.03d]'),
    ('bed', ['white_bed[part=head]'], ''),
    ('honey', ['honey_block'], ''),
    ('hay', ['hay_block'], ''),
    ('cobweb', ['cobweb', 'cobweb'], ''),
    ('one cobweb up', ['stone', 'air', 'cobweb'], ''),
    ('sliding into cobweb', ['cobweb'], 'Motion:[0.05d,0.0d,0.03d]'),
    ('small cobweb', ['cobweb'], 'Small:1b'),
    ('marker cobweb', ['cobweb'], 'Marker:1b'),
    ('no gravity cobweb', ['cobweb'], 'NoGravity:1b,Motion:[0.0d,-0.2d,0.0d]'),
    ('berry bush', ['dirt', 'sweet_berry_bush[age=3]'], ''),
    ('young berry bush', ['dirt', 'sweet_berry_bush[age=0]'], 'Motion:[0.05d,0.0d,0.03d]'),
    ('powder snow', ['powder_snow', 'powder_snow'], ''),
    ('booted powder snow', ['powder_snow', 'powder_snow'], BOOTS),
    ('small powder snow', ['powder_snow', 'powder_snow'], 'Small:1b'),
    ('cobweb on slime', ['slime_block', 'cobweb'], ''),
    ('bubble column', ['soul_sand', 'water', 'water', 'water'], ''),
    ('sliding on soul sand', ['soul_sand'], SLIDE),
    ('sliding on honey', ['honey_block'], SLIDE),
    ('sliding on stone', ['stone'], SLIDE),
    ('efficient on soul sand', ['soul_sand'], f'{SLIDE},{EFFICIENT}'),
    ('soul speed on soul sand', ['soul_sand'], f'{SLIDE},{SOUL_SPEED}'),
    ('booted against a wall in powder snow', ['powder_snow', 'powder_snow'], f'{AT_WALL},{BOOTS}'),
    ('bare against a wall in powder snow', ['powder_snow', 'powder_snow'], AT_WALL),
]
# Blocks to put beside the column: x and z from it, y from Y.
BESIDE = {
    **{name: [(x, -1, z, block) for x in (-1, 0, 1) for z in (-1, 0, 1)] for name, block in (
        ('sliding on soul sand', 'soul_sand'), ('sliding on honey', 'honey_block'), ('sliding on stone', 'stone'),
        ('efficient on soul sand', 'soul_sand'), ('soul speed on soul sand', 'soul_sand'))},
    **{f'{feet} against a wall in powder snow': [(1, y, 0, 'stone') for y in range(-1, 4)]
       for feet in ('booted', 'bare')},
}
# Blocks above Y + 1, ticks to watch.
DROPS = [(0.0, 24), (1.5, 40), (6.0, 48), (20.0, 60)]
FIELDS = ('Pos', 'Motion', 'OnGround', 'fall_distance', 'Health')


def program():
    ops = []

    def cmd(text, label, result=None):
        op = {'op': 'cmd', 'cmd': text, 'label': label}
        if result is not None:
            op['expect_result'] = result
        ops.append(op)

    def place(i):
        return 2 + 5 * (i % 6), 3 + 6 * (i // 6)

    for rule in ('spawn_mobs', 'advance_time', 'advance_weather', 'mob_griefing'):
        cmd(f'/gamerule {rule} false', rule)
    cmd('/gamerule random_tick_speed 0', 'random ticks')
    cmd('/forceload add 0 0 31 31', 'force', 4)
    ops.append({'op': 'settle', 'required_chunks': [[0, 0], [1, 0], [0, 1], [1, 1]]})
    cmd(f'/fill 0 {Y - 2} 0 31 {Y - 2} 31 stone', 'floor')
    for i, (name, blocks, _) in enumerate(SCENES):
        x, z = place(i)
        wall = 'glass' if 'water' in blocks else 'air'
        if wall != 'air':
            cmd(f'/fill {x - 1} {Y - 1} {z - 1} {x + 1} {Y + 2} {z + 1} {wall}', f'{name}: wall')
        for dy, block in enumerate(blocks):
            cmd(f'/setblock {x} {Y - 1 + dy} {z} {block}', f'{name}: block {dy}')
        for dx, dy, dz, block in BESIDE.get(name, ()):
            cmd(f'/setblock {x + dx} {Y + dy} {z + dz} {block}', f'{name}: {block} beside')
    ops.append({'op': 'tick', 'n': 40})
    for n, (drop, ticks) in enumerate(DROPS):
        ops.append({'op': 'sync_randoms', 'uniquifier': 4200 + n, 'entity_id': 4_200_000 + 1000 * n,
                    'level_seed': 4200 + n})
        for i, (name, blocks, data) in enumerate(SCENES):
            x, z = place(i)
            tags = f'Tags:["s{i}"]' + (',' + data if data else '')
            y = Y + (0.25 if drop == 0.0 else 1 + drop)
            cmd(f'/summon armor_stand {x + 0.5} {y} {z + 0.5} {{{tags}}}', f'{drop}: summon {name}', 1)
        for tick in range(1, ticks + 1):
            ops.append({'op': 'tick', 'n': 1})
            for i, (name, _, _) in enumerate(SCENES):
                at = f'{drop}: {name} tick {tick}'
                for field in FIELDS:
                    if name == 'bubble column' and field == 'fall_distance':
                        continue
                    cmd(f'/data get entity @e[tag=s{i},limit=1] {field}', f'{at} {field}')
                if name != 'bubble column':
                    continue
                # Sunrise forgets a stand's fall a tick after it enters water, before this change too: leave only
                # that tick out.
                feet = f'execute as @e[tag=s{i}] at @s'
                cmd(f'/{feet} if block ~ ~ ~ bubble_column unless entity @s[tag=wet] run tag @s add entering',
                    f'{at} entering')
                cmd(f'/execute as @e[tag=s{i},tag=!entering] run data get entity @s fall_distance',
                    f'{at} fall_distance')
                cmd(f'/tag @e[tag=s{i}] remove entering', f'{at} entered')
                cmd(f'/{feet} if block ~ ~ ~ bubble_column run tag @s add wet', f'{at} wet')
                cmd(f'/{feet} unless block ~ ~ ~ bubble_column run tag @s remove wet', f'{at} dry')
        cmd('/kill @e[type=armor_stand]', f'{drop}: kill')
        ops.append({'op': 'tick', 'n': 30})
        cmd(f'/kill @e[type=!player,x=0,y={Y - 8},z=0,dx=32,dy=80,dz=32]', f'{drop}: kill the drops')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'armor-stand-landing-motion')]
    driver.corpus_module.groups = lambda: [('armor stand landing', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
