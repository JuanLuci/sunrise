#!/usr/bin/env python3
"""The work stations through the player's own packets: put things in, take the result, then leave the menu in each way."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

SWORD = 'diamond_sword[damage=600,enchantments={"minecraft:sharpness":2}]'
BOOK = 'enchanted_book[stored_enchantments={"minecraft:sharpness":2}]'
TRIM = 'coast_armor_trim_smithing_template'
# block, own slots, items put into the slots, buttons or names after that, the result's slot
STATIONS = [
    ('anvil', 3, {0: SWORD, 1: 'diamond 8'}, [], 2),
    ('damaged_anvil', 3, {0: SWORD, 1: BOOK}, ['Blade'], 2),
    ('chipped_anvil', 3, {0: 'dirt 5'}, ['Earth'], 2),
    ('anvil', 3, {0: SWORD, 1: 'diamond_sword[damage=100]'}, [''], 2),
    ('grindstone', 3, {0: SWORD, 1: 'diamond_sword[damage=900,enchantments={"minecraft:unbreaking":3}]'}, [], 2),
    ('grindstone', 3, {0: BOOK}, [], 2),
    ('smithing_table', 4, {0: 'netherite_upgrade_smithing_template 2', 1: SWORD, 2: 'netherite_ingot 2'}, [], 3),
    ('smithing_table', 4, {0: TRIM + ' 3', 1: 'iron_chestplate', 2: 'emerald 3'}, [], 3),
    ('stonecutter', 2, {0: 'stone 5'}, [2], 1),
    ('loom', 4, {0: 'white_banner 3', 1: 'red_dye 3'}, [3], 3),
    ('loom', 4, {0: 'white_banner 3', 1: 'red_dye 3', 2: 'creeper_banner_pattern'}, [0], 3),
    ('cartography_table', 3, {0: 'filled_map[map_id=0] 3', 1: 'map 3'}, [], 2),
    ('cartography_table', 3, {0: 'filled_map[map_id=0] 3', 1: 'glass_pane 3'}, [], 2),
    ('enchanting_table', 2, {0: 'iron_sword', 1: 'lapis_lazuli 5'}, [0], 0),
    ('crafting_table', 10, {1: 'oak_log 5', 5: 'honey_bottle 3'}, [], 0),
    ('crafting_table', 10, {1: 'oak_log 5'}, [], 0),
    ('chest', 27, {0: 'dirt 5', 13: 'stone 7'}, [], 0),
    ('trapped_chest', 27, {0: 'dirt 5'}, [], 0),
    ('ender_chest', 27, {0: 'dirt 5'}, [], 0),
    ('barrel', 27, {0: 'dirt 5'}, [], 0),
    ('shulker_box', 27, {0: 'dirt 5'}, [], 0),
    ('hopper[enabled=false]', 5, {0: 'dirt 5'}, [], 0),
    ('dispenser', 9, {0: 'dirt 5'}, [], 0),
    ('dropper', 9, {0: 'dirt 5'}, [], 0),
    ('crafter', 9, {0: 'oak_log 5'}, [], 0),
    ('furnace', 3, {0: 'beef 5', 1: 'coal 2'}, [], 2),
    ('blast_furnace', 3, {0: 'raw_gold 5', 1: 'lava_bucket'}, [], 2),
    ('smoker', 3, {0: 'potato 5', 1: 'bamboo 64'}, [], 2),
    ('brewing_stand', 5, {0: 'potion[potion_contents="water"]', 3: 'nether_wart 2', 4: 'blaze_powder 2'}, [], 0),
    ('beacon', 1, {0: 'emerald'}, [], 0),
]
ENDINGS = ['close', 'take and close', 'take twice', 'break by command', 'break by hand', 'far away', 'another block', 'full inventory', 'dead', 'spectator',
           'number key', 'throw the result', 'drop from cursor']
STATS = ['anvil', 'grindstone', 'smithing_table', 'stonecutter', 'loom', 'cartography_table', 'crafting_table', 'furnace', 'blast_furnace', 'smoker',
         'brewingstand', 'beacon']


def look(label):
    return (sweep.window(label) + sweep.sent(label) + sweep.shown(label, '/data get entity @s Inventory', '/data get entity @s XpLevel', '/data get entity @s XpP',
                                                                 '/scoreboard players list @s')
            + sweep.entities(label) + sweep.dump(label, 203))


def fill(own, items):
    ops = []
    for n, (slot, item) in enumerate(items.items()):
        name, _, count = item.rpartition(' ')
        ops += sweep.quiet(f'/item replace entity @s hotbar.{n} with ' + (f'{name} {count}' if name and count.isdigit() else item))
    return ops


def put(own, items):
    ops = []
    for n, slot in enumerate(items):
        ops += sweep.click(own + 27 + n) + sweep.click(slot)
    return ops


def cases():
    for number, (block, own, items, actions, result) in enumerate(STATIONS):
        for ending in ENDINGS:
            label = f'{number} {block}: {ending}'
            ops = sweep.clear('stone') + sweep.quiet('/clear @s', '/xp set @s 30 levels', '/xp set @s 5 points', f'/setblock 7 200 7 {block}',
                                                     '/item replace entity @s weapon.offhand with air')
            if block == 'enchanting_table':
                ops += sweep.quiet('/fill 5 200 5 9 201 5 bookshelf')
            if block == 'beacon':
                ops += sweep.quiet('/fill 6 199 6 8 199 8 iron_block')
            ops += fill(own, items) + sweep.tick(1) + sweep.sync(300_000 + 100 * number) + sweep.sent('', False)
            ops += sweep.use_on(7, 200, 7) + look(label + ' (open)') + put(own, items)
            for action in actions:
                ops += sweep.rename(action) if isinstance(action, str) else sweep.button(action)
            ops += sweep.tick(1) + sweep.sent(label + ' (filled)')
            if ending == 'take and close':
                ops += sweep.click(result) + sweep.sent(label + ' (taken)') + sweep.click(own + 10)
            elif ending == 'take twice':
                ops += sweep.click(result, 0, 1) + sweep.tick(1) + sweep.click(result, 0, 1)
            elif ending == 'break by command':
                ops += sweep.quiet('/setblock 7 200 7 air')
            elif ending == 'break by hand':
                ops += [{'op': 'break', 'pos': [7, 200, 7]}]
            elif ending == 'far away':
                ops += sweep.quiet('/attribute @s minecraft:block_interaction_range base set 1')
            elif ending == 'another block':
                ops += sweep.quiet('/setblock 5 200 7 crafting_table') + sweep.use_on(5, 200, 7)
            elif ending == 'full inventory':
                ops += sweep.quiet(*[f'/item replace entity @s inventory.{i} with cobblestone 64' for i in range(27)],
                                   *[f'/item replace entity @s hotbar.{i} with cobblestone 64' for i in range(9)]) + sweep.click(result)
            elif ending == 'dead':
                ops += sweep.quiet('/kill @s') + sweep.tick(1) + sweep.entities(label + ' (dead)') + sweep.respawn() + sweep.packet_op(bytes([44]), queued=True)
            elif ending == 'spectator':
                ops += sweep.quiet('/gamemode spectator')
            elif ending == 'number key':
                ops += sweep.click(result, 4, 2)
            elif ending == 'throw the result':
                ops += sweep.click(result, 1, 4)
            elif ending == 'drop from cursor':
                ops += sweep.click(result) + sweep.click(-999)
            ops += sweep.tick(2)
            if ending in ('close', 'take and close', 'take twice', 'full inventory', 'number key', 'throw the result', 'drop from cursor'):
                ops += sweep.packet_op(bytes([19, 0]), 1) + sweep.tick(1)
            ops += look(label + ' (end)') + sweep.tick(12) + look(label + ' (later)')
            ops += sweep.packet_op(bytes([19, 0]), 1) + sweep.quiet('/attribute @s minecraft:block_interaction_range base set 60', '/gamemode survival', '/tp @s 8.5 211 8.5 0 0')
            if ending == 'dead':
                ops += sweep.quiet('/effect give @s resistance infinite 4 true', '/effect give @s saturation infinite 4 true',
                                   '/attribute @s minecraft:block_interaction_range base set 60', '/attribute @s minecraft:entity_interaction_range base set 60') + sweep.tick(70)
            yield ending, ops


def groups():
    ops = sweep.setup()
    for n, stat in enumerate(STATS):
        ops += sweep.quiet(f'/scoreboard objectives add s{n} minecraft.custom:minecraft.interact_with_{stat}')
    for n, stat in enumerate(['open_chest', 'open_enderchest', 'open_shulker_box', 'open_barrel', 'trigger_trapped_chest', 'inspect_hopper', 'inspect_dispenser',
                              'inspect_dropper', 'enchant_item', 'clean_shulker_box', 'drop']):
        ops += sweep.quiet(f'/scoreboard objectives add t{n} minecraft.custom:minecraft.{stat}')
    for n, item in enumerate(['diamond_sword', 'netherite_sword', 'stone_slab', 'oak_planks', 'filled_map', 'cooked_beef', 'white_banner', 'iron_chestplate']):
        ops += sweep.quiet(f'/scoreboard objectives add c{n} minecraft.crafted:minecraft.{item}')
    ops += sweep.accept_teleport() + sweep.quiet('/item replace entity @s weapon.mainhand with map') + [{'op': 'use_item'}] + sweep.tick(2) + sweep.shown('map', '/data get entity @s Inventory')
    yield ops
    only = [e for e in ENDINGS if e != 'dead']
    found = list(cases())
    for ending, ops in found:
        if ending in only:
            yield ops
    for ending, ops in found:
        if ending not in only:
            yield ops


if __name__ == '__main__':
    sweep.run('container_station_sweep', groups())
