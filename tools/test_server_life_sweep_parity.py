#!/usr/bin/env python3
"""A survival player's life: hunger and healing, falls, blocks that hurt, every way to die and what is left, experience, beds and coming back."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep

FALL_ON = ['stone', 'hay_block', 'slime_block', 'honey_block', 'red_bed[part=foot]', 'water', 'powder_snow', 'farmland', 'sweet_berry_bush[age=3]', 'cobweb', 'ladder', 'pointed_dripstone', 'turtle_egg',
           'big_dripleaf', 'snow[layers=5]', 'soul_sand', 'mud', 'white_carpet', 'cactus', 'scaffolding', 'vine', 'lava', 'dirt_path', 'shelf_mushroom_block', 'sulfur_spike', 'azalea', 'campfire',
           'suspicious_sand', 'bubble_column', 'resin_block', 'oak_fence', 'copper_bulb', 'kelp_plant', 'light', 'red_cushion']
STAND_IN = ['fire', 'soul_fire', 'lava', 'water', 'powder_snow', 'cactus', 'sweet_berry_bush[age=2]', 'sweet_berry_bush[age=0]', 'wither_rose', 'campfire', 'soul_campfire', 'magma_block', 'sand', 'glass', 'cobweb',
            'bubble_column', 'nether_portal', 'potent_sulfur', 'sulfur_spike', 'lava_cauldron[]', 'water_cauldron[level=3]', 'powder_snow_cauldron[level=3]', 'honey_block', 'stonecutter', 'eyeblossom', 'poisonous']
ATTRIBUTES = ('/attribute @s minecraft:block_interaction_range base set 60', '/attribute @s minecraft:entity_interaction_range base set 60')


def me(label, more=()):
    return sweep.shown(label, *[f'/data get entity @s {key}' for key in ('Health', 'foodLevel', 'foodSaturationLevel', 'foodExhaustionLevel', 'foodTickTimer', 'Air', 'Fire', 'TicksFrozen', 'XpLevel', 'XpP',
                                                                          'XpTotal', 'Score', 'Pos', 'DeathTime', 'HurtTime', 'SleepTimer', *more)])


def more(label):
    return (sweep.shown(label, '/data get entity @s Inventory', '/data get entity @s equipment', '/data get entity @s respawn', '/data get entity @s LastDeathLocation', '/data get entity @s active_effects',
                        '/data get entity @s sleeping_pos', '/scoreboard players list @s', '/time query day')
            + sweep.entities(label) + sweep.sent(label) + sweep.dump(label, 206) + sweep.window(label))


def begin(n, floor='stone'):
    return (sweep.quiet('/gamemode survival', '/gamerule keep_inventory false', '/gamerule natural_health_regeneration true', '/difficulty normal', '/time set 6000', '/clear @s', '/effect clear @s')
            + sweep.clear(floor, 197) + sweep.quiet('/effect give @s instant_health 1 10 true', '/effect give @s saturation 1 20 true', '/xp set @s 0 levels', '/xp set @s 0 points')
            + sweep.stand(7.5, 200, 7.5) + sweep.quiet('/effect clear @s') + sweep.sync(700_000 + n) + sweep.sent('', False))


def again():
    return sweep.respawn() + sweep.tick(2) + sweep.accept_teleport() + sweep.packet_op(bytes([44]), queued=True) + sweep.tick(1) + sweep.quiet(*ATTRIBUTES)


def hunger():
    for n, (difficulty, amount, rule) in enumerate([(d, a, r) for d in ('peaceful', 'easy', 'normal', 'hard') for a in (40, 120, 255) for r in ('true', 'false')]):
        label = f'hunger {difficulty} {amount} regeneration {rule}'
        ops = begin(n) + sweep.quiet(f'/difficulty {difficulty}', f'/gamerule natural_health_regeneration {rule}', '/damage @s 6 generic', f'/effect give @s hunger 60 {amount} true')
        for t in range(24):
            ops += sweep.tick(20) + me(f'{label} +{20 * t + 20}')
        ops += sweep.quiet('/effect clear @s', '/item replace entity @s weapon.mainhand with bread 5') + sweep.packet_op(bytes([67, 0, 0]) + bytes(8)) + sweep.tick(40) + me(label + ' (ate)')
        yield ops + sweep.tick(100) + me(label + ' (end)') + more(label)


def moved():
    """Walk, sprint, jump and swim by packets: what they cost."""
    for n, (how, keys, command, block) in enumerate([('walk', {}, None, None), ('sprint', {'sprint': True}, 1, None), ('sneak', {'sneak': True}, None, None), ('swim', {}, None, 'water'), ('climb', {}, None, 'ladder')]):
        ops = begin(100 + n) + sweep.quiet('/effect give @s hunger 1 60 true') + sweep.tick(2)
        if block:
            ops += sweep.quiet(f'/fill 2 200 2 13 202 13 {block}')
        if command:
            ops += sweep.command(command)
        ops += sweep.keys(forward=True, **keys)
        x = 7.5
        for t in range(30):
            x += 0.2 if t < 15 else -0.2
            y = 200 + (0.42 if t % 5 == 1 else 0.75 if t % 5 == 2 else 0.3 if t % 5 == 3 else 0) * (how in ('sprint', 'walk'))
            ops += sweep.move(x, y, 7.5, y == 200) + sweep.tick(1) + (me(f'{how} {t}') if t % 3 == 0 else [])
        yield ops + more(how) + sweep.command(2) + sweep.keys()


def falls():
    n = 200
    for block in FALL_ON:
        for height, sneak in ((4, False), (12, False), (12, True), (40, False)):
            n += 1
            label = f'fall {height} on {block}{" sneaking" if sneak else ""}'
            ops = begin(n) + sweep.quiet('/effect give @s health_boost 60 20 true', '/effect give @s instant_health 1 10 true', '/item replace entity @s armor.feet with iron_boots')
            ops += sweep.quiet(f'/setblock 7 200 7 {block}') + sweep.stand(7.5, 200 + height, 7.5) + sweep.keys(sneak=sneak) + sweep.sent('', False)
            y = 200.0 + height
            top = 200 if block in ('water', 'powder_snow', 'cobweb', 'ladder', 'vine', 'lava', 'sweet_berry_bush[age=3]', 'light', 'bubble_column', 'kelp_plant') else 201
            while y > top:
                y = max(top, y - 2)
                ops += sweep.move(7.5, y, 7.5, y == top) + sweep.tick(1)
            yield ops + me(label) + sweep.tick(3) + me(label + ' +3') + more(label) + sweep.keys()


def stood():
    n = 500
    for block in STAND_IN:
        if block in ('poisonous',):
            continue
        for wear in ('', 'leather_boots', 'frost_walker', 'fire_resistance'):
            n += 1
            label = f'stand in {block} {wear}'
            under = block in ('magma_block', 'honey_block', 'stonecutter', 'campfire', 'soul_campfire', 'potent_sulfur')
            ops = begin(n) + sweep.quiet(f'/setblock 7 {199 if under else 200} 7 {block}', *([] if under else [f'/setblock 7 201 7 {block}'] if block in ('water', 'powder_snow', 'sand', 'glass', 'lava', 'bubble_column') else []))
            ops += sweep.quiet(*{'leather_boots': ['/item replace entity @s armor.feet with leather_boots'], 'frost_walker': ['/item replace entity @s armor.feet with iron_boots[enchantments={"minecraft:frost_walker":2}]'],
                                 'fire_resistance': ['/effect give @s fire_resistance 60 0 true']}.get(wear, []))
            for t in range(12):
                ops += sweep.move(7.5 + t % 2 * 0.1, 200, 7.5, True) + sweep.tick(12 if t else 1) + me(f'{label} {t}')
            ops += more(label) + sweep.quiet('/fill 7 200 7 7 201 7 air', '/setblock 7 199 7 stone')
            for t in range(4):
                ops += sweep.tick(20) + me(f'{label} out {t}')
            yield ops + more(label + ' (out)') + again()


def deaths():
    kinds = sorted(k.removeprefix('minecraft:') for k in sweep.table('damage-types.json'))
    n = 900
    for kind in kinds:
        for how in ('', ' by @e[tag=foe,limit=1]', ' at 7 200 9'):
            n += 1
            label = f'die of {kind}{how}'
            ops = begin(n) + sweep.quiet('/summon zombie 11.5 200 11.5 {NoAI:1b,Tags:["foe"],equipment:{mainhand:{id:"minecraft:iron_sword",count:1,components:{"minecraft:custom_name":"Edge"}}}}')
            ops += sweep.tick(1) + sweep.shown(label, f'/damage @s 1000 {kind}{how}') + sweep.tick(1) + me(label) + sweep.sent(label) + sweep.entities(label) + again() + sweep.sent('', False)
            yield ops
    gear = ['/item replace entity @s hotbar.0 with diamond 7', '/item replace entity @s inventory.3 with dirt 64', '/item replace entity @s armor.head with iron_helmet[enchantments={"minecraft:vanishing_curse":1}]',
            '/item replace entity @s armor.chest with iron_chestplate[enchantments={"minecraft:binding_curse":1}]', '/item replace entity @s weapon.offhand with shield']
    for what in ('plain', 'keep inventory', 'levels 1', 'levels 7', 'levels 30', 'levels 200', 'totem', 'totem void', 'totem offhand', 'cursor', 'bundle use', 'sleeping', 'on fire', 'effects', 'no messages', 'peaceful', 'no immediate', 'immediate', 'spectators drops',
                 'absorption', 'player kills self', 'in water', 'anvil open'):
        n += 1
        label = 'death: ' + what
        ops = begin(n) + sweep.quiet(*gear)
        if what.startswith('levels'):
            ops += sweep.quiet('/xp set @s ' + what.split()[1] + ' levels', '/xp set @s 3 points')
        extra = {'keep inventory': ['/gamerule keep_inventory true', '/xp set @s 9 levels'], 'totem': ['/item replace entity @s weapon.mainhand with totem_of_undying', '/effect give @s poison 60 0'], 'totem void': ['/item replace entity @s weapon.mainhand with totem_of_undying'],
                 'totem offhand': ['/item replace entity @s weapon.offhand with totem_of_undying', '/effect give @s water_breathing infinite'], 'effects': ['/effect give @s wind_charged 60', '/effect give @s oozing 60', '/effect give @s weaving 60', '/effect give @s infested 60'],
                 'no messages': ['/gamerule show_death_messages false'], 'immediate': ['/gamerule immediate_respawn true'], 'absorption': ['/effect give @s absorption 60 4'], 'in water': ['/fill 6 200 6 8 202 8 water'], 'on fire': ['/setblock 7 200 7 fire']}
        ops += sweep.quiet(*extra.get(what, [])) + sweep.tick(2) + sweep.sent('', False)
        if what == 'cursor':
            ops += sweep.packet_op(bytes([18, 0, 0, 0, 36, 0, 0, 0, 0])) + sweep.tick(1)
        if what == 'anvil open':
            ops += sweep.quiet('/setblock 9 200 7 anvil') + sweep.use_on(9, 200, 7) + sweep.click(30) + sweep.click(0) + sweep.tick(1)
        if what == 'sleeping':
            ops += sweep.quiet('/time set 14000', '/setblock 9 200 7 red_bed[facing=south,part=foot]', '/setblock 9 200 8 red_bed[facing=south,part=head]') + sweep.use_on(9, 200, 7) + sweep.tick(10)
        ops += sweep.quiet('/damage @s 1000 ' + ('out_of_world' if what == 'totem void' else 'player_attack by @s' if what == 'player kills self' else 'fall')) + sweep.tick(1) + me(label) + more(label)
        ops += sweep.tick(25) + me(label + ' +25') + more(label + ' +25') + again() + me(label + ' (back)') + more(label + ' (back)')
        yield ops + sweep.quiet('/gamerule show_death_messages true', '/gamerule immediate_respawn false', '/setblock 7 200 7 air')


def beds():
    n = 1300
    bed = ['/setblock 9 200 7 red_bed[facing=south,part=foot]', '/setblock 9 200 8 red_bed[facing=south,part=head]']
    foe = 'zombie 11.5 200 11.5 {NoAI:1b}'
    cases = {'night': [], 'day': ['/time set 6000'], 'early': ['/time set 12541'], 'just': ['/time set 12542'], 'dawn': ['/time set 23459'], 'thunder by day': ['/time set 6000', '/weather thunder'], 'rain at dusk': ['/time set 12011', '/weather rain'],
             'monster': ['/summon ' + foe], 'named monster': ['/summon zombie 11.5 200 11.5 {NoAI:1b,CustomName:"Bob"}'], 'enderman': ['/summon enderman 11.5 200 11.5 {NoAI:1b}'], 'zombified piglin': ['/summon zombified_piglin 11.5 200 11.5 {NoAI:1b}'],
             'angry piglin': ['/summon zombified_piglin 11.5 200 11.5 {NoAI:1b,anger_end_time:99999999L}'], 'creative monster': ['/gamemode creative', '/summon ' + foe], 'roof': ['/fill 8 201 6 10 201 9 stone'], 'low slab': ['/fill 8 201 6 10 201 9 stone_slab[type=top]'],
             'occupied': ['/setblock 9 200 8 red_bed[facing=south,part=head,occupied=true]', '/setblock 9 200 7 red_bed[facing=south,part=foot,occupied=true]'], 'villager in it': ['/summon villager 9.5 200.6 8.5 {NoAI:1b,sleeping_pos:[I;9,200,8]}'], 'far': ['/tp @s 3.5 200 1.5'],
             'above': ['/tp @s 9.5 204 7.5'], 'sneaking with block': ['/item replace entity @s weapon.mainhand with dirt'], 'half bed': ['/setblock 9 200 8 air strict'], 'spectator': ['/gamemode spectator'], 'riding': ['/summon minecart 7.5 200 7.5 {Tags:["m"]}', '/ride @s mount @e[tag=m,limit=1]'],
             'monster behind': ['/summon zombie 17.5 200 7.5 {NoAI:1b}'], 'rule off': ['/gamerule players_sleeping_percentage 101'], 'time stopped': ['/gamerule advance_time false']}
    for what, commands in cases.items():
        for then in ('sleep through', 'leave', 'bed broken', 'hurt', 'pushed'):
            if then != 'sleep through' and what not in ('night', 'thunder by day'):
                continue
            n += 1
            label = f'bed {what}: {then}'
            ops = begin(n) + sweep.quiet('/gamerule advance_time true', '/time set 14000', *bed, *commands) + sweep.accept_teleport() + sweep.tick(1) + sweep.sent('', False)
            ops += sweep.use_on(9, 200, 7) + sweep.tick(1) + me(label) + more(label) + sweep.tick(30) + me(label + ' +30')
            if then == 'leave':
                ops += sweep.command(0)
            elif then == 'bed broken':
                ops += sweep.quiet('/setblock 9 200 8 air')
            elif then == 'hurt':
                ops += sweep.quiet('/damage @s 1 generic')
            elif then == 'pushed':
                ops += sweep.quiet('/tp @s 5.5 200 5.5') + sweep.accept_teleport()
            ops += sweep.tick(2) + me(label + ' ' + then) + more(label + ' ' + then) + sweep.tick(90) + me(label + ' +120') + more(label + ' +120') + sweep.command(0) + sweep.tick(1)
            yield ops + sweep.quiet('/weather clear', '/gamerule players_sleeping_percentage 100', '/gamerule advance_time false', '/ride @s dismount', '/gamemode survival')
    back = {'bed': [], 'bed gone': ['/setblock 9 200 8 air', '/setblock 9 200 7 air'], 'bed walled': ['/fill 7 200 5 11 202 10 stone keep'], 'bed half walled': ['/fill 7 200 5 9 202 10 stone keep'], 'over lava': ['/fill 6 199 4 12 199 11 lava'], 'over water': ['/fill 6 199 4 12 199 11 water'],
            'in water': ['/fill 7 200 5 11 200 10 water keep'], 'in fire': ['/fill 7 200 5 11 200 10 fire keep'], 'pit': ['/fill 6 197 4 12 199 11 air'], 'cactus': ['/fill 6 199 4 12 199 11 cactus strict'], 'powder snow': ['/fill 7 200 5 11 200 10 powder_snow keep'],
            'berry bush': ['/fill 7 200 5 11 200 10 sweet_berry_bush keep'], 'slabs': ['/fill 7 200 5 11 200 10 stone_slab keep'], 'magma': ['/fill 6 199 4 12 199 11 magma_block'], 'other bed': ['/setblock 9 200 7 blue_bed[facing=east,part=foot]', '/setblock 10 200 7 blue_bed[facing=east,part=head]', '/setblock 9 200 8 air'],
            'forced': ['/spawnpoint @s 5 200 5 30 20'], 'forced blocked': ['/spawnpoint @s 5 200 5', '/fill 5 200 5 5 201 5 stone']}
    for what, commands in back.items():
        for facing in ('south', 'west'):
            n += 1
            label = f'come back: {what} facing {facing}'
            ops = begin(n) + sweep.quiet('/time set 14000', *(bed if facing == 'south' else ['/setblock 9 200 8 red_bed[facing=west,part=foot]', '/setblock 8 200 8 red_bed[facing=west,part=head]']))
            ops += sweep.use_on(9, 200, 7 if facing == 'south' else 8) + sweep.tick(3) + sweep.command(0) + sweep.tick(2) + me(label + ' (woke)') + sweep.quiet(*commands) + sweep.quiet('/damage @s 1000 fall') + sweep.tick(2) + sweep.sent('', False)
            yield ops + again() + me(label, ('Rotation',)) + more(label)
    for charges in range(5):
        for dimension in ('nether', 'overworld'):
            n += 1
            label = f'anchor {charges} {dimension}'
            ops = begin(n) + sweep.quiet(f'/setblock 9 200 7 respawn_anchor[charges={charges}]', '/spawnpoint @s 9 200 7', '/item replace entity @s weapon.mainhand with glowstone 3') + sweep.tick(1) + sweep.use_on(9, 200, 7) + sweep.tick(2) + me(label) + more(label)
            if dimension == 'nether':
                ops += sweep.quiet('/item replace entity @s weapon.mainhand with air') + sweep.use_on(9, 200, 7) + sweep.tick(3) + me(label + ' empty hand') + more(label + ' empty hand')
            yield ops + again()


def experience():
    n = 1500
    for value in (1, 2, 3, 7, 17, 73, 149, 1237, 2477, 40000):
        for tool in ('', 'iron_sword[damage=200,enchantments={"minecraft:mending":1}]', 'iron_sword[damage=3,enchantments={"minecraft:mending":1}]'):
            n += 1
            label = f'orb {value} {tool}'
            ops = begin(n) + sweep.quiet(*[f'/item replace entity @s weapon.mainhand with {tool}'] * bool(tool), *['/item replace entity @s armor.head with iron_helmet[damage=100,enchantments={"minecraft:mending":1}]'] * bool(tool))
            for i in range(3):
                ops += sweep.quiet(f'/summon experience_orb 7.5 200 7.5 {{Value:{value},Count:{i + 1}}}') + sweep.tick(1)
            yield ops + me(label) + sweep.tick(12) + me(label + ' +12') + more(label)
    for commands in (['/xp add @s 100 points'], ['/xp add @s 5 levels', '/xp add @s -3 points'], ['/xp set @s 16 levels', '/xp add @s 37 points'], ['/xp set @s 31 levels', '/xp add @s 400 points'], ['/xp add @s -100 points'], ['/xp add @s 2147483647 points'], ['/xp set @s 10 levels', '/xp add @s -11 levels'],
                     ['/xp set @s 4 levels', '/xp add @s 1 levels'], ['/xp set @s 29 levels', '/xp add @s 1 levels', '/xp add @s 5 levels'], ['/xp set @s 5 levels', '/xp set @s 1000 points']):
        n += 1
        yield begin(n) + sweep.shown(str(commands), *commands) + sweep.tick(1) + me(str(commands)) + more(str(commands))


def groups():
    ops = sweep.setup() + sweep.accept_teleport() + sweep.tick(1) + sweep.quiet('/setworldspawn 3 200 3', '/gamerule respawn_radius 0', '/fill 0 197 16 15 199 31 stone')
    for n, stat in enumerate(['jump', 'fall_one_cm', 'walk_one_cm', 'sprint_one_cm', 'crouch_one_cm', 'swim_one_cm', 'walk_under_water_one_cm', 'walk_on_water_one_cm', 'climb_one_cm', 'fly_one_cm', 'deaths', 'damage_taken', 'damage_absorbed', 'damage_resisted', 'sleep_in_bed', 'time_since_death',
                              'time_since_rest', 'sneak_time', 'drop']):
        ops += sweep.quiet(f'/scoreboard objectives add s{n} minecraft.custom:minecraft.{stat}')
    ops += sweep.quiet('/scoreboard objectives add k0 minecraft.killed_by:minecraft.zombie', '/scoreboard objectives add k1 deathCount', '/scoreboard objectives add k2 minecraft.used:minecraft.totem_of_undying', '/scoreboard objectives add k3 minecraft.used:minecraft.bread')
    yield ops
    for part in (hunger, moved, falls, stood, beds, experience, deaths):
        yield from part()


if __name__ == '__main__':
    sweep.run('server_life_sweep', groups())
