#!/usr/bin/env python3
"""What `/setblock`, `/fill` and `/clone` leave of a block's contents when a copper chest or a copper golem statue goes over it, in
vanilla and in Sunrise.

A data pack puts other blocks in the `copper_chests` and `copper_golem_statues` tags. Each block with a name, items or a loot
table is replaced by copper chests of other ages, statues and plain blocks; the block entity, the drops and a slot are read
back. The lines both servers log for a block entity of the wrong type are compared too.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

TAGS = {
    'copper_chests': ['chest', 'trapped_chest', 'barrel', 'hopper', 'furnace', 'stone'],
    'copper_golem_statues': ['barrel', 'copper_chest', 'campfire'],
}
ITEMS = 'Items:[{Slot:0b,id:"minecraft:stick",count:3}]'
NAMED = '{CustomName:"kept",' + ITEMS + '}'
OLD = ['chest' + NAMED, 'chest[type=left]' + NAMED, 'trapped_chest' + NAMED, 'barrel' + NAMED, 'hopper' + NAMED, 'dispenser' + NAMED,
       'furnace{CustomName:"kept",Items:[{Slot:2b,id:"minecraft:stick",count:3}]}', 'campfire{Items:[{Slot:0b,id:"minecraft:beef",count:1}]}',
       'copper_chest' + NAMED, 'exposed_copper_chest' + NAMED, 'waxed_copper_chest{lock:{items:"minecraft:stick"}}',
       'copper_chest{LootTable:"minecraft:chests/simple_dungeon",LootTableSeed:5L}', 'chest{LootTable:"minecraft:chests/simple_dungeon",LootTableSeed:5L}',
       'copper_golem_statue', 'weathered_copper_golem_statue', 'stone']
NEW = ['copper_chest', 'waxed_oxidized_copper_chest[facing=east]', 'exposed_copper_chest{CustomName:"new"}', 'copper_golem_statue',
       'waxed_copper_golem_statue', 'chest', 'trapped_chest', 'barrel', 'hopper', 'furnace', 'campfire', 'stone']
HOW = ['setblock 2 200 2 {} replace', 'setblock 2 200 2 {} strict', 'setblock 2 200 2 {} destroy', 'fill 2 200 2 3 200 2 {}',
       'fill 2 200 2 2 200 2 {} replace']


def program():
    ops = [{'op': 'cmd', 'cmd': c, 'label': 'bench'} for c in ('/forceload add 0 0', '/kill @e[type=!player]')]
    ops.append({'op': 'tick', 'count': 40, 'label': 'bench'})

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label})

    def over(old, how, label):
        for text in ('/fill 2 200 2 3 200 2 air strict', '/kill @e[type=item]', f'/setblock 2 200 2 {old}', how, '/data get block 2 200 2',
                     '/execute as @e[type=item] run data get entity @s Item.id', '/item replace block 2 200 2 container.1 with dirt',
                     '/data get block 2 200 2'):
            cmd(text, label)
    for old in OLD:
        for new in NEW:
            for how in HOW:
                over(old, '/' + how.format(new), f'{old.split("{")[0]} -> {new}: {how}')
        for new in ('copper_chest{CustomName:"copied"}', 'exposed_copper_chest', 'barrel'):
            cmd(f'/setblock 5 200 5 {new}', 'clone')
            over(old, '/clone 5 200 5 5 200 5 2 200 2', f'{old.split("{")[0]} -> {new}: clone')
    return ops


def with_tags(install):
    def run(world, *args, **more):
        install(world, *args, **more)
        for name, values in TAGS.items():
            path = Path(world) / 'datapacks' / 'command-selector-fixture' / 'data' / 'minecraft' / 'tags' / 'block' / f'{name}.json'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps({'values': values}), encoding='utf-8')
    return run


def logged(path):
    return re.findall(r'Found mismatched block entity.*', path.read_text(encoding='utf-8', errors='replace'))


def main():
    driver.install_datapack_fixtures = with_tags(driver.install_datapack_fixtures)
    driver.corpus_module.advancement_loot_fixtures = lambda names: ({}, {'fixture:none': {'type': 'minecraft:generic', 'pools': []}})
    driver.corpus_module.groups = lambda: [('contents under a copper chest', program())]
    result = driver.main()
    if '--work-dir' in sys.argv:
        work = Path(sys.argv[sys.argv.index('--work-dir') + 1])
        vanilla, rust = (logged(work / name) for name in ('java.log', 'rust.log'))
        # Vanilla's console may hold each line twice, once per appender.
        vanilla, rust = (list(dict.fromkeys(lines)) for lines in (vanilla, rust))
        same = sum(a == b for a, b in zip(vanilla, rust))
        print(f'log lines: {same}/{max(len(vanilla), len(rust))} match')
        if vanilla != rust:
            return 1
    return result


if __name__ == '__main__':
    raise SystemExit(main())
