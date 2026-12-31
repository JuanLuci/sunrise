#!/usr/bin/env python3
"""When a mob takes the goals of the mob it rides: summoned on it, getting on and getting off at each tick of the five between two `updateControlFlags`.

Until then the ridden mob runs its own goals, which draw from its random and move it, so a tick too early or too late shows in where it stands and looks.
A mob in a boat or a minecart keeps its goals. The randoms of both games are set before each scene.
"""
from itertools import count
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

KINDS = """happy_ghast horse donkey mule llama trader_llama skeleton_horse zombie_horse cow pig sheep chicken strider wolf iron_golem zombie husk
 zombified_piglin skeleton spider cave_spider creeper ravager hoglin""".split()
# These think with a brain in vanilla, which a rider does not hold; hoglins are above.
BRAINS = "allay armadillo frog goat nautilus zombie_nautilus piglin piglin_brute zoglin".split()
RIDER = "Tags:[r],PersistenceRequired:1b,Silent:1b,NoAI:1b"
VEHICLES = ("oak_boat", "minecart")
NUMBERS = count(1)


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def look(name, first, last, step):
    ops = []
    for at in range(first, last + 1, step):
        ops += tick(step) + run(f"{name} +{at}", *(f"data get entity @e[tag=m,limit=1] {field}" for field in ("Pos", "Rotation")))
    return ops


def room():
    number = next(NUMBERS)
    ops = quiet("kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(20)
    ops += quiet("fill 1 199 1 14 209 14 glass strict", "fill 2 199 2 13 199 13 grass_block strict", "fill 2 200 2 13 208 13 air strict")
    return ops + [{"op": "sync_randoms", "uniquifier": 9341 + 7919 * number, "entity_id": 9341000 + 100 * number, "level_seed": 9341 + number}]


def mob(kind, more=""):
    tame = ",Tame:1b" if kind in KINDS[1:8] else ""
    tame += ",IsImmuneToZombification:1b" if kind.startswith("piglin") else ""
    return "%s 7.5 200 7.5 {Tags:[m],PersistenceRequired:1b,Silent:1b%s%s}" % (kind, tame, more)


def summoned(kind, rider):
    name = f"{kind}, summoned under a {rider}"
    return name, room() + quiet("summon " + mob(kind, ",Passengers:[{id:%s,%s}]" % (rider, RIDER))) + look(name, 1, 12, 1) + look(name, 20, 60, 8)


def on_and_off(kind, wait):
    name = f"{kind}, a zombie gets on after {10 + wait} ticks"
    ops = room() + quiet(f"summon {mob(kind)}", "summon zombie 7.5 206 7.5 {NoGravity:1b,%s}" % RIDER) + look(name, 1, 1, 1) + tick(9 + wait)
    ops += quiet("ride @e[tag=r,limit=1] mount @e[tag=m,limit=1]") + look(name, 1, 8, 1) + tick(5)
    ops += quiet("ride @e[tag=r,limit=1] dismount", "tp @e[tag=r,limit=1] 7.5 206 7.5")
    name += " and off again"
    return name, ops + look(name, 1, 8, 1) + look(name, 16, 56, 8)


def aboard(kind, vehicle):
    name = f"{kind} in a {vehicle}"
    ops = room() + quiet("summon %s 7.5 200 7.5 {Passengers:[{id:%s,Tags:[m],PersistenceRequired:1b,Silent:1b}]}" % (vehicle, kind))
    return name, ops + look(name, 4, 60, 4)


def groups():
    start = quiet(
        "forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
        "difficulty normal", "time set midnight", "weather clear", "gamemode spectator @s", "tp @s 60 230 60")
    scenes = [summoned(kind, "zombie") for kind in KINDS] + [summoned("ravager", "pillager"), summoned("spider", "skeleton"), summoned("horse", "slime")]
    scenes += [on_and_off(kind, wait) for kind in KINDS for wait in range(5)]
    scenes += [aboard(kind, vehicle) for kind in ("cow", "zombie", "spider", "horse") for vehicle in VEHICLES]
    scenes += [summoned(kind, "zombie") for kind in BRAINS] + [on_and_off(kind, 0) for kind in BRAINS]
    return [("start", start + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])] + scenes + [("end", quiet("kill @e[type=!player]"))]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
