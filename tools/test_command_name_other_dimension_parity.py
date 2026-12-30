#!/usr/bin/env python3
"""A command that names an entity of another dimension shows the entity's own name.

`Entity.getDisplayName` reads the entity itself, so its custom name, colour and type do not depend on the level the
command runs in; `/loot` also reads the type and the held item where the entity is. Each command runs in vanilla and in Sunrise from the Overworld on entities of the Nether, the End and
the Overworld.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

KINDS = {
    'mob': ('pig', 'NoAI:1b,NoGravity:1b,equipment:{mainhand:{id:"minecraft:diamond_pickaxe"}}'),
    'item': ('item', 'Item:{id:"minecraft:stone",count:3},NoGravity:1b,Age:-32768s'),
    'cart': ('chest_minecart', 'NoGravity:1b'),
    'boat': ('oak_boat', 'NoGravity:1b'),
    'stand': ('armor_stand', 'NoGravity:1b'),
    'marker': ('marker', 'data:{}'),
    'display': ('text_display', 'text:"t"'),
}
NAMES = {'named': ',CustomName:{text:"Far",color:"red"}', 'plain': ''}
LEVELS = {'nether': 'the_nether', 'end': 'the_end', 'here': 'overworld'}
COMMANDS = [
    'spectate {s}', 'fetchprofile entity {s}',
    'execute as {s} run loot spawn 0 100 0 mine 0 99 0 mainhand',
    'loot spawn 0 100 0 kill {s}', 'execute as {s} run loot spawn 0 100 0 kill @e[tag=near,limit=1]',
    'tellraw @a {{selector:"@e[tag=x]"}}', 'execute as {s} run me waves', 'execute as {s} run msg @a hi',
]


def program(level):
    ops = []
    where = LEVELS[level]

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': '/' + text, 'label': label})

    cmd('gamerule spawn_mobs false', 'no spawns')
    for name in dict.fromkeys(('overworld', where)):
        cmd(f'execute in {name} run forceload add 0 0', 'force')
    ops.append({'op': 'settle', 'required_chunks': [[0, 0]]})
    # The chunks of the other levels load beside the ticks: real time has to pass before their entities are found.
    ops.append({'op': 'tick', 'n': 200, 'pace_ms': 50})
    cmd(f'execute in {where} run fill 0 100 0 15 110 15 air', 'room')
    cmd(f'execute in {where} run fill 0 99 0 15 99 15 stone', 'floor')
    cmd('fill 0 99 0 15 99 15 stone', 'floor to mine')
    cmd('summon pig 9.5 100 9.5 {NoAI:1b,Tags:["near"]}', 'near')
    s = '@e[tag=x,limit=1]'
    for kind, (entity, nbt) in KINDS.items():
        for named, name in NAMES.items():
            for form in COMMANDS:
                text = form.format(s=s)
                label = f'{level}, {named} {kind}: {text}'
                spectate = form.startswith('spectate')
                cmd(f'execute in {where} run summon {entity} 4.5 102 4.5 {{{nbt},Tags:["x"]{name}}}', label + ' (summon)')
                if spectate:
                    cmd(text, label + ' (not a spectator)')
                    cmd('gamemode spectator', label + ' (mode)')
                cmd(text, label)
                if spectate:
                    cmd('spectate', label + ' (stop)')
                    cmd('execute in overworld run tp @s 0.5 120 0.5', label + ' (back)')
                    cmd('gamemode creative', label + ' (mode back)')
                cmd('kill @e[tag=x]', label + ' (clear)')
        ops.append({'op': 'tick', 'n': 1})
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'command-name-other-dimension')]
    driver.corpus_module.groups = lambda: [(f'names of entities in {k}', program(k)) for k in LEVELS]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
