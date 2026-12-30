#!/usr/bin/env python3
"""The first direction of a slime, a magma cube and a sulfur cube is a random one, not the yaw it is placed with.

Eight cubes of a kind hang in the air, where none may pick a new direction. After three ticks those that still face
south are counted: all of them would, if the first direction were the placed yaw."""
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


def program():
    ops = []
    for kind in ('slime', 'magma_cube', 'sulfur_cube'):
        ops += quiet(*[f'/summon {kind} {1.5 + 1.7 * i} 204 8.5 {{NoGravity:1b,Silent:1b,PersistenceRequired:1b,Size:0,Rotation:[0f,0f]}}'
                       for i in range(8)])
        ops += tick(5) + shown(f'/say {kind}', f'/execute if entity @e[type={kind}]')
        ops += quiet(f'/execute store result score south n if entity @e[type={kind},y_rotation=-1..1]')
        ops += shown('/execute if score south n matches 4..') + quiet('/kill @e[type=!player]') + tick(22) + quiet('/kill @e[type=!player]') + tick()
    return ops


if __name__ == '__main__':
    driver.corpus_module.groups = lambda: [('cube directions', SETUP + program())]
    driver.main()
