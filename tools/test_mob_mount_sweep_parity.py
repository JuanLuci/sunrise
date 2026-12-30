#!/usr/bin/env python3
"""Mounts and leads through the player's packets: get on, open the mount's menu, get off among blocks, and pull, tie, cut and break leads."""
import random
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

STILL = 'attributes:[{id:"minecraft:movement_speed",base:0d}],PersistenceRequired:1b'
TAME = 'Tame:1b,Owner:' + sweep.ints(sweep.PLAYER)
SADDLE = 'equipment:{saddle:{id:"minecraft:saddle",count:1}}'
MOUNTS = {
    'horse': f'horse {{{TAME},{SADDLE}', 'bare horse': f'horse {{{TAME}', 'wild horse': 'horse {Temper:0', 'baby horse': f'horse {{{TAME},Age:-24000',
    'donkey': f'donkey {{{TAME},{SADDLE},ChestedHorse:1b', 'mule': f'mule {{{TAME},{SADDLE}', 'skeleton horse': f'skeleton_horse {{{TAME},{SADDLE}',
    'zombie horse': f'zombie_horse {{{TAME},{SADDLE}', 'camel': f'camel {{{TAME},{SADDLE}', 'camel husk': f'camel_husk {{{TAME},{SADDLE}',
    'llama': f'llama {{{TAME},Strength:3', 'trader llama': f'trader_llama {{{TAME}', 'pig': 'pig {' + SADDLE, 'bare pig': 'pig {Age:0', 'strider': 'strider {' + SADDLE,
    'nautilus': f'nautilus {{{TAME},{SADDLE}', 'zombie nautilus': f'zombie_nautilus {{{TAME},{SADDLE}',
    'happy ghast': 'happy_ghast {equipment:{body:{id:"minecraft:white_harness",count:1}}', 'baby happy ghast': 'happy_ghast {Age:-24000',
    'minecart': 'minecart {Invulnerable:0b', 'chest minecart': 'chest_minecart {Invulnerable:0b',
}
AROUND = {
    'open': [], 'walls': ['/fill 5 200 5 9 202 9 stone outline'], 'pit': ['/fill 4 198 4 10 199 10 air', '/fill 4 197 4 10 197 10 stone'],
    'low roof': ['/fill 3 202 3 11 202 11 stone'], 'slabs': ['/fill 4 200 4 10 200 10 stone_slab keep'], 'snow': ['/fill 4 200 4 10 200 10 snow[layers=6] keep'],
    'water': ['/fill 4 200 4 10 201 10 water'], 'lava floor': ['/fill 4 199 4 10 199 10 lava'], 'fire': ['/fill 4 200 4 10 200 10 fire keep'],
    'cactus': ['/fill 4 199 4 10 199 10 sand', '/fill 4 200 4 10 200 10 cactus outline'], 'fences': ['/fill 5 200 5 9 200 9 oak_fence outline'],
    'trapdoors': ['/fill 5 200 5 9 201 9 oak_trapdoor[half=top] outline'], 'powder snow': ['/fill 4 200 4 10 200 10 powder_snow outline'],
}
LEASHED = ['cow', 'wolf', 'cat', 'horse', 'llama', 'iron_golem', 'bee', 'squid', 'hoglin', 'zoglin', 'frog', 'fox', 'strider', 'camel', 'allay', 'goat', 'parrot', 'sniffer',
           'happy_ghast', 'copper_golem', 'dolphin', 'snow_golem', 'axolotl', 'turtle', 'villager', 'zombie', 'nautilus', 'sulfur_cube', 'skeleton_horse', 'panda', 'pufferfish']


def name(n):
    return uuid.UUID(int=(7 << 96) + n)


def summon(n, text, at='7.5 200 7.5', more=''):
    kind, _, data = text.partition(' ')
    data = data or '{'
    return sweep.quiet(f'/summon {kind} {at} {data}{"," if len(data) > 1 else ""}{more}UUID:{sweep.ints(name(n))}}}')


def me(label):
    return sweep.shown(label, '/data get entity @s Pos', '/data get entity @s Rotation', '/data get entity @s RootVehicle.Entity.id', '/data get entity @s Inventory',
                       '/data get entity @s Health', '/data get entity @s fall_distance', '/scoreboard players list @s')


def look(label):
    return me(label) + sweep.entities(label) + sweep.sent(label) + sweep.window(label)


def begin(n, floor='stone'):
    return sweep.quiet('/ride @s dismount', '/gamemode survival', '/effect give @s instant_health 1 10 true') + sweep.clear(floor, 197) + sweep.stand(3.5, 200, 3.5) + sweep.sync(800_000 + n)


