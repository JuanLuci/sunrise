#!/usr/bin/env python3
"""A charged creeper gives one head for all it kills, and keeps its charge.

The kills come from `/damage ... by` and from its own blast, before and after the head dropped."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver


def quiet(*commands):
    return [{'op': 'cmd', 'cmd': c, 'record': False} for c in commands]


def shown(*commands):
    return [{'op': 'cmd', 'cmd': c} for c in commands]


def tick(n=1):
    return [{'op': 'tick', 'n': n}]


SETUP = quiet(
    '/forceload add 0 0', '/gamerule spawn_mobs false', '/gamerule random_tick_speed 0', '/gamerule advance_time false',
    '/gamerule advance_weather false', '/time set 6000', '/weather clear', '/difficulty normal', '/gamemode creative',
    '/scoreboard objectives add n dummy',
) + [{'op': 'settle', 'required_chunks': [[0, 0]]}] + quiet(
    '/fill 0 199 0 15 199 15 stone', '/fill 0 200 0 15 208 15 air', '/tp @s 14.5 200 14.5 0 0', '/kill @e[type=!player]') + tick(2)


def heads(label):
    return shown(
        '/execute store result score heads n if entity @e[type=item,nbt={Item:{id:"minecraft:zombie_head"}}]',
        '/scoreboard players get heads n', f'/say {label}')


def zombies(n, tag):
    return quiet(*[f'/summon zombie {2 + 2 * i}.5 200 4.5 {{NoAI:1b,PersistenceRequired:1b,Tags:["{tag}{i}"]}}' for i in range(n)])


def program():
    creeper = '@e[type=creeper,limit=1]'
    ops = quiet('/summon creeper 5.5 200 6.5 {NoAI:1b,PersistenceRequired:1b,powered:1b,Invulnerable:1b}') + zombies(3, 'a')
    for i in range(3):
        ops += shown(f'/damage @e[tag=a{i},limit=1] 1000 minecraft:mob_attack by {creeper}') + tick() + heads(f'kill {i}')
        ops += shown(f'/data get entity {creeper} powered')
    # Its blast afterwards is still a charged one, without a second head.
    ops += quiet('/kill @e[type=zombie]') + tick(25) + zombies(3, 'b')
    ops += quiet(f'/data merge entity {creeper} {{NoAI:0b,ignited:1b,Fuse:1s}}') + tick(3)
    ops += shown(f'/data get entity {creeper} powered', '/execute if entity @e[tag=b1,nbt=!{Health:20f}]') + heads('blast after a head')
    # A creeper that gave none before gives one for all three.
    ops += quiet('/kill @e[type=!player]') + tick(25) + quiet('/kill @e[type=!player]', '/fill 0 199 0 15 199 15 stone') + tick()
    ops += quiet(*[f'/summon zombie {4 + i}.5 200 4.5 {{NoAI:1b,PersistenceRequired:1b,Health:1f}}' for i in range(3)])
    ops += quiet('/summon creeper 5.5 200 5.5 {PersistenceRequired:1b,powered:1b,ignited:1b,Fuse:1s}') + tick(3)
    return ops + heads('first blast')


if __name__ == '__main__':
    driver.corpus_module.groups = lambda: [('charged heads', SETUP + program())]
    driver.main()
