#!/usr/bin/env python3
"""A mob that its own step discards is gone in that tick, with AI and without.

Each mob is alone with little time left, the player only watches, and the level is asked after every tick whether it is still there.
A silverfish is walled in by stone and hides in it, some mobs die or burn to death as their time runs out, and some turn into another mob.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

MOB = "@e[tag=m,limit=1]"
CASES = [  # mob, its data, what is read from it
    ("wandering_trader", "DespawnDelay:5", "DespawnDelay"),
    ("wandering_trader", "DespawnDelay:5,PersistenceRequired:1b", "DespawnDelay"),
    ("wandering_trader", "DespawnDelay:0", "DespawnDelay"),
    ("trader_llama", "DespawnDelay:5", "DespawnDelay"),
    ("trader_llama", "DespawnDelay:5,PersistenceRequired:1b", "DespawnDelay"),
    ("endermite", "Lifetime:2395", "Lifetime"),
    ("endermite", "Lifetime:2395,PersistenceRequired:1b", "Lifetime"),
    ("endermite", "Lifetime:2400,PersistenceRequired:1b", "Lifetime"),
    ("skeleton_horse", "SkeletonTrap:1b,SkeletonTrapTime:17995", "SkeletonTrapTime"),
    ("skeleton_horse", "SkeletonTrap:1b,SkeletonTrapTime:17995,PersistenceRequired:1b", "SkeletonTrapTime"),
    ("vex", "life_ticks:5,Health:1f", "Health"),
    ("wither", "Health:1f", "Health"),
    ("creeper", "ignited:1b,Fuse:5s", "Fuse"),
    ("sulfur_cube", "Size:0,fuse:5", "fuse"),
    ("warden", "Brain:{memories:{}}", "Health"),
]
AROUND = ("7 200 8", "9 200 8", "8 199 8", "8 201 8", "8 200 7", "8 200 9")
HIDING = [("stone", "infested_stone", True), ("deepslate", "infested_deepslate", True), ("stone", "infested_stone", False)]  # the block around the silverfish, mob_griefing
OOZING = "active_effects:[{id:oozing,duration:900}],equipment:{mainhand:{id:stone}},drop_chances:{mainhand:2f}"
DYING = [  # mob, its data: dead before its time is up, and burnt to death in the tick it is up
    ("wandering_trader", f"DespawnDelay:5,Health:0f,{OOZING}"),
    ("wandering_trader", f"DespawnDelay:60,Health:0f,{OOZING}"),
    ("wandering_trader", f"DespawnDelay:5,Health:1f,Fire:24s,{OOZING}"),
    ("endermite", f"Lifetime:2395,Health:0f,{OOZING}"),
    ("endermite", f"Lifetime:2395,Health:1f,Fire:24s,{OOZING}"),
]
GEAR = "equipment:{mainhand:{id:iron_sword},head:{id:iron_helmet}},drop_chances:{mainhand:2f,head:0f}"
TURNING = [  # mob, its data, the block it stands in, what it turns into
    ("tadpole", "Age:23995", "water", "frog"),
    ("zombie", f"DrownedConversionTime:5,{GEAR}", "water", "drowned"),
    ("husk", f"DrownedConversionTime:5,{GEAR}", "water", "zombie"),
    ("piglin", f"TimeInOverworld:295,{GEAR},Inventory:[{{id:gold_ingot,count:3}},{{id:arrow,count:9}}]", "air", "zombified_piglin"),
    ("piglin_brute", f"TimeInOverworld:295,{GEAR}", "air", "zombified_piglin"),
    ("hoglin", "TimeInOverworld:295", "air", "zoglin"),
    ("hoglin", "TimeInOverworld:295,Passengers:[{id:piglin,IsImmuneToZombification:1b,Tags:[r]}]", "air", "zoglin"),
]


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def clear(number, *lines):
    return (quiet("kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(2)
            + quiet("fill 0 199 0 15 209 15 air strict", "fill 0 199 0 15 199 15 stone strict", *lines)
            + [{"op": "sync_randoms", "uniquifier": 70000 + 1000 * number, "entity_id": 1500000 + 1000 * number, "level_seed": 500 + number}])


def scene(number, kind, data, field, no_ai):
    name = f"{kind} {{{data}}} {'without' if no_ai else 'with'} AI"
    ops = clear(number, "fill 5 200 5 10 205 10 glass outline")
    ops += quiet(f"summon {kind} 8 200 8 {{Tags:[m],Silent:1b,NoAI:{int(no_ai)}b,{data}}}")
    for ticks in (1,) * 10 + (60, 1200 if kind == "warden" else 60, 200):
        ops += tick(ticks) + run(name, "execute if entity @e[tag=m]", f"data get entity {MOB} {field}")
    return name, ops


def hiding(number, block, infested, griefing):
    name = f"silverfish in {block}, mob_griefing {griefing}"
    ops = clear(number, f"fill 5 199 5 11 203 11 {block} strict", "setblock 8 200 8 air strict", f"gamerule mob_griefing {str(griefing).lower()}")
    ops += quiet("summon silverfish 8 200 8 {Tags:[m],Silent:1b}")
    for _ in range(100):
        ops += tick(1) + run(name, "execute if entity @e[tag=m]", *(f"execute if block {pos} {infested}" for pos in AROUND))
    return name, ops + quiet("gamerule mob_griefing false")


def dying(number, kind, data):
    name = f"dying {kind} {{{data}}}"
    ops = clear(number, "fill 5 200 5 10 205 10 glass outline") + quiet(f"summon {kind} 8 200 8 {{Tags:[m],Silent:1b,{data}}}")
    for ticks in (1,) * 25 + (60,):
        ops += tick(ticks) + run(name, "execute if entity @e[tag=m]", f"data get entity {MOB} DeathTime", *(f"execute if entity @e[type={kind}]" for kind in ("slime", "item", "experience_orb")))
    return name, ops


def turning(number, kind, data, block, into):
    name = f"{kind} {{{data}}} in {block}"
    new = f"@e[type={into},limit=1]"
    ops = clear(number, "fill 7 200 7 9 203 9 glass outline", f"setblock 8 200 8 {block}") + quiet(f"summon {kind} 8 200 8 {{Tags:[m],Silent:1b,{data}}}")
    for ticks in (1,) * 10 + (40,):
        ops += tick(ticks) + run(name, f"execute if entity @e[type={kind}]", f"execute if entity {new}", *(f"data get entity {new} {field}" for field in ("Health", "equipment", "active_effects")),
                                 f"execute as {new} on passengers run data get entity @s Tags", "execute as @e[tag=r] on vehicle run data get entity @s Health",
                                 *(f'execute if entity @e[type=item,nbt={{Item:{{id:"minecraft:{item}"}}}}]' for item in ("iron_sword", "iron_helmet", "gold_ingot", "arrow")))
    return name, ops


def groups():
    start = quiet("forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
                  "difficulty normal", "time set midnight", "weather clear", "gamemode spectator @s", "tp @s 8 215 8")
    start += [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + tick(100)
    cases = [(*case, no_ai) for case in CASES for no_ai in (False, True)
             if not (no_ai and case[0] == "vex")]  # its time counts in tick(), a step of its own that NoAI skips here
    scenes = [(scene, *case) for case in cases] + [(hiding, *case) for case in HIDING] + [(dying, *case) for case in DYING] + [(turning, *case) for case in TURNING]
    return [("start", start)] + [make(number, *case) for number, (make, *case) in enumerate(scenes)]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
