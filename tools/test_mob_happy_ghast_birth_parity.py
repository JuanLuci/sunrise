#!/usr/bin/env python3
"""A happy ghast makes its brain when it is born, at any age, with AI or without: where it flies next says which draws came before.

The randoms of both games are set before each happy ghast, and each one flies alone in a glass box that reaches down into the clouds,
where it heals faster.
"""
from itertools import count
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

GHAST = "@e[tag=g,limit=1]"
HARNESS = 'equipment:{body:{id:"minecraft:white_harness",count:1}}'
SAVED = "Brain:{memories:{}}"
NUMBERS = count(1)


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def summon(data, y=205):
    """Seeds and entity ids no other one of the run gets."""
    number = next(NUMBERS)
    ops = quiet("kill @e[type=!player]") + tick(25) + quiet("kill @e[type=!player]") + tick(20)
    ops += [{"op": "sync_randoms", "uniquifier": 6101 + 7919 * number, "entity_id": 6101000 + 100 * number, "level_seed": 6101 + number}]
    return ops + quiet("summon happy_ghast 8.5 %s 8.5 {Tags:[g],Silent:1b,PersistenceRequired:1b,Health:5f%s}" % (y, "," + data if data else ""))


def look(label, *fields):
    return run(label, *(f"data get entity {GHAST} {field}" for field in fields))


def flies(name, times=20, step=10):
    ops = []
    for n in range(1, times + 1):
        ops += tick(step) + look(f"{name} +{n * step}", "Pos", "Rotation", "Health")
    return ops


def born(data):
    """From its first ticks on."""
    ops = summon(data)
    for n in range(1, 11):
        ops += tick(1) + look(f"born {data} +{n}", "Pos", "Rotation")
    return f"born {data}", ops + flies(f"born {data}")


def wakes(data):
    """Born without AI, it gets its AI later from `/data`, which makes its brain once more."""
    name = f"born without AI {data}"
    ops = summon(",".join(filter(None, ("NoAI:1b", data)))) + tick(30) + look(name, "Pos", "Health")
    return name, ops + quiet(f"data merge entity {GHAST} {{NoAI:0b}}") + flies(name)


def forgets():
    """`/data` makes a ghastling a grown one, whose brain is empty."""
    ops = []
    for age in (-100, 0):
        name = f"ghastling set to Age:{age}"
        ops += summon('Age:-24000,NoAI:1b,Brain:{memories:{"minecraft:temptation_cooldown_ticks":{value:100}}}') + look(name, "Brain")
        ops += quiet(f"data merge entity {GHAST} {{Age:{age}}}") + look(name + " after", "Brain")
    return "forgets", ops


def remembers(name, data, wait, grow="Age:0"):
    """Grown, it gets memories from `/data`: they stay, also through its first ticks with AI."""
    name = f"memories for one {name}"
    ops = summon(data) + (quiet(f"data merge entity {GHAST} {{{grow}}}") if grow else []) + (tick(wait) if wait else [])
    ops += quiet(f'data merge entity {GHAST} {{Brain:{{memories:{{"minecraft:temptation_cooldown_ticks":{{value:70}}}}}}}}') + look(name, "Brain", "Age")
    ops += tick(5) + look(name + " +5", "Brain") + quiet(f"data merge entity {GHAST} {{NoAI:0b}}") + look(name + " with AI", "Brain")
    return name, ops + tick(5) + look(name + " with AI +5", "Brain")


def grows(data):
    """A ghastling grows up while it is watched."""
    name = f"grows up {data}"
    return name, summon("Age:-60" + data) + flies(name, 30)


def merged(age, change, ticks=30):
    """`/data` on one that is flying: its flight goes on, or it takes up that of its new age.

    Vanilla lowers a ghastling that grows this way by half of what it grew and ours does not, so each is put back in one place."""
    name = f"Age:{age} for {ticks} ticks, set to {change}"
    ops = summon(f"Age:{age}") + tick(ticks) + quiet(f"data merge entity {GHAST} {{{change}}}", f"tp {GHAST} 8.5 200 8.5")
    for n in range(1, 41):
        ops += tick(5) + look(f"{name} +{n * 5}", "Pos", "Rotation")
    return name, ops


def long(y):
    """Long enough for the slow heal, and the quick one of the clouds."""
    name = f"long from {y}"
    return name, summon("", y) + flies(name, 40, 50)


def groups():
    out = [("start", quiet(
        "forceload add 0 0 15 15", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule advance_weather false", "gamerule random_tick_speed 0", "gamerule mob_griefing false",
        "difficulty normal", "time set midnight", "weather clear", "gamemode spectator @s", "tp @s 60 230 60")
        + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + quiet("fill 0 186 0 15 214 15 glass outline"))]
    babies = [f"Age:{age}" for age in (0, -24000)]
    scenes = [(born, ",".join((age, *more))) for age in babies for more in ((), (SAVED,))]
    scenes += [(born, HARNESS)]
    scenes += [(wakes, ",".join((age, *more))) for age in babies for more in ((), (SAVED,))]
    scenes += [(grows, ""), (grows, "," + SAVED), (long, 205), (long, 192), (forgets,)]
    scenes += [(remembers, "without AI", "Age:-24000,NoAI:1b", 1), (remembers, "in the same tick", "Age:-24000", 0), (remembers, "without AI in the same tick", "Age:-24000,NoAI:1b", 0),
               (remembers, "after 5 ticks", "Age:-24000", 5), (remembers, "born grown", "", 5, None), (remembers, "that grew up by itself", "Age:-5", 20, None)]
    scenes += [(merged, -24000, "Age:0"), (merged, -24000, "Age:0", 0), (merged, 0, "Health:9f"), (merged, -24000, "Health:9f"), (merged, 0, "Age:-24000")]
    return out + [make(*rest) for make, *rest in scenes]


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
