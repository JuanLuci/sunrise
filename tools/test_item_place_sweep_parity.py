#!/usr/bin/env python3
"""Every kind of block item put on every face with random looks and cursors, into water and plants, against partial blocks and with somebody in the way;
then the speed, the drops, the wear and the hunger of digging."""
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

CELLS = [(x, z) for z in (2, 6, 10, 13) for x in (2, 6, 10, 13)]
STEP = [(0, -1, 0), (0, 1, 0), (0, 0, -1), (0, 0, 1), (-1, 0, 0), (1, 0, 0)]
AGAINST = ['stone', 'stone_slab', 'oak_fence', 'glass', 'oak_leaves', 'oak_stairs', 'dirt', 'chest', 'cobblestone_wall', 'short_grass', 'snow[layers=3]', 'snow',
           'farmland', 'sand', 'soul_sand', 'ice', 'iron_bars', 'oak_trapdoor[open=true]', 'hopper[enabled=false]', 'jukebox']
INTO = ['water', 'lava', 'short_grass', 'fire', 'snow[layers=2]', 'vine', 'light', 'seagrass', 'dead_bush', 'glow_lichen']
WHO = ['cow', 'armor_stand', 'item', 'minecart', 'arrow', 'experience_orb', 'item_frame', 'end_crystal', 'oak_boat', 'marker', 'interaction', 'falling_block', 'bat', 'player']
SHAPES = ['stone', 'oak_slab', 'torch', 'oak_pressure_plate', 'oak_fence', 'oak_door', 'red_bed', 'snow', 'chest', 'ladder', 'white_carpet', 'rail', 'scaffolding', 'bamboo', 'hopper', 'poppy',
          'pointed_dripstone', 'candle', 'heavy_core', 'cactus']
TOOLS = ['air'] + [f'iron_{t}' for t in ('pickaxe', 'axe', 'shovel', 'hoe', 'sword')] + ['shears', 'wooden_pickaxe', 'golden_axe', 'netherite_pickaxe']


def placing():
    rng = random.Random(26)
    items = sweep.table('items.json')
    names = [b for b in sweep.blocks(3) if 'minecraft:' + b in items]
    cases = []
    for item in names:
        for face in range(6):
            cases.append((item, face, 'stone' if rng.random() < 0.5 else rng.choice(AGAINST), None, None))
        cases.append((item, rng.randrange(6), 'stone', rng.choice(INTO), None))
        cases.append((item, 1, 'stone', 'water', None))
        cases.append((item, 1, item + ' ', None, None))
    for who in WHO:
        for shape in SHAPES:
            cases.append((shape, 1, 'stone', None, who))
    for index, cells in sweep.rounds(cases, CELLS):
        yaw, pitch = rng.choice([-180, -135, -90, -44, 0, 30, 46, 90, 179]) + rng.random(), rng.choice([-90, -50, -20, 0, 30, 60, 90])
        round_name = f'round {index} yaw {yaw:.0f} pitch {pitch}: ' + '; '.join(f'{x},{z} {c}' for _, (x, z), c in cells)
        ops = sweep.quiet('/fill 0 200 0 15 209 15 air strict', '/fill 0 199 0 15 199 15 dirt strict', '/kill @e[type=!player]') + sweep.tick(1) + sweep.quiet('/kill @e[type=item]')
        ops += sweep.turn(yaw, pitch) + sweep.tick(1)
        for n, (x, z), (item, face, against, into, who) in cells:
            dx, dy, dz = STEP[face]
            ops += sweep.quiet(f'/setblock {x} 202 {z} {against.strip()} strict')
            if into:
                ops += sweep.quiet(f'/setblock {x + dx} {202 + dy} {z + dz} {into} strict')
            if who == 'player':
                ops += sweep.stand(x + 0.5, 203, z + 0.5, yaw, pitch)
            elif who:
                data = '{NoGravity:1b,NoAI:1b' + (',Item:{id:"minecraft:dirt",count:1}' if who == 'item' else ',BlockState:{Name:"minecraft:sand"},Time:1' if who == 'falling_block' else '') + '}'
                ops += sweep.quiet(f'/summon {who} {x}.5 203 {z}.5 {data}')
        ops += sweep.sent('', False)
        for n, (x, z), (item, face, against, into, who) in cells:
            cursor = [rng.choice([0.1, 0.4, 0.5, 0.6, 0.9]) for _ in range(3)]
            axis = (1, 1, 2, 2, 0, 0)[face]
            cursor[axis] = float(face in (1, 3, 5))
            ops += sweep.quiet(f'/item replace entity @s weapon.mainhand with {item.strip()} 3')
            ops += sweep.use_on_packet((x, 202, z), face, cursor, 0, n) + [{'op': 'close_menu'}]
            ops += sweep.shown(f'{(item, face, against, into, who)} yaw {yaw:.0f} pitch {pitch} cursor {cursor}', f'/clear @s {item.strip()} 0', '/clear @s')
        ops += sweep.dump(round_name, 206) + sweep.sent(round_name) + sweep.tick(2) + sweep.dump('+2 ' + round_name, 206)
        if cells[0][2][4] == 'player' or cells[-1][2][4] == 'player':
            ops += sweep.stand(8.5, 211, 8.5)
        yield ops