def rides():
    n = 0
    for mount, text in MOUNTS.items():
        still = '' if 'minecart' in mount else STILL + ','
        for around, blocks in AROUND.items():
            for yaw in ((0, 135) if around in ('open', 'walls', 'pit') else (90,)):
                n += 1
                label = f'{mount} in {around} yaw {yaw}'
                ops = begin(n) + summon(n, text, more=still) + sweep.tick(2) + sweep.sent('', False)
                ops += sweep.on(name(n)) + sweep.tick(2) + look(label + ' (on)') + sweep.quiet(*blocks) + sweep.turn(yaw, 0) + sweep.tick(3) + sweep.sent('', False)
                ops += sweep.keys(sneak=True) + sweep.tick(1) + me(label + ' (off)') + sweep.keys() + sweep.tick(2) + look(label + ' (later)')
                yield ops
        for what in ('killed', 'player killed', 'teleported', 'spectator', 'menu', 'damage', 'fall', 'second click', 'jump', 'shears', 'bed'):
            n += 1
            label = f'{mount}: {what}'
            ops = begin(n) + summon(n, text, more=still) + sweep.quiet('/setblock 9 200 7 red_bed[facing=south,part=foot]', '/setblock 9 200 8 red_bed[facing=south,part=head]')
            ops += sweep.tick(2) + sweep.on(name(n)) + sweep.tick(2) + sweep.sent('', False)
            it = f'/execute as {name(n)} at @s run '
            if what == 'killed':
                ops += sweep.quiet(f'/damage {name(n)} 1000')
            elif what == 'player killed':
                ops += sweep.quiet('/effect clear @s') + sweep.quiet('/damage @s 1000 fall') + sweep.tick(2) + look(label + ' (dead)') + sweep.respawn() + sweep.packet_op(bytes([44]), queued=True)
            elif what == 'teleported':
                ops += sweep.quiet('/tp @s 12.5 200 12.5') + sweep.accept_teleport()
            elif what == 'spectator':
                ops += sweep.quiet('/gamemode spectator')
            elif what == 'menu':
                ops += sweep.quiet('/item replace entity @s hotbar.0 with saddle', '/item replace entity @s hotbar.1 with iron_horse_armor', '/item replace entity @s hotbar.2 with red_carpet',
                                   '/item replace entity @s hotbar.3 with dirt 64') + sweep.command(5) + sweep.tick(1) + look(label + ' (open)')
                for slot in (0, 1, 2, 3, 0):
                    ops += sweep.packet_op(bytes([18, 0, 0]) + bytes([0, slot, 0, 1, 0, 0]), 1) + sweep.tick(1) + sweep.shown(label + f' (slot {slot})', '/data get entity @s Inventory')
                for hot in range(4):
                    ops += [{'op': 'menu_state', 'label': label}]
                ops += sweep.quiet(f'/damage {name(n)} 1000')
            elif what == 'damage':
                ops += sweep.quiet(f'/damage {name(n)} 2 player_attack by @s', '/damage @s 2 mob_attack')
            elif what == 'fall':
                ops += sweep.quiet(f'/tp {name(n)} 7.5 208 7.5') + sweep.tick(20)
            elif what == 'second click':
                ops += sweep.on(name(n))
            elif what == 'jump':
                ops += sweep.command(3, 100) + sweep.tick(2) + look(label + ' (up)') + sweep.command(4) + sweep.tick(10)
            elif what == 'shears':
                ops += sweep.quiet('/item replace entity @s weapon.mainhand with shears') + sweep.on(name(n)) + sweep.tick(1) + look(label + ' (on it)') + sweep.keys(sneak=True) + sweep.tick(1) + sweep.on(name(n)) + sweep.keys()
            elif what == 'bed':
                ops += sweep.quiet('/time set 14000') + sweep.use_on(9, 200, 7) + sweep.tick(5)
            ops += sweep.tick(2) + look(label + ' (after)') + sweep.tick(25) + look(label + ' (end)')
            ops += sweep.command(0) + sweep.packet_op(bytes([19, 0]), 1) + sweep.quiet('/time set 6000')
            if what == 'player killed':
                ops += sweep.quiet('/effect give @s resistance infinite 4 true', '/effect give @s saturation infinite 4 true',
                                   '/attribute @s minecraft:block_interaction_range base set 60', '/attribute @s minecraft:entity_interaction_range base set 60') + sweep.tick(65)
            yield ops


