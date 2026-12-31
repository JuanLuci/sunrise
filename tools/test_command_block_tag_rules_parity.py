#!/usr/bin/env python3
"""The rules of blocks under a data pack's own block tags, in vanilla and in Sunrise.

One pack gives blocks to the tags that plants, leaves, fire, water, fences, walls, portals and chests read. The same scene is
built with the pack on, off and on again, then with `/reload` after the pack's tag files leave its folder and after they come
back. Blocks already placed stay through each change of tags until a neighbour changes.
"""
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

GOLD, WEB = 'minecraft:gold_block', 'minecraft:cobweb'
TAGS = {
    'supports_sugar_cane': GOLD, 'supports_cactus': GOLD, 'supports_melon_stem': GOLD, 'supports_crimson_fungus': GOLD,
    'supports_crops': GOLD, 'cannot_support_snow_layer': GOLD, 'prevents_nearby_leaf_decay': GOLD, 'soul_fire_base_blocks': GOLD,
    'enables_bubble_column_push_up': GOLD, 'fences': WEB, 'wooden_fences': WEB, 'wall_post_override': WEB,
    'copper_chests': 'minecraft:chest', 'nether_portal_frame': GOLD,
}
# Each plant with the block that holds it in vanilla.
PLANTS = [('sugar_cane', 'sand'), ('cactus', 'sand'), ('melon_stem', 'farmland'), ('crimson_fungus', 'crimson_nylium'),
          ('wheat', 'farmland'), ('snow', 'stone'), ('soul_fire', 'soul_sand')]
GROUNDS = ['gold_block', 'iron_block']
FRAMES = [(1, 'gold_block'), (6, 'iron_block'), (11, 'obsidian')]
IN_PACK, ASIDE = 'datapacks/ground/data/minecraft/tags/block', 'waiting-block-tags'


def install(original):
    def installed(world, predicates, functions, jar, *rest, **named):
        original(world, predicates, functions, jar, *rest, **named)
        with zipfile.ZipFile(jar) as files:
            version = json.loads(files.read('version.json'))['pack_version']
        version = [version['data_major'], version['data_minor']]
        pack = world / 'datapacks/ground'
        tags = pack / 'data/minecraft/tags/block'
        tags.mkdir(parents=True, exist_ok=True)
        meta = {'pack': {'description': 'ground', 'min_format': version, 'max_format': version}}
        (pack / 'pack.mcmeta').write_text(json.dumps(meta), encoding='utf-8')
        for tag, block in TAGS.items():
            (tags / f'{tag}.json').write_text(json.dumps({'values': [block]}), encoding='utf-8')
    return installed


def groups():
    ops = []

    def run(label, *lines, ticks=0):
        ops.extend({'op': 'cmd', 'cmd': line, 'label': label} for line in lines)
        if ticks:
            ops.append({'op': 'tick', 'n': ticks})

    def plants():
        for row, ground in enumerate(GROUNDS):
            for i, (plant, own) in enumerate(PLANTS):
                yield 1 + 2 * i, 2 + 4 * row, plant, ground
        for i, (plant, own) in enumerate(PLANTS):
            yield 1 + 2 * i, 10, plant, own

    def build(label):
        run(label, '/fill 0 199 0 15 210 31 air', '/fill 0 198 0 15 198 31 stone', '/fill 0 199 0 15 199 11 stone', ticks=2)
        for x, z, plant, ground in plants():
            run(label, f'/setblock {x} 199 {z} {ground}')
            if plant == 'sugar_cane':
                run(label, f'/setblock {x} 199 {z + 1} water')
            run(label, f'/setblock {x} 200 {z} {plant}')
        for x, block in ((2, 'gold_block'), (6, 'iron_block'), (10, 'soul_sand')):
            run(label, f'/fill {x - 1} 199 13 {x + 1} 202 15 stone', f'/setblock {x} 199 14 {block}', f'/fill {x} 200 14 {x} 202 14 water')
        for x, block in ((2, 'gold_block'), (6, 'iron_block'), (10, 'oak_log')):
            run(label, f'/setblock {x} 199 18 {block}', f'/setblock {x + 1} 199 18 oak_leaves')
        for x, block in ((2, 'cobweb'), (6, 'torch')):
            run(label, f'/setblock {x} 199 21 oak_fence', f'/setblock {x + 1} 199 21 {block}',
                f'/fill {x} 199 24 {x + 2} 199 24 cobblestone_wall', f'/setblock {x + 1} 200 24 {block}')
        for x, block in ((2, 'chest'), (6, 'barrel')):
            run(label, f'/setblock {x} 199 28 {block}', f'/item replace block {x} 199 28 container.0 with diamond 3',
                f'/setblock {x} 199 28 copper_chest')
        for x, block in FRAMES:
            run(label, f'/fill {x} 199 31 {x + 3} 203 31 {block}', f'/fill {x + 1} 200 31 {x + 2} 202 31 air',
                f'/setblock {x + 1} 200 31 fire', ticks=2)

    def touch(label):
        run(label, *(f'/setblock {x + 1} 200 {z} light' for x, z, _, _ in plants()), ticks=30)

    def ask(label):
        run(label, *(f'/execute if block {x} 200 {z} {plant}' for x, z, plant, _ in plants()),
            *(f'/execute if block {x} {y} 14 bubble_column' for x in (2, 6, 10) for y in (200, 202)),
            *(f'/execute if block {x + 1} 199 18 oak_leaves[distance={n}]' for x in (2, 6, 10) for n in (1, 7)),
            *(f'/execute if block {x} 199 21 oak_fence[east=true]' for x in (2, 6)),
            *(f'/execute if block {x + 1} 199 24 cobblestone_wall[up=true]' for x in (2, 6)),
            *(f'/execute if items block {x} 199 28 container.* diamond' for x in (2, 6)),
            *(f'/execute if block {x + 2} 202 31 nether_portal' for x, _ in FRAMES))

    def switch(line, label):
        ops.extend([{'op': 'cmd', 'cmd': line, 'label': label}, {'op': 'settle'}, {'op': 'tick', 'n': 5}])

    def scene(label):
        build(label)
        touch(label)
        ask(label)

    def placed(label):
        ask(f'{label}, standing')
        run(label, *(f'/setblock {x + 1} 200 {z} air' for x, z, _, _ in plants()), ticks=30)
        ask(f'{label}, touched')

    run('setup', '/forceload add 0 0 15 31', '/tp @s 8.5 215 8.5', '/gamerule random_tick_speed 0', '/gamerule spawn_mobs false',
        '/gamerule advance_time false', '/gamerule advance_weather false', '/time set noon')
    ops.append({'op': 'settle'})
    scene('at open')
    switch('/datapack disable "file/ground"', 'disabled')
    placed('disabled')
    scene('disabled')
    switch('/datapack enable "file/ground"', 'enabled')
    scene('enabled')
    for label, source, target in (('tags taken out', IN_PACK, ASIDE), ('tags put back', ASIDE, IN_PACK)):
        ops.append({'op': 'move_in_world', 'from': source, 'to': target})
        switch('/reload', label)
        placed(label)
        scene(label)
    return [('block tag rules', ops)]


driver.install_datapack_fixtures = install(driver.install_datapack_fixtures)
driver.corpus_module.groups = groups
if __name__ == '__main__':
    driver.main()
