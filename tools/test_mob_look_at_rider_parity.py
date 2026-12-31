#!/usr/bin/env python3
"""Whether a mob looks at the player on its back: every kind with a goal that looks at players, with the player riding it, riding a slime that rides it, and standing beside it.

A look draws its length from the mob's own random, so one look too many moves every draw after it, and the mob walks and turns at other ticks.
The randoms of both games are set before each scene.
"""
from itertools import count
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

KINDS = """horse donkey mule llama trader_llama skeleton_horse zombie_horse cow mooshroom pig sheep chicken rabbit turtle panda polar_bear strider
 fox wolf cat ocelot parrot dolphin iron_golem snow_golem wandering_trader zombie husk drowned zombie_villager zombified_piglin skeleton stray bogged
 parched wither_skeleton spider cave_spider creeper enderman endermite witch blaze guardian elder_guardian shulker vex ravager evoker illusioner
 pillager vindicator wither""".split()
HORSES = KINDS[:7]
# A slime does not steer what it rides, so the mob under it keeps its own goals.
SLIME = "slime 7.5 200 7.5 {Tags:[s],Size:0,NoAI:1b,Silent:1b,PersistenceRequired:1b}"
SEATS = {
    "on its back": ("ride @s mount @e[tag=m,limit=1]",),
    "on a slime on its back": (f"summon {SLIME}", "ride @e[tag=s,limit=1] mount @e[tag=m,limit=1]", "ride @s mount @e[tag=s,limit=1]"),
    "beside it": (),
}
NUMBERS = count(1)


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def scene(kind, seat):
    name = f"{kind}, player {seat}"
    number = next(NUMBERS)
    ops = quiet("ride @s dismount", "tp @s 7.5 215 7.5 0 0", "execute as @e[type=slime] run data merge entity @s {Size:0}", "kill @e[type=!player]")
    ops += tick(25) + quiet("kill @e[type=!player]") + tick(20)
    ops += quiet("fill 1 199 1 14 205 14 glass strict", "fill 2 199 2 13 199 13 grass_block strict", "fill 2 200 2 13 204 13 air strict")
    ops += [{"op": "sync_randoms", "uniquifier": 7201 + 7919 * number, "entity_id": 7201000 + 100 * number, "level_seed": 7201 + number}]
    tame = ",Tame:1b" if kind in HORSES else ""
    ops += quiet("summon %s 7.5 200 7.5 {Tags:[m],PersistenceRequired:1b,Silent:1b%s}" % (kind, tame), "tp @s 8.5 200 9.5 0 0", *SEATS[seat])
    for step in range(1, 13):
        ops += tick(20) + run(f"{name} +{step * 20}", *(f"data get entity @e[tag=m,limit=1] {field}" for field in ("Pos", "Rotation")))
    return name, ops


def groups():
    start = quiet(
        "forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
        "difficulty normal", "time set midnight", "weather clear", "gamemode creative @s", "setblock 7 214 7 barrier", "tp @s 7.5 215 7.5")
    end = quiet("ride @s dismount", "tp @s 7.5 215 7.5", "kill @e[type=!player]")
    return [("start", start + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])] + [scene(k, s) for k in KINDS for s in SEATS] + [("end", end)]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    driver.corpus_module.TICK_PLAYER = True
    raise SystemExit(driver.main())
