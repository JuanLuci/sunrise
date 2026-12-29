#!/usr/bin/env python3
"""The transfer cooldown of a hopper placed by an item or a structure template, in vanilla and in Sunrise.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver


def commands(label, *lines):
    return [{'op': 'cmd', 'cmd': line, 'label': label} for line in lines]


COOLDOWNS = ['', 'TransferCooldown:7', 'TransferCooldown:40', 'TransferCooldown:0', 'TransferCooldown:-5', 'TransferCooldown:12b', 'TransferCooldown:9.7d',
             'TransferCooldown:20,Items:[{Slot:0b,id:"minecraft:stone",count:9}]', 'CustomName:"x"']


def watched(label, pos):
    ops = []
    for wait in (1, 1, 5, 14):
        ops += commands(label, f'/data get block {pos}') + [{'op': 'tick', 'n': wait}]
    return ops + commands(label, f'/data get block {pos}')


def cases():
    ops = []
    for data in COOLDOWNS:
        item = f'hopper[block_entity_data={{id:"minecraft:hopper",{data}}}]' if data else 'hopper'
        # The first hopper leaves a cooldown behind it.
        for before in ('air', 'hopper{TransferCooldown:30}'):
            label = f'{item} after {before}'
            ops += commands(label, '/setblock 2 200 2 air', f'/setblock 2 200 2 {before}', '/setblock 2 200 2 air',
                            '/item replace entity @s weapon.mainhand with ' + item)
            ops += [{'op': 'use_block', 'pos': [2, 199, 2], 'face': 1, 'sequence': 1}] + watched(label, '2 200 2')
            ops += commands(label, '/item replace entity @s weapon.mainhand with air')
        label = f'template of {{{data}}}'
        ops += commands(
            label, '/setblock 2 200 2 air', f'/setblock 2 200 2 hopper{{{data}}}',
            '/setblock 2 199 2 structure_block[mode=save]{mode:"SAVE",name:"sunrise:kept",sizeX:1,sizeY:1,sizeZ:1,posX:0,posY:1,posZ:0}',
            '/setblock 2 199 3 redstone_block', '/setblock 5 200 2 hopper{TransferCooldown:30}', '/place template sunrise:kept 5 200 2')
        ops += watched(label, '5 200 2')
        ops += commands(label, '/setblock 2 199 3 stone', '/setblock 2 199 2 stone', '/setblock 2 200 2 air', '/setblock 5 200 2 air')
    return ops


def groups():
    setup = commands('setup', '/forceload add 0 0', '/gamemode creative @s', '/fill 0 199 0 15 199 15 stone', '/tp @s 2.5 200 5.5')
    setup += [{'op': 'wait_chunks', 'chunks': [[0, 0]]}, {'op': 'settle'}, {'op': 'tick', 'n': 40}, {'op': 'settle'}]
    return [('container hopper cooldown setup', setup), ('container hopper cooldown', cases())]


driver.corpus_module.groups = groups
if __name__ == '__main__':
    driver.main()
