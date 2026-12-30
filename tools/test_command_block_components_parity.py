#!/usr/bin/env python3
"""The components in the data of every block entity type, in vanilla and in Sunrise.

A block is set with components, some of which its own type also reads from an item. They are shown, merged, cloned, taken
through a structure template, rolled into the block's drop and placed again from it.

Left out: the sculk sensors, whose data holds the game time, and a loot table, which a template gives a random seed.
The entries of a `components` map are compared in any order: vanilla's follows identity hashes, new in every run.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

BLOCKS = [
    'furnace', 'smoker', 'blast_furnace', 'chest', 'trapped_chest', 'copper_chest', 'ender_chest', 'jukebox', 'dispenser', 'dropper',
    'oak_sign', 'oak_hanging_sign', 'spawner', 'creaking_heart', 'brewing_stand', 'enchanting_table', 'end_portal', 'beacon',
    'player_head', 'skeleton_skull', 'daylight_detector', 'hopper', 'comparator', 'white_banner', 'structure_block[mode=data]', 'end_gateway',
    'command_block', 'shulker_box', 'red_shulker_box', 'conduit', 'barrel', 'lectern', 'bell', 'jigsaw', 'campfire', 'soul_campfire',
    'bee_nest', 'beehive', 'sculk_catalyst', 'sculk_shrieker', 'chiseled_bookshelf',
    'oak_shelf', 'suspicious_sand', 'decorated_pot', 'crafter', 'trial_spawner', 'vault', 'test_block', 'test_instance_block',
    'copper_golem_statue', 'potent_sulfur',
]
KEPT = [
    'repair_cost:5',
    'custom_name:"n",container:[{slot:0,item:{id:"stick"}}],lock:{items:"stick"},container_loot:{loot_table:"chests/igloo_chest",seed:5L}',
    'banner_patterns:[{pattern:"creeper",color:"red"}],pot_decorations:{front:"angler_pottery_sherd"},note_block_sound:"a:b",'
    'profile:{name:"a"},bees:[{entity_data:{id:"bee"},ticks_in_hive:1,min_ticks_in_hive:2}],custom_data:{a:1}',
]
OWN = {
    'barrel': 'CustomName:"f",lock:{items:"dirt"},Items:[{Slot:1b,id:"stone",count:2}]',
    'white_banner': 'CustomName:"f",patterns:[{pattern:"base",color:"blue"}]', 'player_head': 'custom_name:"f",note_block_sound:"c:d"',
    'decorated_pot': 'sherds:{front:"brick",back:"archer_pottery_sherd"},item:{id:"stone"}', 'comparator': 'OutputSignal:7',
    'copper_golem_statue': 'CustomName:"f"', 'oak_sign': 'is_waxed:1b,front_text:{messages:["a","","",""]}', 'crafter': 'CustomName:"f"',
}
SAVE = 'structure_block[mode=save]{mode:"SAVE",name:"sunrise:components",sizeX:1,sizeY:1,sizeZ:1,posX:0,posY:1,posZ:0}'
HERE = 'block 2 200 2'


def commands(label, *lines):
    return [{'op': 'cmd', 'cmd': line, 'label': label} for line in lines]


def cases():
    ops = []
    for block in BLOCKS:
        given = [f'components:{{{kept}}}' for kept in KEPT]
        if block in OWN:
            given += [f'{data},{OWN[block]}' for data in given]
        for data in given:
            name = f'{block}{{{data}}}'
            ops += commands(
                name, f'/setblock 2 200 2 {name}', f'/data get {HERE}', f'/setblock 2 200 2 {name}',
                f'/data merge {HERE} {{components:{{rarity:"epic"}}}}', f'/data merge {HERE} {{components:{{rarity:"epic"}}}}', f'/data get {HERE}',
                '/clone 2 200 2 2 200 2 4 200 2', '/data get block 4 200 2',
                f'/setblock 2 199 2 {SAVE}', '/setblock 2 199 3 redstone_block', '/place template sunrise:components 8 200 2',
                '/data get block 8 200 2', '/setblock 2 199 3 stone', '/setblock 2 199 2 stone',
                '/loot replace entity @s weapon.mainhand mine 2 200 2 diamond_pickaxe[enchantments={silk_touch:1}]',
                '/data get entity @s SelectedItem', '/setblock 2 200 2 air')
            ops += [{'op': 'use_block', 'pos': [2, 199, 2], 'face': 1, 'sequence': 1}]
            ops += commands(
                name, f'/data get {HERE}', '/setblock 2 200 2 air', f'/setblock 2 200 2 {block}', f'/data get {HERE}',
                # Over a block that keeps others.
                f'/data merge {HERE} {{{data}}}', f'/data get {HERE}', '/clone 4 200 2 4 200 2 2 200 2', f'/data get {HERE}',
                f'/data modify {HERE} components."minecraft:repair_cost" set value 9', f'/data get {HERE}',
                f'/data remove {HERE} components', f'/data get {HERE}', f'/execute if data {HERE} components."minecraft:rarity"',
                '/setblock 2 200 2 air', '/setblock 4 200 2 air', '/setblock 8 200 2 air', '/item replace entity @s weapon.mainhand with air')
    return ops


def groups():
    setup = commands('setup', '/forceload add 0 0', '/gamemode creative @s', '/fill 0 199 0 15 199 15 stone', '/tp @s 2.5 200 5.5')
    setup += [{'op': 'wait_chunks', 'chunks': [[0, 0]]}, {'op': 'settle'}, {'op': 'tick', 'n': 40}, {'op': 'settle'}]
    return [('block components setup', setup), ('block components', cases())]


def any_order(record):
    """The feedback's text, the entries of its `components` map sorted."""
    text = '\n'.join(''.join(span[0] for span in line) for line in record['messages'])
    start = text.find('components: {') + len('components: {')
    if start < len('components: {'):
        return text
    depth, at, entries = 0, start, [start]
    while depth or text[at] != '}':
        depth += (text[at] in '[{') - (text[at] in ']}')
        at += 1
        if not depth and text[at:at + 2] == ', ':
            entries.append(at + 2)
    parts = [text[a:b].removesuffix(', ') for a, b in zip(entries, entries[1:] + [at])]
    return text[:start] + ', '.join(sorted(parts)) + text[at:]


def compare(vanilla, rust, comparison=None):
    found = exact(vanilla, rust, comparison)
    if found == 'messages' and vanilla['cmd'].startswith('/data get') and any_order(vanilla) == any_order(rust):
        return None if vanilla['results'] == rust['results'] else 'results'
    return found


exact, driver.compare = driver.compare, compare
driver.corpus_module.groups = groups
if __name__ == '__main__':
    driver.main()