def speeds():
    every = sweep.blocks()
    for tool in TOOLS:
        for index, cells in sweep.rounds(every):
            ops = sweep.quiet('/fill 0 200 0 15 209 15 air strict', f'/item replace entity @s weapon.mainhand with {tool}')
            ops += sweep.quiet(*[f'/setblock {x} 200 {z} {block} strict' for _, (x, z), block in cells]) + sweep.tick(1)
            for _, (x, z), block in cells:
                ops += [{'op': 'destroy_progress', 'pos': [x, 200, z], 'label': f'{tool} on {block}'}]
            yield ops
    few = ['stone', 'oak_log', 'dirt', 'obsidian', 'cobweb', 'white_wool', 'oak_leaves', 'bamboo', 'short_grass', 'iron_ore', 'melon', 'spawner', 'glass', 'vine', 'cocoa']
    for tool in ('air', 'iron_pickaxe[enchantments={"minecraft:efficiency":5}]', 'golden_axe[enchantments={"minecraft:efficiency":1}]', 'iron_sword', 'shears[enchantments={"minecraft:efficiency":3}]', 'trident', 'mace', 'iron_spear'):
        for how, commands in {'haste': ['/effect give @s haste 100 1 true'], 'fatigue': ['/effect give @s mining_fatigue 100 0 true'], 'strong fatigue': ['/effect give @s mining_fatigue 100 4 true'],
                              'conduit': ['/effect give @s conduit_power 100 0 true'], 'both': ['/effect give @s conduit_power 100 2 true', '/effect give @s haste 100 0 true', '/effect give @s mining_fatigue 100 1 true'],
                              'water': ['/fill 7 211 7 9 213 9 water'], 'water and helmet': ['/fill 7 211 7 9 213 9 water', '/item replace entity @s armor.head with iron_helmet[enchantments={"minecraft:aqua_affinity":1}]'],
                              'speed attribute': ['/attribute @s minecraft:block_break_speed base set 2.5', '/attribute @s minecraft:mining_efficiency base set 7']}.items():
            ops = sweep.quiet('/fill 0 200 0 15 209 15 air strict', f'/item replace entity @s weapon.mainhand with {tool}', *commands)
            ops += sweep.quiet(*[f'/setblock {x} 200 {z} {block} strict' for (x, z), block in zip(sweep.CELLS, few)]) + sweep.tick(3)
            ops += [{'op': 'destroy_progress', 'pos': [x, 200, z], 'label': f'{tool} {how} on {block}'} for (x, z), block in zip(sweep.CELLS, few)]
            yield ops + sweep.quiet('/effect clear @s haste', '/effect clear @s mining_fatigue', '/effect clear @s conduit_power', '/fill 7 211 7 9 213 9 air', '/item replace entity @s armor.head with air',
                                    '/attribute @s minecraft:block_break_speed base reset', '/attribute @s minecraft:mining_efficiency base reset')


