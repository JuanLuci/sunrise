#!/usr/bin/env python3
"""An End gateway lets the next entity in on vanilla's tick.

`TheEndGatewayBlockEntity.triggerCooldown` sets 40 ticks and queues a block event; the next tick's `runBlockEvents`,
before the entities, calls `triggerEvent`, which sets the 40 again. So the gateway is closed for 41 ticks after an
entity, and also after the cooldown it starts by itself every 2400 ticks of `Age`.

Two entities wait in one gateway, in vanilla and in Sunrise. After every tick `/execute if entity` tells whether each
is still there, so both must leave on the same tick. An entity with a `PortalCooldown` closes the gateway and stays.
A gateway replaced in the tick after an entry still gets the queued event.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

GATEWAY = 'setblock 2 200 2 end_gateway{Age:%dL,exit_portal:[I;8,210,8],ExactTeleport:1b}'
ITEM = 'item 2.5 200.2 2.5 {Tags:["%s"],NoGravity:1b,PickupDelay:32767s,Item:{id:"minecraft:%s",count:1}%s}'
FIRST, SECOND = ITEM % ('a', 'stone', ''), ITEM % ('b', 'dirt', '')
# name, the gateway's age, entities, ticks, {tick: command}
CASES = [
    ('two items', 200, [FIRST, SECOND], 45, {}),
    ('three items', 200, [FIRST, SECOND, ITEM % ('c', 'sand', '')], 86, {}),
    ('cooling item', 200, [ITEM % ('a', 'stone', ',PortalCooldown:20')], 86, {}),
    ('cooling arrow', 200, ['arrow 2.5 200.2 2.5 {Tags:["a"],NoGravity:1b,PortalCooldown:20}'], 86, {}),
    ('own cooldown', 2396, [], 50, {5: '/summon ' + FIRST}),
    ('replaced', 200, [FIRST, SECOND], 45, {1: ('/setblock 2 200 2 air', '/' + GATEWAY % 200)}),
    ('replaced later', 200, [FIRST, SECOND], 45, {5: ('/setblock 2 200 2 air', '/' + GATEWAY % 200)}),
]


def program():
    ops = []

    def cmd(text, label, result=None):
        op = {'op': 'cmd', 'cmd': text, 'label': label}
        if result is not None:
            op['expect_result'] = result
        ops.append(op)

    cmd('/gamerule spawn_mobs false', 'no spawns')
    cmd('/execute in minecraft:the_end run tp @s 8.5 230 8.5', 'to the End')
    ops.append({'op': 'settle'})
    for name, age, entities, ticks, changes in CASES:
        cmd('/' + GATEWAY % age, name + ': gateway', 1)
        for entity in entities:
            cmd('/summon ' + entity, name + ': summon', 1)
        for tick in range(1, ticks + 1):
            ops.append({'op': 'tick', 'n': 1})
            for tag in 'abc':
                cmd(f'/execute if entity @e[tag={tag},x=2,y=200,z=2,dx=0,dy=0,dz=0]', f'{name}: {tag} at {tick}')
            change = changes.get(tick, ())
            for text in (change,) if isinstance(change, str) else change:
                cmd(text, f'{name}: change at {tick}')
        cmd('/kill @e[type=!player]', name + ': kill')
        cmd('/setblock 2 200 2 air', name + ': remove')
        ops.append({'op': 'tick', 'n': 2})
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'gateway-cooldown-trip')]
    driver.corpus_module.groups = lambda: [('gateway cooldown trip', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
