#!/usr/bin/env python3
"""What a killed mob drops starts at its feet, as on vanilla.

`Entity.spawnAtLocation` puts an item at the entity's own position and `LivingEntity.dropExperience` awards the orbs
there. Each case kills one mob in the air and reads `Pos` of the item or orb before the next tick moves it: the loot
table's items, the equipment it held, a saddle, a carried block and the experience, by `/kill` and by a player's blow.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

HELD = 'equipment:{mainhand:{id:"stick"},head:{id:"stone"}},drop_chances:{mainhand:2.0f,head:2.0f}'
MOBS = {'zombie': HELD, 'skeleton': HELD, 'husk': HELD, 'villager': HELD, 'copper_golem': HELD, 'iron_golem': HELD,
        'fox': 'equipment:{mainhand:{id:"stick"}},drop_chances:{mainhand:2.0f}', 'sheep': 'Color:3b', 'cow': '',
        'pig': 'equipment:{saddle:{id:"saddle"}},drop_chances:{saddle:2.0f}', 'chicken': 'IsChickenJockey:0b',
        'enderman': 'carriedBlockState:{Name:"dirt"}', 'ghast': HELD, 'spider': HELD, 'slime': 'Size:0',
        'wither': 'Health:300f', 'ravager': '', 'horse': 'Tame:1b,equipment:{saddle:{id:"saddle"}}',
        'donkey': 'Tame:1b,ChestedHorse:1b,Items:[{Slot:0b,id:"stick",count:3}]', 'armor_stand': HELD}
SPOTS = (0.5, 200, 0.5), (3.25, 200.75, 5.875)


def program():
    ops = []

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label})
    cmd('/gamerule spawn_mobs false', 'no spawns')
    cmd('/tp @s 8.5 230 8.5', 'out of the way')
    cmd('/forceload add 0 0', 'loaded')
    ops.append({'op': 'tick', 'n': 40})
    for kind, more in MOBS.items():
        for x, y, z in SPOTS:
            for how, blow in (('killed', '/kill @e[tag=m]'), ('struck', '/damage @e[tag=m,limit=1] 1000 player_attack by @s')):
                name = f'{kind} at {x} {y} {z} {how}'
                cmd(f'/summon {kind} {x} {y} {z} {{Tags:["m"],NoAI:1b,NoGravity:1b{"," * bool(more)}{more}}}', f'{name}: summon')
                cmd(blow, f'{name}: blow')
                for what in 'item', 'experience_orb':
                    near = f'@e[type={what},sort=arbitrary,limit=1]'
                    cmd(f'/data get entity {near} Pos', f'{name}: {what}')
                    # Every one of them, however many it dropped.
                    cmd(f'/execute positioned {x} {y} {z} if entity @e[type={what},distance=0.0001..]', f'{name}: {what} elsewhere')
                cmd('/kill @e[type=!player]', f'{name}: clean')
                ops.append({'op': 'tick', 'n': 21})
                cmd('/kill @e[type=!player]', f'{name}: clean again')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'loot-death-place')]
    driver.corpus_module.groups = lambda: [('loot death place', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