def digging():
    """Start, wait, stop, as a client sends it."""
    state = ('/data get entity @s Inventory', '/data get entity @s foodExhaustionLevel', '/data get entity @s foodLevel', '/data get entity @s XpTotal', '/scoreboard players list @s')
    tools = {'air': '', 'iron_pickaxe': '', 'iron_axe': '', 'iron_shovel': '', 'shears': '', 'iron_sword': '', 'trident': '', 'mace': '', 'last': 'iron_pickaxe[damage=249]', 'unbreaking': 'iron_pickaxe[damage=249,enchantments={"minecraft:unbreaking":3}]',
             'silk': 'iron_pickaxe[enchantments={"minecraft:silk_touch":1}]', 'fortune': 'iron_pickaxe[enchantments={"minecraft:fortune":3}]', 'unbreakable': 'iron_pickaxe[unbreakable={}]', 'custom': 'stick[tool={rules:[],default_mining_speed:20f,damage_per_block:3},max_damage=5,max_stack_size=1,damage=0]'}
    n = 0
    for tool, text in tools.items():
        for block in ('stone', 'dirt', 'oak_leaves', 'oak_log', 'short_grass', 'torch', 'diamond_ore', 'snow', 'ice', 'cobweb', 'oak_door', 'chest{Items:[{Slot:0b,id:"minecraft:dirt",count:3}]}', 'infested_stone', 'beehive', 'red_bed', 'sulfur_spike'):
            n += 1
            label = f'dig {block} with {tool}'
            ops = sweep.quiet('/fill 0 200 0 15 209 15 air strict', '/kill @e[type=!player]') + sweep.tick(1) + sweep.quiet('/kill @e[type=!player]', '/effect clear @s saturation', f'/setblock 7 200 7 {block}', f'/item replace entity @s weapon.mainhand with {text or tool}')
            ops += sweep.turn(0, 0) + sweep.tick(1) + sweep.sync(900_000 + n) + sweep.sent('', False) + sweep.dig(0, (7, 200, 7), 1, n)
            for t in range(5):
                ops += sweep.tick(1) + sweep.dump(label + f' +{t + 1}', 203)
            ops += sweep.dig(3, (7, 200, 7), 1, n + 1) + sweep.dump(label + ' stopped', 203) + sweep.tick(30) + sweep.dump(label + ' +30', 203) + sweep.shown(label, *state) + sweep.entities(label) + sweep.sent(label)
            for t in range(4):
                ops += sweep.tick(15) + sweep.dump(label + f' ++{t}', 203)
            yield ops + sweep.shown(label + ' (end)', *state) + sweep.dig(2, (7, 200, 7)) + sweep.quiet('/clear @s')
    for what in ('abort', 'another', 'tool changed', 'block changed', 'far', 'adventure', 'creative', 'creative sword', 'spectator'):
        n += 1
        ops = sweep.quiet('/fill 0 200 0 15 209 15 air strict', '/kill @e[type=!player]', '/setblock 7 200 7 stone', '/setblock 9 200 7 stone', '/item replace entity @s weapon.mainhand with iron_pickaxe', '/item replace entity @s hotbar.1 with dirt')
        ops += sweep.quiet(*{'adventure': ['/gamemode adventure'], 'creative': ['/gamemode creative'], 'spectator': ['/gamemode spectator'], 'creative sword': ['/gamemode creative', '/item replace entity @s weapon.mainhand with iron_sword']}.get(what, []))
        ops += sweep.turn(0, 0) + sweep.tick(1) + sweep.sent('', False) + sweep.dig(0, (7, 200, 7)) + sweep.tick(4)
        if what == 'abort':
            ops += sweep.dig(2, (7, 200, 7)) + sweep.tick(4)
        elif what == 'another':
            ops += sweep.dig(0, (9, 200, 7)) + sweep.tick(7) + sweep.dig(3, (9, 200, 7))
        elif what == 'tool changed':
            ops += sweep.packet_op(bytes([54, 0, 1]), queued=True) + sweep.tick(1)
        elif what == 'block changed':
            ops += sweep.quiet('/setblock 7 200 7 obsidian')
        elif what == 'far':
            ops += sweep.quiet('/attribute @s minecraft:block_interaction_range base set 1')
        ops += sweep.tick(8) + sweep.dig(3, (7, 200, 7)) + sweep.dump(what, 203) + sweep.tick(20) + sweep.dump(what + ' +20', 203) + sweep.shown(what, *state) + sweep.sent(what)
        yield ops + sweep.packet_op(bytes([54, 0, 0]), queued=True) + sweep.quiet('/gamemode survival', '/attribute @s minecraft:block_interaction_range base set 60') + sweep.tick(1)


def groups():
    ops = sweep.setup() + sweep.accept_teleport() + sweep.tick(1)
    for n, item in enumerate(['iron_pickaxe', 'iron_axe', 'shears', 'iron_sword', 'trident', 'mace', 'stick']):
        ops += sweep.quiet(f'/scoreboard objectives add u{n} minecraft.used:minecraft.{item}', f'/scoreboard objectives add b{n} minecraft.broken:minecraft.{item}')
    for n, block in enumerate(['stone', 'dirt', 'oak_log', 'short_grass', 'chest', 'ice', 'oak_door', 'red_bed', 'diamond_ore']):
        ops += sweep.quiet(f'/scoreboard objectives add m{n} minecraft.mined:minecraft.{block}')
    yield ops
    yield from digging()
    if 'dig' not in os.environ.get('SWEEP', ''):
        yield from speeds()
        yield from placing()


if __name__ == '__main__':
    sweep.run('item_place_sweep', groups())
