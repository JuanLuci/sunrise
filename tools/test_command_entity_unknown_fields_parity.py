#!/usr/bin/env python3
"""The fields of an entity's data that its type does not read, in vanilla and in Sunrise.

Each type is summoned with fields no entity has, a mod's and one of another type, beside the common ones; then the same
are merged into it. The number of its fields is compared too, so one that stays under any name shows. Then the ways an
entity's data is read again: as a passenger, from a chunk that was unloaded, and from a structure block.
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
UNKNOWN = 'zz_unknown:1b,Foo:{a:1},"amod:level":3,Lifespan:100,PuffState:2'
NAMES = ['zz_unknown', 'Foo', '"amod:level"', 'Lifespan', 'PuffState']
COMMON = 'data:{k:1},Silent:1b,Glowing:1b,TicksFrozen:9,Air:77s,CustomName:"n",HasVisualFire:1b,PortalCooldown:44,fall_distance:2.5d'
KEPT = ['data', 'Silent', 'Glowing', 'TicksFrozen', 'Air', 'CustomName', 'HasVisualFire', 'PortalCooldown', 'fall_distance', 'Fire',
        'OnGround', 'Invulnerable', 'Tags']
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
        # What the fields hold is partly random; how many there are is not.
        cmd(f'execute store result score n fields run data get entity {e}', f'{label}: all', record=False, trace=True)
        cmd('scoreboard players get n fields', f'{label}: how many')

    cmd('gamerule spawn_mobs false', 'setup')
    cmd('gamerule mob_drops false', 'setup')
    cmd('gamerule entity_drops false', 'setup')
    cmd('scoreboard objectives add fields dummy', 'setup')
    cmd('forceload add 0 0', 'setup')
    ops.append({'op': 'settle', 'required_chunks': [[0, 0]]})
    cmd('fill 0 199 0 15 199 15 stone', 'setup')

    def own(kind):
        still = 'NoGravity:1b' if kind in KINDS[:len(OWN) + len(OTHERS)] else 'NoGravity:1b,NoAI:1b,PersistenceRequired:1b'
        return ','.join(p for p in (OWN.get(kind, ''), still) if p)

    for i, kind in enumerate(kinds):
        for step, given in (('plain', ''), ('common', COMMON), ('unknown', UNKNOWN)):
            e = f'@e[tag={step}{i},limit=1]'
            tagged = f'Tags:["{step}{i}"]'
            cmd(f'summon {kind} 4.5 200 4.5 {{{",".join(p for p in (own(kind), tagged, given) if p)}}}', f'{kind}: summon {step}')
            look(e, f'{kind}, {step}', {'plain': (), 'common': KEPT, 'unknown': NAMES}[step])
            if step == 'plain':
                cmd(f'data merge entity {e} {{{UNKNOWN}}}', f'{kind}: merge')
                look(e, f'{kind}, merged', NAMES)
                cmd(f'data modify entity {e} zz_unknown set value 5', f'{kind}: modify')
                look(e, f'{kind}, modified', NAMES[:1])
            cmd(f'kill {e}', f'{kind}: kill')
        cmd(f'summon pig 4.5 200 4.5 {{NoAI:1b,NoGravity:1b,Tags:["v{i}"],Passengers:[{{id:"{kind}",{own(kind)},Tags:["r{i}"],{UNKNOWN}}}]}}',
            f'{kind}: summon a rider')
        for name in NAMES:
            cmd(f'data get entity @e[tag=v{i},limit=1] Passengers[0].{name}', f'{kind}, in its vehicle: {name}')
        look(f'@e[tag=r{i},limit=1]', f'{kind}, riding', NAMES[:3])
        cmd(f'kill @e[tag=v{i}]', f'{kind}: kill')
        cmd(f'kill @e[tag=r{i}]', f'{kind}: kill', record=False, trace=True)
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
        cmd(f'summon {kind} {at} {{{",".join(p for p in (OWN.get(kind, ""), still) if p)},Tags:["far{i}"],{UNKNOWN},{COMMON}}}',
            f'{kind}: summon far off')
    cmd(f'forceload remove {far} 0', 'unloaded chunk')
    ops.append({'op': 'tick', 'n': 100})
    cmd(f'execute if loaded {far} 200 0', 'unloaded chunk: gone')
    cmd('execute if entity @e[tag=far6]', 'unloaded chunk: gone')
    cmd(f'forceload add {far} 0', 'unloaded chunk')
    ops.append({'op': 'settle', 'required_chunks': [chunk]})
    ops.append({'op': 'tick', 'n': 2})
    for i, kind in enumerate(STAY):
        for name in (*NAMES, 'data', 'Tags'):
            cmd(f'data get entity @e[tag=far{i},limit=1] {name}', f'{kind}, loaded again: {name}')
        cmd(f'data get entity @e[tag=far{i},limit=1]', f'{kind}, loaded again: all', record=False, trace=True)
    cmd(f'forceload remove {far} 0', 'unloaded chunk')

    size = 'name:"t:unknown",posX:1,posY:0,posZ:0,sizeX:3,sizeY:3,sizeZ:3,ignoreEntities:0b,strict:0b'
    for i, kind in enumerate(STAY):
        cmd('fill 0 200 8 4 203 12 air', 'structure', record=False)
        still = 'NoGravity:1b' if kind not in MOBS else 'NoGravity:1b,NoAI:1b,PersistenceRequired:1b'
        cmd(f'summon {kind} 2.5 201 9.5 {{{",".join(p for p in (OWN.get(kind, ""), still) if p)},Tags:["s{i}"],{UNKNOWN},data:{{k:1}}}}',
            f'{kind}: summon to save')
        cmd(f'setblock 0 200 8 structure_block[mode=save]{{mode:"SAVE",{size}}}', f'{kind}: save')
        cmd('setblock 0 201 8 redstone_block', f'{kind}: save')
        cmd(f'kill @e[tag=s{i}]', f'{kind}: kill')
        ops.append({'op': 'tick', 'n': 25 if kind in MOBS else 2})
        cmd('setblock 0 201 8 air', f'{kind}: load')
        cmd(f'setblock 0 200 8 structure_block[mode=load]{{mode:"LOAD",{size}}}', f'{kind}: load')
        cmd('setblock 0 201 8 redstone_block', f'{kind}: load')
        for name in (*NAMES, 'data', 'Tags'):
            cmd(f'data get entity @e[tag=s{i},limit=1] {name}', f'{kind}, placed: {name}')
        cmd(f'data get entity @e[tag=s{i},limit=1]', f'{kind}, placed: all', record=False, trace=True)
        cmd(f'kill @e[tag=s{i}]', f'{kind}: kill', record=False, trace=True)
        ops.append({'op': 'tick', 'n': 1})
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'entity-unknown-fields')]
    driver.corpus_module.groups = lambda: [('unknown fields', program(KINDS)), ('unknown fields read again', again())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
