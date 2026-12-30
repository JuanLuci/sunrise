#!/usr/bin/env python3
"""A survival player uses items in the air until they are finished: health, food, effects, inventory, entities, sounds."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

def groups():
    yield sweep.setup()
    items = [k.removeprefix('minecraft:') for k in sweep.table('items.json')]
    skip = {'air', 'barrier', 'lava_bucket'}  # lava kills the player
    potions = sorted(sweep.table('registries.json')['minecraft:potion']['entries'])
    cases = [i for i in items if i not in skip]
    cases += [f'{i}[potion_contents={{potion:"{p}"}}]' for i in ('potion', 'splash_potion', 'lingering_potion') for p in potions]
    cases += [f'ominous_bottle[ominous_bottle_amplifier={n}]' for n in range(5)] + [f'goat_horn[instrument="minecraft:{n}_goat_horn"]' for n in ('ponder', 'sing', 'seek', 'feel')]
    look = ['/data get entity @s Inventory', '/data get entity @s active_effects', '/data get entity @s Health', '/data get entity @s foodLevel',
            '/data get entity @s foodSaturationLevel', '/data get entity @s foodExhaustionLevel', '/data get entity @s AbsorptionAmount',
            '/data get entity @s equipment', '/data get entity @s XpTotal']
    for index, batch in sweep.rounds(cases, [None] * 20):
        ops = sweep.clear()
        for n, _, item in batch:
            ops += sweep.quiet('/effect clear @s', '/tp @s 8.5 200 8.5 0 60', '/gamemode survival', '/damage @s 6 generic') + sweep.tick(12)
            ops += sweep.quiet('/effect give @s hunger 1 200 true') + sweep.tick(20) + sweep.quiet('/effect clear @s') + sweep.sync(n)
            ops += sweep.quiet(f'/item replace entity @s weapon.mainhand with {item} 1') + sweep.tick(1) + sweep.sent('', False)
            ops += [{'op': 'use_item', 'sequence': n + 1, 'yaw': 0.0, 'pitch': 60.0}] + sweep.shown(item, look[0])
            for wait in (1, 40):
                ops += sweep.tick(wait) + sweep.shown(f'+{wait} {item}', *look) + sweep.entities(f'+{wait} {item}') + sweep.sent(f'+{wait} {item}')
            ops += [{'op': 'close_menu'}] + sweep.quiet('/effect clear @s', '/effect give @s instant_health 1 10 true', '/effect give @s saturation 1 100 true',
                               '/clear @s', '/kill @e[type=!player]', '/ride @s dismount') + sweep.tick(2)
        yield ops


if __name__ == '__main__':
    sweep.run('item_use_sweep', groups())
