#!/usr/bin/env python3
"""A camel that is hit is on its feet at once: its `LastPoseTick`, counted from the clock, right after each kind of hit."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

CAMEL = "@e[tag=it,limit=1]"
KILL = 'setblock 0 198 5 command_block{auto:1b,Command:"kill @e[type=!player]"}'
# What is done to the sitting camel, one step after the other.
HITS = {
    "a hit": ["damage {} 1 generic"],
    "a mob's hit": ["damage {} 1 mob_attack by @e[tag=other,limit=1]"],
    "fall": ["damage {} 1 fall"],
    "nothing left of the damage": ["effect give {} resistance 10 4", "damage {} 1 generic"],
    "no damage": ["damage {} 0 generic"],
    "invulnerable": ["data merge entity {} {{Invulnerable:1b}}", "damage {} 1 generic"],
    "fire with fire resistance": ["effect give {} fire_resistance 10", "damage {} 1 on_fire"],
    "absorbed": ["effect give {} absorption 10 4", "damage {} 1 generic"],
    "a second hit no stronger": ["damage {} 2 generic", "data merge entity {} {{LastPoseTick:-1L}}", "damage {} 2 generic"],
    "a second hit stronger": ["damage {} 2 generic", "data merge entity {} {{LastPoseTick:-1L}}", "damage {} 3 generic"],
    "the last hit": ["damage {} 1000 generic"],
}


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def pose(label):
    """How long ago the pose changed (a sitting camel's tick is negative), and whether its box reaches two blocks up."""
    ops = quiet("scoreboard players set pose n -99999", f"execute store result score pose n run data get entity {CAMEL} LastPoseTick",
                "execute store result score now n run time query gametime")
    return ops + run(label, "execute if score pose n matches 0.. run scoreboard players operation pose n -= now n", "scoreboard players get pose n",
                     f"execute positioned 4 202 4 if entity @e[tag=it,dx=0,dy=0,dz=0]")


def groups():
    out = [("start", quiet(
        "forceload add 0 0", "scoreboard objectives add n dummy", "gamerule spawn_mobs false", "gamerule advance_time false", "difficulty normal",
        "time set noon", "gamemode spectator @s", "tp @s 4.5 230 40") + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + tick(100))]
    for kind in ("camel", "camel_husk"):
        for data in ("NoAI:1b,", "", "NoAI:1b,Age:-24000,"):
            for name, steps in HITS.items():
                label = f"{kind} {{{data}}} {name}"
                ops = quiet(KILL) + tick(3) + quiet("setblock 0 198 5 air", "kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(2)
                ops += quiet("fill 0 199 0 8 205 8 glass strict", "fill 1 200 1 7 204 7 air strict",
                             "summon %s 4.5 200 4.5 {Tags:[it],PersistenceRequired:1b,%sLastPoseTick:-1L}" % (kind, data),
                             "summon pig 1.5 200 1.5 {Tags:[other],NoAI:1b}") + tick(5) + pose(label + ", before")
                for step in steps:
                    ops += run(label, step.format(CAMEL)) + pose(f"{label}, after {step.split()[0]}")
                ops += tick(1) + pose(label + " +1")
                out.append((label, ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
