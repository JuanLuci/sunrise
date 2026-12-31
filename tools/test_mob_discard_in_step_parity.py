#!/usr/bin/env python3
"""A mob that its own step discards is gone in that tick, with AI and without.

Each mob is alone with little time left, the player only watches, and the level is asked after every tick whether it is still there.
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


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def scene(number, kind, data, field, no_ai):
    name = f"{kind} {{{data}}} {'without' if no_ai else 'with'} AI"
    ops = quiet("kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(2)
    ops += quiet("fill 0 199 0 15 209 15 air strict", "fill 0 199 0 15 199 15 stone strict", "fill 5 200 5 10 205 10 glass outline")
    ops += [{"op": "sync_randoms", "uniquifier": 70000 + 1000 * number, "entity_id": 1500000 + 1000 * number, "level_seed": 500 + number}]
    ops += quiet(f"summon {kind} 8 200 8 {{Tags:[m],Silent:1b,NoAI:{int(no_ai)}b,{data}}}")
    for ticks in (1,) * 10 + (60, 1200 if kind == "warden" else 60, 200):
        ops += tick(ticks) + run(name, "execute if entity @e[tag=m]", f"data get entity {MOB} {field}")
    return name, ops


def groups():
    start = quiet("forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
                  "difficulty normal", "time set midnight", "weather clear", "gamemode spectator @s", "tp @s 8 215 8")
    start += [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + tick(100)
    cases = [(*case, no_ai) for case in CASES for no_ai in (False, True)
             if not (no_ai and case[0] == "vex")]  # its time counts in tick(), a step of its own that NoAI skips here
    return [("start", start)] + [scene(number, *case) for number, case in enumerate(cases)]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
