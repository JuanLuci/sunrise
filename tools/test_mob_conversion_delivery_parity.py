#!/usr/bin/env python3
"""What a mob hands to the one it turns into: tags, team, name, flags, effects, lead, equipment and drop chances.

Every conversion that keeps the old mob's place runs once with a mob that has all of it and once with a plain one; the cure runs also with a golden apple from the player.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

UUID = "00000000-0000-00c3-0000-000000000001"
MOB = "@e[type=!player,type=!item,type=!lightning_bolt,type=!leash_knot,type=!experience_orb,limit=1]"
FULL = ('Tags:[m,one,two,three,"a longer one",zz],CustomName:"Bob",CustomNameVisible:1b,PersistenceRequired:1b,LeftHanded:1b,Invulnerable:1b,NoGravity:1b,'
        "CanPickUpLoot:1b,PortalCooldown:200,data:{a:1,b:{c:"kept"}},leash:[I;5,201,8],AbsorptionAmount:3f,"
        'active_effects:[{id:speed,amplifier:1,duration:900,show_icon:0b},{id:fire_resistance,duration:-1,ambient:1b},{id:luck,duration:300}],'
        "equipment:{mainhand:{id:iron_sword},offhand:{id:shield},head:{id:iron_helmet,components:{damage:7}},chest:{id:leather_chestplate},"
        "feet:{id:iron_boots,components:{enchantments:{binding_curse:1}}},body:{id:wolf_armor},saddle:{id:saddle}},"
        "drop_chances:{mainhand:2f,head:0.5f,chest:0f,saddle:2f}")
VILLAGER = 'VillagerData:{type:"minecraft:snow",profession:"minecraft:cleric",level:3},Xp:80,Gossips:[{Type:major_positive,Target:[I;1,2,3,4],Value:20}]'
CASES = [  # mob, its data, the block it stands in, what turns it
    ("zombie_villager", f"ConversionTime:5,{VILLAGER}", "", ""),
    ("zombie_villager", f"ConversionTime:5,IsBaby:1b,{VILLAGER}", "", ""),
    ("zombie_villager", f"NoAI:1b,{VILLAGER}", "", "apple"),
    ("tadpole", "Age:23995", "water", ""),
    ("zombie", "DrownedConversionTime:5", "water", ""),
    ("zombie", "DrownedConversionTime:5,IsBaby:1b,CanBreakDoors:1b", "water", ""),
    ("husk", "DrownedConversionTime:5", "water", ""),
    ("skeleton", "Health:20f", "powder_snow", "cold"),
    ("piglin", "TimeInOverworld:295", "", ""),
    ("piglin_brute", "TimeInOverworld:295", "", ""),
    ("hoglin", "TimeInOverworld:295,Age:900", "", ""),
    ("pig", "Age:900", "", "bolt"),
    ("villager", f"Age:900,{VILLAGER}", "", "bolt"),
]
FIELDS = ("Tags data CustomName CustomNameVisible Silent NoAI NoGravity Invulnerable PersistenceRequired CanPickUpLoot PortalCooldown leash AbsorptionAmount "
          "equipment.mainhand equipment.offhand equipment.head equipment.chest equipment.legs equipment.feet equipment.body equipment.saddle drop_chances.mainhand "
          "drop_chances.head drop_chances.chest drop_chances.saddle Age IsBaby CanBreakDoors HurtTime VillagerData VillagerDataFinalized Xp Inventory "
          "Gossips[{Type:major_positive}].Value Gossips[{Type:minor_positive}].Value").split()
FIELDS += [f'active_effects[{{id:"minecraft:{effect}"}}]' for effect in ("speed", "fire_resistance", "luck", "nausea", "strength")]
PLACE = ["Pos", "Rotation", "fall_distance"]  # a tadpole and its frog have other sizes, which moves the frog


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def read(name):
    return (run(name, *(f"data get entity {MOB} {field}" for field in FIELDS + PLACE * (not name.startswith("tadpole"))))
            + run(name, *(f"execute if entity @e[type=!player,tag={tag}]" for tag in ("m", "zz")), "execute if entity @e[team=red]", "gamerule send_command_feedback false", "execute store result score #n n run team list red",
                  "gamerule send_command_feedback true", "scoreboard players get #n n",
                  "execute if entity @e[type=item]", *(f"execute if entity @e[type=item,nbt={{Item:{{id:\"minecraft:{item}\"}}}}]" for item in ("iron_sword", "saddle", "lead")),
                  f"execute as {MOB} run execute if entity @s[nbt={{LeftHanded:1b}}]"))


def scene(number, kind, data, block, turn, full):
    name = f"{kind} {{{data}}} {block} {turn} {'with everything' if full else 'plain'}"
    data = f"UUID:[I;0,195,0,1],Silent:{int(full)}b,{data}" + (f",{FULL}" if full else ",Tags:[m]")
    ops = quiet("kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(2)
    ops += quiet("fill 0 199 0 15 209 15 air strict", "fill 0 199 0 15 199 15 stone strict", "fill 7 200 7 9 203 9 glass outline", "setblock 5 201 8 oak_fence",
                 f"setblock 8 200 8 {block or 'air'}", "tp @s 8 215 8", "gamemode spectator @s")
    ops += [{"op": "sync_randoms", "uniquifier": 70000 + 1000 * number, "entity_id": 1500000 + 1000 * number, "level_seed": 500 + number}]
    ops += quiet(f"summon {kind} 8.5 200 8.5 {{{data}}}")
    if full:
        ops += quiet(f"team join red {UUID}")
    if turn == "apple":
        ops += quiet("fill 7 200 7 9 203 9 air strict", "gamemode survival @s", "tp @s 8.5 200 10.5 180 20", f"effect give {UUID} weakness 60",
                     "item replace entity @s weapon.mainhand with golden_apple 2") + tick(1)
        ops += [{"op": "mob_interact", "uuid": UUID}] + run(name, f"data get entity {UUID} ConversionTime", "data get entity @s SelectedItem")
        ops += tick(2) + quiet(f"data merge entity {UUID} {{ConversionTime:3}}")
    if turn == "cold":  # it must have felt the snow first
        ops += tick(2) + quiet(f"data merge entity {UUID} {{StrayConversionTime:4}}")
    if turn == "bolt":
        ops += quiet("summon lightning_bolt 8.5 200 8.5")
    for ticks in (1,) * 9:
        ops += tick(ticks) + read(name)
    return name, ops


def groups():
    start = quiet("forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
                  "gamerule fire_spread_radius_around_player 0", "difficulty normal", "time set midnight", "weather clear", "gamemode spectator @s", "tp @s 8 215 8", "team add red",
                  "team modify red color red", "scoreboard objectives add n dummy")
    start += [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + tick(100)
    cases = [(*case, full) for case in CASES for full in (False, True)]
    return [("start", start)] + [scene(number, *case) for number, case in enumerate(cases)]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
