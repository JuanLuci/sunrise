#!/usr/bin/env python3
"""The fields every entity has, in vanilla and in Sunrise.

Each type is summoned without them and with them, and what it then has is read. Some are read again from a chunk that was
unloaded and from a structure block. Then the forms that `data` and `TicksFrozen` can be given in, and which of the
entities that keep little of what they are loaded with still have both after some ticks.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

WOODS = ['acacia', 'birch', 'cherry', 'dark_oak', 'jungle', 'mangrove', 'oak', 'pale_oak', 'poplar', 'spruce']
# A type and what it needs to be there, or to stay what it is.
OWN = {
    'item': 'Item:{id:"minecraft:stone",count:1},PickupDelay:32767s', 'experience_orb': 'Value:3s',
    'falling_block': 'BlockState:{Name:"minecraft:sand"},Time:1', 'item_frame': 'Facing:1b,Fixed:1b,Invulnerable:1b',
    'glow_item_frame': 'Facing:1b,Fixed:1b,Invulnerable:1b', 'painting': 'facing:2b,variant:"minecraft:kebab"',
    'firework_rocket': 'LifeTime:9999', 'area_effect_cloud': 'Duration:9999,Radius:1f',
    'ominous_item_spawner': 'spawn_item_after_ticks:500L,item:{id:"minecraft:stone",count:1}', 'tnt': 'fuse:9999s',
    'arrow': 'item:{id:"minecraft:arrow",count:1}', 'spectral_arrow': 'item:{id:"minecraft:spectral_arrow",count:1}',
    'trident': 'item:{id:"minecraft:trident",count:1}', 'item_display': 'item:{id:"minecraft:stone",count:1}',
    'block_display': 'block_state:{Name:"minecraft:stone"}', 'text_display': 'text:"a"',
    'eye_of_ender': 'Item:{id:"minecraft:ender_eye",count:1}', 'evoker_fangs': 'Warmup:9999',
    'snowball': 'Item:{id:"minecraft:snowball",count:1}', 'egg': 'Item:{id:"minecraft:egg",count:1}',
    'ender_pearl': 'Item:{id:"minecraft:ender_pearl",count:1}', 'cushion': 'color:"red"',
    'experience_bottle': 'Item:{id:"minecraft:experience_bottle",count:1}',
    'splash_potion': 'Item:{id:"minecraft:splash_potion",count:1}',
    'lingering_potion': 'Item:{id:"minecraft:lingering_potion",count:1}',
    'fireball': 'Item:{id:"minecraft:fire_charge",count:1}', 'small_fireball': 'Item:{id:"minecraft:fire_charge",count:1}',
}
OTHERS = [
    'breeze_wind_charge', 'dragon_fireball', 'end_crystal', 'interaction', 'leash_knot', 'lightning_bolt', 'llama_spit',
    'marker', 'shulker_bullet', 'wind_charge', 'wither_skull', 'minecart', 'chest_minecart', 'command_block_minecart',
    'furnace_minecart', 'hopper_minecart', 'spawner_minecart', 'tnt_minecart',
    *(f'{wood}_{kind}' for wood in WOODS for kind in ('boat', 'chest_boat')), 'bamboo_raft', 'bamboo_chest_raft',
]
MOBS = [
    'allay', 'armadillo', 'armor_stand', 'axolotl', 'bat', 'bee', 'blaze', 'bogged', 'breeze', 'camel', 'camel_husk', 'cat',
    'cave_spider', 'chicken', 'cod', 'copper_golem', 'cow', 'creaking', 'creeper', 'dolphin', 'donkey', 'drowned',
    'elder_guardian', 'ender_dragon', 'enderman', 'endermite', 'evoker', 'fox', 'frog', 'ghast', 'giant', 'glow_squid', 'goat',
    'guardian', 'happy_ghast', 'hoglin', 'horse', 'husk', 'illusioner', 'iron_golem', 'llama', 'magma_cube', 'mannequin',
    'mooshroom', 'mule', 'nautilus', 'ocelot', 'panda', 'parched', 'parrot', 'phantom', 'pig', 'piglin', 'piglin_brute',
    'pillager', 'polar_bear', 'pufferfish', 'rabbit', 'ravager', 'salmon', 'sheep', 'shulker', 'silverfish', 'skeleton',
    'skeleton_horse', 'slime', 'sniffer', 'snow_golem', 'spider', 'squid', 'stray', 'strider', 'sulfur_cube', 'tadpole',
    'trader_llama', 'tropical_fish', 'turtle', 'vex', 'villager', 'vindicator', 'wandering_trader', 'warden', 'witch', 'wither',
    'wither_skeleton', 'wolf', 'zoglin', 'zombie', 'zombie_horse', 'zombie_nautilus', 'zombie_villager', 'zombified_piglin',
]
KINDS = [*OWN, *OTHERS, *MOBS]
COMMON = 'data:{k:1},OnGround:1b,Invulnerable:1b,Silent:1b,Glowing:1b,TicksFrozen:9,Air:77s,CustomName:"n",HasVisualFire:1b,PortalCooldown:44,fall_distance:2.5d'
KEPT = ['data', 'Silent', 'Glowing', 'TicksFrozen', 'Air', 'CustomName', 'HasVisualFire', 'PortalCooldown', 'fall_distance', 'Fire',
        'OnGround', 'Invulnerable', 'Tags']
# Those that no tick changes.
KEPT_STILL = ['data', 'Silent', 'Glowing', 'CustomName', 'HasVisualFire', 'Invulnerable', 'Tags']
STAY = ['item', 'painting', 'item_frame', 'area_effect_cloud', 'ominous_item_spawner', 'item_display', 'interaction', 'marker',
        'end_crystal', 'evoker_fangs', 'cushion', 'minecart', 'chest_minecart', 'oak_boat', 'oak_chest_boat', 'armor_stand', 'cow',
        'zombie', 'villager', 'ender_dragon', 'mannequin', 'arrow', 'trident', 'fireball', 'snowball', 'tnt', 'falling_block',
        'firework_rocket', 'shulker_bullet', 'eye_of_ender', 'experience_orb']


def program(kinds):
    ops = []

    def cmd(text, label, **more):
        ops.append({'op': 'cmd', 'cmd': '/' + text, 'label': label, **more})

    def look(e, label, names):
        for name in names:
            cmd(f'data get entity {e} {name}', f'{label}: {name}')

    cmd('gamerule spawn_mobs false', 'setup')
    cmd('gamerule mob_drops false', 'setup')
    cmd('gamerule entity_drops false', 'setup')
    cmd('forceload add 0 0', 'setup')
    ops.append({'op': 'settle', 'required_chunks': [[0, 0]]})
    cmd('fill 0 199 0 15 199 15 stone', 'setup')

    def own(kind):
        still = 'NoGravity:1b' if kind in KINDS[:len(OWN) + len(OTHERS)] else 'NoGravity:1b,NoAI:1b,PersistenceRequired:1b'
        return ','.join(p for p in (OWN.get(kind, ''), still) if p)

    for i, kind in enumerate(kinds):
        for step, given in (('plain', ''), ('common', COMMON), ('empty', 'data:{},TicksFrozen:0,Tags:[]')):
            e = f'@e[tag={step}{i},limit=1]' if step != 'empty' else f'@e[type={kind},x=4.5,y=200,z=4.5,distance=..1,limit=1]'
            tagged = f'Tags:["{step}{i}"]' if step != 'empty' else ''
            cmd(f'summon {kind} 4.5 200 4.5 {{{",".join(p for p in (own(kind), tagged, given) if p)}}}', f'{kind}: summon {step}')
            look(e, f'{kind}, {step}', KEPT)
            cmd(f'kill {e}', f'{kind}: kill')
        ops.append({'op': 'tick', 'n': 1})
    return ops


def again():
    ops = []

    def cmd(text, label, **more):
        ops.append({'op': 'cmd', 'cmd': '/' + text, 'label': label, **more})

    far = 3200
    chunk = [far >> 4, 0]
    cmd(f'forceload add {far} 0', 'unloaded chunk')
    ops.append({'op': 'settle', 'required_chunks': [chunk]})
    for i, kind in enumerate(STAY):
        at = f'{far + 1 + 2 * (i % 7)}.5 {200 + 6 * (i // 7)} 7.5'
        still = 'NoGravity:1b' if kind not in MOBS else 'NoGravity:1b,NoAI:1b,PersistenceRequired:1b'
        cmd(f'summon {kind} {at} {{{",".join(p for p in (OWN.get(kind, ""), still) if p)},Tags:["far{i}"],{COMMON}}}',
            f'{kind}: summon far off')
    cmd(f'forceload remove {far} 0', 'unloaded chunk')
    ops.append({'op': 'tick', 'n': 100})
    cmd(f'execute if loaded {far} 200 0', 'unloaded chunk: gone')
    cmd('execute if entity @e[tag=far6]', 'unloaded chunk: gone')
    cmd(f'forceload add {far} 0', 'unloaded chunk')
    ops.append({'op': 'settle', 'required_chunks': [chunk]})
    ops.append({'op': 'tick', 'n': 2})
    for i, kind in enumerate(STAY):
        for name in KEPT_STILL:
            cmd(f'data get entity @e[tag=far{i},limit=1] {name}', f'{kind}, loaded again: {name}')
        cmd(f'data get entity @e[tag=far{i},limit=1]', f'{kind}, loaded again: all', record=False, trace=True)
    cmd(f'forceload remove {far} 0', 'unloaded chunk')

    size = 'name:"t:common",posX:1,posY:0,posZ:0,sizeX:3,sizeY:3,sizeZ:3,ignoreEntities:0b,strict:0b'
    for i, kind in enumerate(STAY):
        cmd('fill 0 200 8 4 203 12 air', 'structure', record=False)
        still = 'NoGravity:1b' if kind not in MOBS else 'NoGravity:1b,NoAI:1b,PersistenceRequired:1b'
        cmd(f'summon {kind} 2.5 201 9.5 {{{",".join(p for p in (OWN.get(kind, ""), still) if p)},Tags:["s{i}"],{COMMON}}}',
            f'{kind}: summon to save')
        cmd(f'setblock 0 200 8 structure_block[mode=save]{{mode:"SAVE",{size}}}', f'{kind}: save')
        cmd('setblock 0 201 8 redstone_block', f'{kind}: save')
        cmd(f'kill @e[tag=s{i}]', f'{kind}: kill')
        ops.append({'op': 'tick', 'n': 25 if kind in MOBS else 2})
        cmd('setblock 0 201 8 air', f'{kind}: load')
        cmd(f'setblock 0 200 8 structure_block[mode=load]{{mode:"LOAD",{size}}}', f'{kind}: load')
        cmd('setblock 0 201 8 redstone_block', f'{kind}: load')
        for name in KEPT_STILL:
            cmd(f'data get entity @e[tag=s{i},limit=1] {name}', f'{kind}, placed: {name}')
        cmd(f'data get entity @e[tag=s{i},limit=1]', f'{kind}, placed: all', record=False, trace=True)
        cmd(f'kill @e[tag=s{i}]', f'{kind}: kill', record=False, trace=True)
        ops.append({'op': 'tick', 'n': 1})
    return ops


LITTLE = ['fireball', 'small_fireball', 'dragon_fireball', 'wither_skull', 'wind_charge', 'breeze_wind_charge', 'snowball',
          'egg', 'ender_pearl', 'experience_bottle', 'splash_potion', 'lingering_potion', 'arrow', 'spectral_arrow', 'trident',
          'llama_spit', 'shulker_bullet', 'experience_orb', 'eye_of_ender', 'item', 'firework_rocket', 'marker', 'minecart']
FORMS = ['TicksFrozen:9b', 'TicksFrozen:9.7f', 'TicksFrozen:4294967305L', 'TicksFrozen:"9"', 'TicksFrozen:-3', 'data:5',
         'data:[1]', 'data:"{k:1}"', 'data:"{k:1} x"', 'data:"x"', 'data:"{}"', 'data:{}']


def data_and_frost():
    ops = []

    def cmd(text, label, **more):
        ops.append({'op': 'cmd', 'cmd': '/' + text, 'label': label, **more})

    cmd('kill @e[type=!player]', 'setup', record=False)
    cmd('fill 0 199 0 15 199 15 stone', 'setup', record=False)
    cmd('fill 0 200 0 15 215 15 air', 'setup', record=False)
    ops.append({'op': 'tick', 'n': 2})
    for fire, name in (('', 'later'), ('Fire:60s,', 'on fire, later')):
        for i, kind in enumerate(LITTLE):
            e = f'@e[tag=late{i},limit=1]'
            own = OWN[kind] + ',' if kind in OWN else ''
            cmd(f'summon {kind} {1 + 2 * (i % 7)}.5 {202 + 3 * (i // 7)} 8.5 {{{own}{fire}NoGravity:1b,Tags:["late{i}"],data:{{k:1}},'
                'TicksFrozen:9}', f'{kind}, {name}: summon')
            for field in ('TicksFrozen', 'data'):
                cmd(f'data get entity {e} {field}', f'{kind}, {name}: {field} at once')
        ops.append({'op': 'tick', 'n': 2})
        for i, kind in enumerate(LITTLE):
            for field in ('TicksFrozen', 'data'):
                cmd(f'data get entity @e[tag=late{i},limit=1] {field}', f'{kind}, {name}: {field} after 2 ticks')
        for i in range(len(LITTLE)):
            cmd(f'kill @e[tag=late{i}]', 'cleanup', record=False)
        ops.append({'op': 'tick', 'n': 2})
    for kind in ('snowball', 'arrow', 'marker', 'item_display', 'lightning_bolt', 'eye_of_ender', 'armor_stand', 'cow'):
        own = OWN[kind] + ',' if kind in OWN else ''
        for form in FORMS:
            for way in ('summon', 'merge'):
                e = '@e[tag=form,limit=1]'
                given = f',{form}' if way == 'summon' else ''
                cmd(f'summon {kind} 4.5 206 4.5 {{{own}NoGravity:1b,Tags:["form"]{given}}}', f'{kind}, {form}: summon')
                if way == 'merge':
                    cmd(f'data merge entity {e} {{{form}}}', f'{kind}, {form}: merge')
                cmd(f'data get entity {e} {form.split(":")[0]}', f'{kind}, {form}: {way}, read')
                cmd(f'kill {e}', f'{kind}, {form}: kill', record=False)
        ops.append({'op': 'tick', 'n': 25 if kind == 'cow' else 2})
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'entity-common-fields')]
    driver.corpus_module.groups = lambda: [
        ('common fields', program(KINDS)), ('common fields read again', again()), ('data and frost', data_and_frost())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
