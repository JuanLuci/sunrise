#!/usr/bin/env python3
"""A donkey, mule or llama with a chest saves its `Items` list even when it is empty.

`AbstractChestedHorse.addAdditionalSaveData` opens the list whenever `hasChest()`, then adds the filled slots. Each
animal is summoned in vanilla and in Sunrise with an empty chest, with an item, with its chest emptied by a command
and without a chest, and `/data get entity` reads `Items` and `ChestedHorse` back. A horse never carries a chest.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

ANIMALS = ['donkey', 'mule', 'llama', 'trader_llama', 'horse']
ITEM = '{Slot:0b,id:"minecraft:stone",count:3}'
CASES = [
    ('empty', 'ChestedHorse:1b', None),
    ('empty list', 'ChestedHorse:1b,Items:[]', None),
    ('filled', 'ChestedHorse:1b,Items:[' + ITEM + ']', None),
    ('emptied', 'ChestedHorse:1b,Items:[' + ITEM + ']', 'item replace entity @n[tag=c] horse.0 with air'),
    ('no chest', 'ChestedHorse:0b,Items:[' + ITEM + ']', None),
    ('no chest tag', '', None),
]



def program():
    ops = []

    def cmd(text, label, result=None):
        op = {'op': 'cmd', 'cmd': text, 'label': label}
        if result is not None:
            op['expect_result'] = result
        ops.append(op)

    cmd('/tick freeze', 'freeze')
    cmd('/gamerule spawn_mobs false', 'no spawns')
    cmd('/forceload add 0 0', 'force', 1)
    ops.append({'op': 'settle', 'required_chunks': [[0, 0]]})
    for animal in ANIMALS:
        for name, fields, then in CASES:
            label = f'{animal} {name}'
            nbt = ','.join(filter(None, ['NoAI:1b', 'NoGravity:1b', 'Tame:1b', 'Strength:3', 'Tags:["c"]', fields]))
            cmd(f'/summon {animal} 4.5 200 4.5 {{{nbt}}}', label + ': summon', 1)
            if then:
                cmd('/' + then, label + ': change')
            cmd('/data get entity @n[tag=c] ChestedHorse', label + ': ChestedHorse')
            cmd('/data get entity @n[tag=c] Items', label + ': Items')
            cmd('/kill @e[tag=c]', label + ': kill')
            cmd('/kill @e[type=item]', label + ': drops')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'chested-horse-items-save')]
    driver.corpus_module.groups = lambda: [('chested horse items', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
