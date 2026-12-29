#!/usr/bin/env python3
"""What an entity keeps of an item whose components its codec reads only in part, in vanilla and in Sunrise.

Each value of the component table of `test_command_block_entity_fields_parity` is given to a dropped item; every
fourth one also to the other entities that hold items, and merged into a dropped item that is already there.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver
from tools import test_command_block_entity_fields_parity as blocks

VALUES = ['{%s:%s}' % (name, value) for name, values in blocks.COMPONENTS.items() for value in values]
VALUES += ['{damage:3,enchantments:{sharpness:5,"a:gone":1},nope:2}', '{nope:1}', '3', '{"!damage":{}}', '{"!nope":{}}', '{creative_slot_lock:{}}']
OTHERS = [
    ('item_frame', 'Facing:1b,Invulnerable:1b,Fixed:1b,Item:%s', 'Item'),
    ('item_display', 'item:%s', 'item'),
    ('zombie', 'NoAI:1b,NoGravity:1b,equipment:{mainhand:%s}', 'equipment'),
    ('chest_minecart', 'NoGravity:1b,Items:[%s]', 'Items'),
    ('oak_chest_boat', 'NoGravity:1b,Items:[%s,{Slot:3b,id:"dirt"}]', 'Items'),
    ('donkey', 'NoAI:1b,NoGravity:1b,ChestedHorse:1b,Items:[%s]', 'Items'),
    ('allay', 'NoAI:1b,NoGravity:1b,Inventory:[%s]', 'Inventory'),
    ('villager', 'NoAI:1b,NoGravity:1b,Inventory:[%s,{id:"bread"}]', 'Inventory'),
    ('arrow', 'NoGravity:1b,item:%s', 'item'),
    ('trident', 'NoGravity:1b,item:%s', 'item'),
    ('snowball', 'NoGravity:1b,Item:%s', 'Item'),
    ('firework_rocket', 'LifeTime:9999,FireworksItem:%s', 'FireworksItem'),
    ('eye_of_ender', 'Item:%s', 'Item'),
]
SLOTTED = ('chest_minecart', 'oak_chest_boat', 'donkey')
# A dropped item without a readable stack isn't there at all.
STACKS = ['{}', '3', '{id:"nope"}', '{id:"stick",count:0}', '{id:"stick",count:200}', '{id:"stick",count:"a"}', '{id:"air"}', '{id:"A b"}',
          '{count:2}', '{id:"stick",count:2.9d}', '{id:"stick",junk:1}']


def groups():
    setup = ['/forceload add 0 0', '/gamerule send_command_feedback true', '/gamerule spawn_mobs false', '/gamerule mob_drops false', '/gamerule entity_drops false', '/fill -2 199 -2 4 199 4 stone']
    ops = [{'op': 'cmd', 'cmd': cmd, 'label': 'setup'} for cmd in setup] + [{'op': 'tick', 'n': 40, 'label': 'setup'}]

    def given(kind, data, field, label, more=()):
        for cmd in ('/summon %s 2.5 200 2.5 {Tags:["t"],%s}' % (kind, data), '/data get entity @e[tag=t,limit=1] ' + field, *more, '/kill @e[tag=t]'):
            ops.append({'op': 'cmd', 'cmd': cmd, 'label': label})
        # What a mob drops as it dies is its own random's.
        ops.append({'op': 'cmd', 'cmd': '/kill @e[type=!player]', 'label': label, 'record': False, 'trace': True})
        # A killed mob leaves the world some ticks later.
        ops.append({'op': 'tick', 'n': 21 if kind in ('zombie', 'donkey', 'allay', 'villager') else 1, 'label': label})

    for index, value in enumerate(['{id:"stick",components:%s}' % value for value in VALUES] + STACKS):
        merged = ['/data merge entity @e[tag=t,limit=1] {Item:%s}' % value, '/data get entity @e[tag=t,limit=1] Item']
        given('item', 'NoGravity:1b,PickupDelay:32767s,Item:' + value, 'Item', 'item ' + value)
        if index % 4 == 0 or index >= len(VALUES):
            given('item', 'NoGravity:1b,PickupDelay:32767s,Item:{id:"dirt"}', 'Item', 'merge ' + value, merged)
            for kind, data, field in OTHERS:
                stack = value.replace('{', '{Slot:0b,', 1).replace(',}', '}') if kind in SLOTTED and value[0] == '{' else value
                given(kind, data % stack, field, kind + ' ' + value)
    # An item entity without a stack is gone at once; the message still names it.
    for cmd in ('/summon item 2.5 200 2.5', '/summon item 2.5 200 2.5 {Tags:["t"],CustomName:"x",Item:{id:"nope"}}', '/execute if entity @e[tag=t]'):
        ops.append({'op': 'cmd', 'cmd': cmd, 'label': 'no stack'})
    whole = '/summon item 2.5 200 2.5 {Tags:["t"],NoGravity:1b,PickupDelay:32767s,Item:{id:"dirt"}}'
    for cmd in ('/data merge entity @e[tag=t,limit=1] {CustomName:"x",Item:{id:"nope"}}', '/data remove entity @e[tag=t,limit=1] Item',
                '/data modify entity @e[tag=t,limit=1] Item.id set value "nope"', '/execute store result entity @e[tag=t,limit=1] Item.id int 1 run random value 7..7'):
        for each in (whole, cmd, '/execute if entity @e[tag=t]', '/kill @e[tag=t]'):
            ops.append({'op': 'cmd', 'cmd': each, 'label': 'no stack'})
    # The same rule for the stacks within a stack, and what is left of one is an ordinary stack.
    bad = '{id:"stick",components:{damage:"a",custom_name:"n",nope:1}}'
    for name, inner in (('container', 'container:[{slot:0,item:%s},{slot:1,item:{id:"nope"}},{slot:2,item:{id:"dirt"}}]'),
                        ('bundle_contents', 'bundle_contents:[%s,{id:"dirt"}]'), ('charged_projectiles', 'charged_projectiles:[%s]')):
        for kind, data, field in [('item', 'PickupDelay:32767s,NoGravity:1b,Item:%s', 'Item')] + OTHERS:
            slot = 'Slot:0b,' if kind in SLOTTED else ''
            given(kind, data % ('{%sid:"stick",components:{%s}}' % (slot, inner % bad)), field, 'nested %s in %s' % (name, kind))
    for value in (bad, '{id:"stick",components:{nope:1}}'):
        # A hopper takes it, and then a plain one: they are one stack only if nothing is left on the first.
        ops.append({'op': 'cmd', 'cmd': '/setblock 0 199 0 hopper', 'label': 'taken'})
        for stack in (value, '{id:"stick"}'):
            ops.append({'op': 'cmd', 'cmd': '/summon item 0.5 200 0.5 {Tags:["t"],PickupDelay:32767s,Item:%s}' % stack, 'label': 'taken'})
            ops.append({'op': 'tick', 'n': 40, 'label': 'taken'})
            for cmd in ('/execute if entity @e[tag=t]', '/data get block 0 199 0 Items'):
                ops.append({'op': 'cmd', 'cmd': cmd, 'label': 'taken'})
        ops.append({'op': 'cmd', 'cmd': '/setblock 0 199 0 stone', 'label': 'taken'})
        ops.append({'op': 'cmd', 'cmd': '/kill @e[type=!player]', 'label': 'taken', 'record': False, 'trace': True})
    return [('entity item components', ops)]


if __name__ == '__main__':
    driver.corpus_module.groups = groups
    driver.main()
