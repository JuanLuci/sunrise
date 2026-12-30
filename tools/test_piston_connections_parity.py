#!/usr/bin/env python3
"""A fence, a wall, a pane or a bell beside a piston keeps or loses its connection while the piston moves, as in vanilla.

They ask `isFaceSturdy(level, pos, ...)` of the neighbour that changed, and a moving piston answers with the shape of its
block entity. Normal and sticky pistons in the six directions have one such block at a time beside the base, the cell of
the head, or the way of a stone they push. They extend, retract, and extend again. After every tick both sides tell the
block's state and whether what stands on it is still there. Vanilla's pistons must be out or in as the power says, or
the harness stops.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

SIDES = {'down': (0, -1, 0), 'up': (0, 1, 0), 'north': (0, 0, -1), 'south': (0, 0, 1), 'west': (-1, 0, 0),
         'east': (1, 0, 0)}
OPPOSITE = {'north': 'south', 'south': 'north', 'west': 'east', 'east': 'west'}
CLOCKWISE = {'north': 'east', 'east': 'south', 'south': 'west', 'west': 'north'}
# The block, the states asked for ({back} is the side of the piston), and whether stone closes its far side.
BESIDE = [
    ('oak_fence', ['{back}=true'], False), ('nether_brick_fence', ['{back}=true'], False),
    ('iron_bars', ['{back}=true'], False), ('glass_pane', ['{back}=true'], True),
    ('cobblestone_wall', ['{back}=low', '{back}=tall', 'up=true'], False),
    ('cobblestone_wall', ['{back}=low', '{back}=tall', 'up=true'], True),
    ('bell[attachment=double_wall,facing={back}]', ['attachment=double_wall', 'attachment=single_wall'], True),
    ('bell[attachment=single_wall,facing={back}]', ['attachment=double_wall', 'attachment=single_wall'], False),
    ('oak_wall_hanging_sign[facing={turned}]', ['facing={turned}'], False),
]
ON_TOP = ['white_carpet', 'candle', 'lantern', 'torch', 'stone_pressure_plate']
STEP, ROW, HEIGHT = 6, 20, 100
# Each direction has its own cleared square of this side.
SIDE = 128


def cells(facing):
    for kind in ('piston', 'sticky_piston'):
        for side in OPPOSITE:
            if side == facing:
                continue
            for block, states, closed in BESIDE:
                # Beside the base, the head's cell, and that and the next with a stone to push. Behind them is the piston.
                for reach, stone in ((0, 0),) if side == OPPOSITE.get(facing) else ((0, 0), (1, 0), (1, 1), (2, 1)):
                    yield kind, side, block, states, closed, reach, stone, None
            for block, states, closed in BESIDE[:1] + BESIDE[4:6]:
                for top in ON_TOP:
                    yield kind, side, block, states, closed, 0, 0, top


def program(facing):
    ops = []
    left = SIDE * list(SIDES).index(facing)

    def cmd(text, label, **expect):
        ops.append({'op': 'cmd', 'cmd': '/' + text, 'label': label, **expect})

    cmd('gamerule spawn_mobs false', 'no spawns')
    cmd('gamerule random_tick_speed 0', 'no random ticks')
    cmd('forceload remove all', 'force')
    cmd(f'forceload add {left} 0 {left + SIDE - 1} {SIDE - 1}', 'force')
    chunks = range(SIDE // 16)
    ops.append({'op': 'settle', 'required_chunks': [[left // 16 + x, z] for x in chunks for z in chunks]})
    for x in chunks:
        at = left + 16 * x
        cmd(f'fill {at} {HEIGHT - 2} 0 {at + 15} {HEIGHT + 2} {SIDE - 1} air strict', 'clear')
    scenes = []
    for i, (kind, side, block, states, closed, reach, stone, top) in enumerate(cells(facing)):
        at = (left + 3 + STEP * (i % ROW), HEIGHT, 3 + STEP * (i // ROW))
        names = {'back': OPPOSITE[side], 'turned': CLOCKWISE[side]}
        base = [a + reach * b for a, b in zip(at, SIDES[facing])]
        by, far = ([a + n * b for a, b in zip(base, SIDES[side])] for n in (1, 2))
        what = f'{kind} {facing}, {block.format(**names)} on its {side}, {reach} ahead'
        what += ', stone to push' * stone + ', closed' * closed + f', {top} on it' * bool(top)
        scenes.append((what, kind, at, block.format(**names), [s.format(**names) for s in states], by,
                       far if closed else None, [a + b for a, b in zip(at, SIDES[facing])] if stone else None, top))

    def spot(at, up=0):
        return f'{at[0]} {at[1] + up} {at[2]}'

    for what, kind, at, block, _, by, far, stone, top in scenes:
        cmd(f'setblock {spot(at)} {kind}[facing={facing}]', what)
        for spare in (far, stone):
            if spare:
                cmd(f'setblock {spot(spare)} stone', what)
        cmd(f'setblock {spot(by)} {block}', what)
        if top:
            cmd(f'setblock {spot(by, 1)} {top}', what)
    ops.append({'op': 'tick', 'n': 5})
    # Neither the front nor a side that holds a block.
    power_at = 1 if facing == 'down' else -1
    for power, ticks in ((True, 5), (False, 5), (True, 5), (False, 1), (True, 4)):
        for what, _, at, *_ in scenes:
            cmd(f'setblock {spot(at, power_at)} {"redstone_block" if power else "air"}', f'{what}, power {power}')
        for n in range(ticks):
            ops.append({'op': 'tick', 'n': 1})
            for what, _, _, block, states, by, _, _, top in scenes:
                when = f'{what}, power {power}, tick {n}'
                for state in states:
                    cmd(f'execute if block {spot(by)} {block.partition("[")[0]}[{state}]', f'{when}, {state}')
                if top:
                    cmd(f'execute if block {spot(by, 1)} {top}', f'{when}, on it')
        if ticks == 5:
            for what, kind, at, *_ in scenes:
                cmd(f'execute if block {spot(at)} {kind}[extended={str(power).lower()}]',
                    f'{what}, power {power}, the piston', expect_result=1)
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'piston-connections')]
    driver.corpus_module.groups = lambda: [(f'piston connections, {facing}', program(facing)) for facing in SIDES]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