def leads():
    n = 5000
    lead = '/item replace entity @s weapon.mainhand with lead 5'
    for mob in LEASHED:
        for what in ('two clicks', 'fence', 'fence broken', 'knot clicked', 'knot sheared', 'mob sheared', 'far', 'pulled', 'dies', 'holder dies', 'holder away', 'to a mob', 'mob to fence sneaking',
                     'fence without', 'knot punched', 'spectator', 'two on one fence', 'mounted', 'dispenser', 'creative cut'):
            n += 2
            a, b = name(n), name(n + 1)
            label = f'{mob}: {what}'
            extra = (TAME + ',') if mob in ('horse', 'llama', 'camel', 'skeleton_horse', 'nautilus') else ('Owner:' + sweep.ints(sweep.PLAYER) + ',') if mob in ('wolf', 'cat', 'parrot') else ''
            ops = begin(n) + summon(n, mob, more=STILL + ',' + extra) + sweep.quiet('/setblock 10 200 7 oak_fence', lead) + sweep.tick(2) + sweep.sent('', False)
            ops += sweep.on(a) + sweep.tick(1) + look(label + ' (led)')
            fence = sweep.use_on(10, 200, 7)
            if what == 'two clicks':
                ops += sweep.on(a)
            elif what in ('fence', 'fence broken', 'knot clicked', 'knot sheared', 'mob sheared', 'knot punched', 'creative cut'):
                ops += fence + sweep.tick(2) + look(label + ' (tied)')
                knot = '@e[type=leash_knot,limit=1]'
                if what == 'fence broken':
                    ops += [{'op': 'break', 'pos': [10, 200, 7]}] + sweep.tick(100)
                elif what == 'knot clicked':
                    ops += fence
                elif what == 'knot sheared':
                    ops += sweep.quiet('/item replace entity @s weapon.mainhand with shears') + fence
                elif what == 'mob sheared':
                    ops += sweep.quiet('/item replace entity @s weapon.mainhand with shears') + sweep.on(a)
                elif what == 'creative cut':
                    ops += sweep.quiet('/gamemode creative') + sweep.on(a)
                elif what == 'knot punched':
                    ops += sweep.quiet(f'/damage {knot} 1 player_attack by @s')
            elif what == 'far':
                ops += sweep.quiet(f'/tp {a} 7.5 200 21.5')
            elif what == 'pulled':
                ops += sweep.quiet('/fill 0 197 0 15 199 30 stone') + sweep.quiet(f'/tp {a} 3.5 200 12.5')
                for t in range(6):
                    ops += sweep.tick(2) + sweep.entities(label + f' ({2 * t + 2})')
            elif what == 'dies':
                ops += sweep.quiet(f'/damage {a} 10000')
            elif what == 'holder dies':
                ops += sweep.quiet('/damage @s 10000 out_of_world') + sweep.tick(2) + look(label + ' (dead)') + sweep.respawn() + sweep.packet_op(bytes([44]), queued=True)
            elif what == 'holder away':
                ops += sweep.quiet('/tp @s 3.5 230 3.5') + sweep.accept_teleport()
            elif what == 'spectator':
                ops += sweep.quiet('/gamemode spectator')
            elif what == 'to a mob':
                ops += summon(n + 1, 'cow', '5.5 200 9.5', STILL + ',') + sweep.tick(1) + sweep.keys(sneak=True) + sweep.tick(1) + sweep.on(b) + sweep.keys()
            elif what == 'mob to fence sneaking':
                ops += sweep.keys(sneak=True) + sweep.tick(1) + fence + sweep.keys()
            elif what == 'fence without':
                ops += sweep.on(a) + sweep.tick(1) + fence
            elif what == 'two on one fence':
                ops += summon(n + 1, 'cow', '5.5 200 9.5', STILL + ',') + sweep.tick(1) + sweep.on(b) + fence + sweep.tick(2) + look(label + ' (both)') + fence + sweep.tick(1) + look(label + ' (back)') + fence
            elif what == 'mounted':
                ops += sweep.quiet('/summon minecart 8.5 200 9.5 {Tags:["cart"]}', f'/ride {a} mount @e[tag=cart,limit=1]')
            elif what == 'dispenser':
                ops += sweep.on(a) + sweep.quiet('/setblock 7 200 9 dispenser[facing=north]{Items:[{Slot:0b,id:"minecraft:shears",count:1}]}', f'/tp {a} 7.5 200 8.3') + sweep.on(a) + sweep.quiet('/setblock 7 201 9 redstone_block') + sweep.tick(6)
            ops += sweep.tick(2) + look(label + ' (after)') + sweep.tick(20) + look(label + ' (end)')
            if what == 'holder dies':
                ops += sweep.quiet('/effect give @s resistance infinite 4 true', '/effect give @s saturation infinite 4 true',
                                   '/attribute @s minecraft:block_interaction_range base set 60', '/attribute @s minecraft:entity_interaction_range base set 60') + sweep.tick(65)
            yield ops + sweep.quiet('/clear @s')


def groups():
    ops = sweep.setup() + sweep.accept_teleport() + sweep.tick(1) + sweep.quiet('/setworldspawn 3 200 3', '/gamerule respawn_radius 0', '/fill 0 197 16 15 199 31 stone')
    for n, stat in enumerate(['jump', 'horse_one_cm', 'pig_one_cm', 'strider_one_cm', 'fall_one_cm', 'sneak_time', 'deaths', 'damage_taken', 'sleep_in_bed', 'talked_to_villager']):
        ops += sweep.quiet(f'/scoreboard objectives add s{n} minecraft.custom:minecraft.{stat}')
    for n, item in enumerate(['lead', 'shears', 'saddle']):
        ops += sweep.quiet(f'/scoreboard objectives add u{n} minecraft.used:minecraft.{item}')
    yield ops
    yield from rides()
    yield from leads()


if __name__ == '__main__':
    sweep.run('mob_mount_sweep', groups())
