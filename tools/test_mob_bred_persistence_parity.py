#!/usr/bin/env python3
"""Which babies are saved as persistent, and what follows from it.

Two parents of each kind breed, and a spawn egg is used on one parent. Then a bred ocelot far from the player is waited
for, and bred calves fill the creature cap: with them there no other animal spawns.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

TAME = 'Tame:1b,Owner:[I;1,2,3,4],'
# The parents, what they are summoned with and whether they stand in water.
PAIRS = [("cow", "cow", ""), ("sheep", "sheep", ""), ("pig", "pig", ""), ("chicken", "chicken", ""), ("rabbit", "rabbit", ""),
         ("mooshroom", "mooshroom", ""), ("bee", "bee", ""), ("fox", "fox", ""), ("ocelot", "ocelot", ""), ("goat", "goat", ""),
         ("armadillo", "armadillo", ""), ("camel", "camel", ""), ("strider", "strider", ""),
         ("wolf", "wolf", TAME), ("cat", "cat", TAME), ("horse", "horse", TAME), ("donkey", "horse", TAME), ("llama", "llama", TAME),
         ("trader_llama", "trader_llama", TAME), ("trader_llama", "llama", TAME), ("llama", "trader_llama", TAME),
         ("axolotl", "axolotl", ""), ("nautilus", "nautilus", TAME), ("hoglin", "hoglin", "IsImmuneToZombification:1b,")]
# The kinds that fill the creature cap in the biomes around.
LAND = ("cow", "sheep", "pig", "chicken", "horse", "donkey", "llama", "rabbit", "wolf", "fox", "goat", "mooshroom", "armadillo", "camel",
        "polar_bear", "panda", "parrot", "ocelot", "frog", "turtle")
WET = {"axolotl", "nautilus"}
EGGS = ("cow", "ocelot", "wolf", "llama", "trader_llama", "axolotl", "hoglin")
KILL = 'setblock 0 198 5 command_block{auto:1b,Command:"kill @e[type=!player]"}'


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def quiet(*lines):
    return run("setup", *lines, record=False)


def empty():
    return quiet(KILL) + tick(3) + quiet("setblock 0 198 5 air", 'kill @e[type=!player]') + tick(25) + quiet('kill @e[type=!player]') + tick(2)


def pen(wet):
    return quiet("fill 0 199 0 8 204 8 air strict", "fill 1 199 1 7 203 7 glass strict",
                 f"fill 2 200 2 6 202 6 {'water' if wet else 'air'} strict")


def groups():
    out = [("start", quiet(
        "forceload add 0 0", "gamerule spawn_mobs false", "gamerule advance_time false", "gamerule mob_griefing false", "time set noon",
        "difficulty normal", "gamemode creative @s", "attribute @s minecraft:entity_interaction_range base set 60", "tp @s 4.5 212 4.5",
        "gamemode spectator @s") + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])]
    for first, second, data in PAIRS:
        label = f"{first} and {second}"
        ops = empty() + pen(first in WET)
        for x, kind in ((3.5, first), (5.0, second)):
            ops += run(label, "summon %s %s 200 4.5 {Tags:[parent],PersistenceRequired:1b,InLove:600,%sAge:0}" % (kind, x, data))
        if first in ("wolf", "cat"):  # a tame one sits down when its owner is not there
            ops += quiet("execute as @e[tag=parent] run data modify entity @s Owner set from entity @p UUID")
        ops += tick(220)
        baby = "@e[tag=!parent,type=!experience_orb,type=!item,type=!player,limit=1]"
        if first == second:
            ops += run(label, f"data get entity {baby} PersistenceRequired")
        elif "trader_llama" in (first, second):  # the baby is of the kind of the parent whose goal ends first
            ops += run(label, "execute if entity @e[tag=!parent,type=llama,nbt={PersistenceRequired:1b}]",
                       "execute if entity @e[tag=!parent,type=trader_llama,nbt={PersistenceRequired:0b}]",
                       "execute if entity @e[tag=!parent,type=!experience_orb,type=!item,type=!player]")
        else:
            ops += run(label, f"data get entity {baby} PersistenceRequired")
        out.append((label, ops))
    for number, kind in enumerate(EGGS):
        label = f"egg on {kind}"
        ops = empty() + pen(kind in WET) + quiet("gamemode creative @s", "tp @s 4.5 205 4.5")
        extra = "IsImmuneToZombification:1b," if kind == "hoglin" else ""
        ops += run(label, "summon %s 4.5 200 4.5 {Tags:[parent],PersistenceRequired:1b,NoAI:1b,%sUUID:[I;9,0,0,%d]}" % (kind, extra, number))
        ops += quiet(f"item replace entity @s weapon.mainhand with {kind}_spawn_egg") + tick(2)
        ops += [{"op": "mob_interact", "uuid": f"00000009-0000-0000-0000-{number:012x}"}] + tick(2)
        baby = f"@e[tag=!parent,type={kind},limit=1]"
        ops += run(label, f"data get entity {baby} PersistenceRequired") + quiet("clear @s", "gamemode spectator @s")
        out.append((label, ops))
    label = "ocelot far away"
    ops = empty() + pen(False)
    for x in (3.5, 5.0):
        ops += run(label, "summon ocelot %s 200 4.5 {Tags:[parent],PersistenceRequired:1b,InLove:600}" % x)
    alive = "execute if entity @e[type=ocelot,tag=!parent]"
    # A spectator keeps nothing from despawning and lets nothing despawn.
    ops += tick(220) + run(label, alive) + quiet("forceload add 0 200", "tp @s 4.5 212 204.5") + tick(20)
    ops += quiet("setblock 4 210 204 barrier", "tp @s 4.5 211 204.5", "gamemode creative @s") + tick(1900) + run(label, alive)
    ops += tick(700) + run(label, alive) + quiet("gamemode spectator @s", "forceload remove 0 200", "tp @s 4.5 212 4.5") + tick(20)
    out.append((label, ops + [{"op": "settle"}]))
    out += [cap(True), cap(False)]
    return out


def cap(full):
    label = f"creature cap with calves {full}"
    ops = empty() + pen(False) + quiet("tp @s 4.5 100 4.5", "gamemode creative @s", "setblock 4 98 4 barrier") + tick(200) + [{"op": "settle"}]
    # Lit grass floors in the plains, far enough from the player, so that animals soon find a place.
    for x in (-48, 32):
        ops += quiet(f"forceload add {x} -32 {x + 31} 31")
        for y in range(112, 160, 8):
            ops += quiet(f"fillbiome {x} {y} -32 {x + 31} {y + 7} 31 plains")
        for y in range(112, 160, 4):
            ops += quiet(f"fill {x} {y} -32 {x + 31} {y} 31 grass_block strict", f"fill {x} {y + 3} -32 {x + 31} {y + 3} 31 light")
    ops += tick(100) + empty()
    if full:
        for i in range(24):
            ops += quiet("summon cow %s 200 %s {Tags:[parent],PersistenceRequired:1b,InLove:600}" % (2.5 + i % 5, 2.5 + i // 5))
        ops += tick(300)
        ops += run(label, "execute store result score calves n if entity @e[type=cow,tag=!parent]", record=False)
        ops += run(label, "execute if score calves n matches 11..") + quiet("tag @e[type=cow] add parent")
    # No monsters: a baby zombie may bring a chicken of its own, whatever the cap.
    ops += quiet("difficulty peaceful", "gamerule spawn_mobs true") + tick(9600) + quiet("gamerule spawn_mobs false", "difficulty normal")
    ops += quiet("scoreboard players set new n 0")
    for kind in LAND:
        ops += run(label, f"execute as @e[type={kind},tag=!parent] run data get entity @s Pos", record=False, trace=True)
        ops += quiet(f"execute if entity @e[type={kind},tag=!parent] run scoreboard players set new n 1")
    ops += run(label + ", new animals", "scoreboard players get new n")
    return label, quiet("scoreboard objectives add n dummy") + ops


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
