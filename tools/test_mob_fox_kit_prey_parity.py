#!/usr/bin/env python3
"""When a fox starts to hunt: a kit from breeding or from a spawn egg used on its parent only after it is loaded.

The fox's target is read after enough ticks for its goals to have looked for the prey many times.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

PREY = "{Tags:[prey],NoAI:1b,PersistenceRequired:1b,attributes:[{id:\"minecraft:max_health\",base:1024}],Health:1024f%s}"
KILL = 'setblock 0 198 5 command_block{auto:1b,Command:"kill @e[type=!player]"}'


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def pen():
    ops = quiet(KILL) + tick(3) + quiet("setblock 0 198 5 air", "kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(2)
    return ops + quiet("fill 0 199 0 8 204 8 air strict", "fill 1 199 1 7 203 7 glass strict", "fill 2 200 2 6 202 6 air strict")


def hunts(label, prey, fox="@e[type=fox]"):
    kind, data = prey
    summon = quiet("kill @e[tag=prey]") + tick(25) + quiet("tp %s 3.5 200 3.5" % fox, "summon %s 5.5 200 5.5 " % kind + PREY % data)
    return summon + tick(160) + run(f"{label}, {kind}", f"execute as {fox} on target if entity @s[tag=prey]")


CHICKEN, RABBIT, TURTLE, COD = ("chicken", ""), ("rabbit", ""), ("turtle", ",Age:-24000"), ("cod", "")


def groups():
    out = [("start", quiet(
        "forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule mob_griefing false", "time set midnight",
        "difficulty normal", "gamemode creative @s", "attribute @s minecraft:entity_interaction_range base set 60", "tp @s 4.5 212 4.5",
        "gamemode spectator @s") + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])]
    for number, kind in enumerate(("red", "snow")):
        label = f"bred {kind}"
        ops = pen()
        for x in (3.5, 5.0):
            ops += run(label, 'summon fox %s 200 4.5 {Tags:[parent],Type:"%s",PersistenceRequired:1b,InLove:600}' % (x, kind))
        ops += tick(150) + quiet("kill @e[tag=parent]") + tick(25) + run(label, "data get entity @e[type=fox,limit=1] Type")
        for prey in (CHICKEN, RABBIT, TURTLE, COD):
            ops += hunts(label, prey)
        ops += quiet("data merge entity @e[type=fox,limit=1] {Air:299s}")
        for prey in (CHICKEN, COD):
            ops += hunts(label + " after a data merge", prey)
        out.append((label, ops))
        label = f"egg on {kind}"
        ops = pen() + quiet("gamemode creative @s", "tp @s 4.5 205 4.5")
        ops += run(label, 'summon fox 4.5 200 4.5 {Tags:[parent],Type:"%s",NoAI:1b,UUID:[I;9,0,0,%d]}' % (kind, number))
        ops += quiet("item replace entity @s weapon.mainhand with fox_spawn_egg") + tick(2)
        ops += [{"op": "mob_interact", "uuid": f"00000009-0000-0000-0000-{number:012x}"}] + tick(2)
        ops += quiet("clear @s", "gamemode spectator @s", "kill @e[tag=parent]") + tick(25) + run(label, "data get entity @e[type=fox,limit=1] Type")
        out.append((label, ops + hunts(label, CHICKEN) + hunts(label, COD)))
        label = f"loaded {kind}"
        ops = pen() + run(label, 'summon fox 3.5 200 3.5 {Type:"%s",Age:-24000}' % kind)
        out.append((label, ops + hunts(label, CHICKEN) + hunts(label, COD)))
    label = "summoned plain"
    out.append((label, pen() + run(label, "summon fox 3.5 200 3.5") + hunts(label, CHICKEN) + hunts(label, TURTLE)))
    label = "bred, then through another level"
    ops = pen()
    for x in (3.5, 5.0):
        ops += run(label, 'summon fox %s 200 4.5 {Tags:[parent],PersistenceRequired:1b,InLove:600}' % x)
    ops += tick(150) + quiet("kill @e[tag=parent]", "execute in the_nether run forceload add 0 0", "execute in the_nether run tp @s 4.5 212 4.5")
    ops += tick(100) + [{"op": "settle"}]
    ops += quiet("fill 1 199 1 7 203 7 glass strict", "fill 2 200 2 6 202 6 air strict", "execute in the_nether run tp @e[type=fox] 3.5 200 3.5")
    ops += tick(5) + run(label, "execute in the_nether if entity @e[type=fox,distance=0..]")
    ops += quiet("execute in overworld run tp @e[type=fox] 3.5 200 3.5", "execute in the_nether run forceload remove 0 0",
                 "execute in overworld run tp @s 4.5 212 4.5") + tick(20) + [{"op": "settle"}]
    ops += run(label, "execute in overworld if entity @e[type=fox,distance=0..]")
    out.append((label, ops + hunts(label, CHICKEN)))
    return out + [ordered(*case) for case in ORDERED]


# What a fox prefers with a chicken and a cod beside it, by how it was made and where.
ORDERED = [(biome, how) for biome in ("plains", "snowy_plains") for how in ("summoned", "summoned with its variant", "from a spawner", "from a spawner with its variant")]


def ordered(biome, how):
    label = f"{how} in {biome}"
    data = '{id:"fox",Type:"snow"}' if "variant" in how else '{id:"fox"}'
    ops = pen() + quiet(f"fillbiome 0 196 0 8 206 8 {biome}")
    if "spawner" in how:
        ops += quiet("fill 0 210 0 8 210 8 barrier", "gamemode creative @s", "tp @s 4.5 211 4.5",
                     "setblock 4 199 4 spawner{Delay:5s,MinSpawnDelay:5s,MaxSpawnDelay:6s,SpawnCount:1s,SpawnRange:1s,MaxNearbyEntities:1s,RequiredPlayerRange:64s,"
                     "SpawnData:{entity:%s,custom_spawn_rules:{block_light_limit:[0,15],sky_light_limit:[0,15]}}}" % data) + tick(60)
        ops += quiet("setblock 4 199 4 glass", "fill 0 210 0 8 210 8 air", "gamemode spectator @s") + tick(5)
        ops += quiet("tag @e[type=fox,limit=1,sort=nearest] add keep", "kill @e[type=fox,tag=!keep]") + tick(25)
    else:
        ops += quiet("summon fox 3.5 200 3.5" + (' {Type:"snow"}' if "variant" in how else ""))
    ops += quiet("tp @e[type=fox,limit=1] 3.5 200 3.5", "summon chicken 5.5 200 5.5 " + PREY % "", "summon cod 5.5 200 3.5 " + PREY % "") + tick(200)
    ops += run(label, "execute if entity @e[type=fox]", "data get entity @e[type=fox,limit=1] Type")
    return label, ops + [op for kind in ("chicken", "cod") for op in run(f"{label}, {kind}", f"execute as @e[type=fox] on target if entity @s[type={kind}]")]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
