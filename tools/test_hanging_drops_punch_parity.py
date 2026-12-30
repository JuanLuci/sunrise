#!/usr/bin/env python3
"""What a named painting drops, a leash knot in a blast, a cushion under lightning and a punch on a fixed frame."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

ONE = "@e[tag=t,limit=1]"
# Only what drops here: the terrain below drops items of its own, each engine at its own time.
HERE = "type=item,x=-8,y=190,z=-8,dx=32,dy=40,dz=32"
ID, UUID = "UUID:[I;0,0,0,77]", "00000000-0000-0000-0000-00000000004d"
AT = "4.5 201.5 2.5"
APPLE = 'Item:{id:"minecraft:apple",count:1}'
NAMES = {"plain": "", "text": ',CustomName:"Bob"', "styled": ',CustomName:{text:"Bob",color:"red",bold:true}',
         "empty": ',CustomName:""', "translated": ',CustomName:{translate:"block.minecraft.stone"}'}


def run(label, *lines):
    return [{"op": "cmd", "cmd": "/" + line, "label": label} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def look(label):
    """What is left of it and what dropped."""
    return run(label, "execute if entity @e[tag=t]", f"data get entity {ONE} Item", f"execute if entity @e[{HERE}]",
               f"execute as @e[{HERE},sort=nearest] run data get entity @s Item")


def clear(label):
    return run(label, f"kill @e[{HERE}]", "kill @e[tag=t]")


def groups():
    out = [("start", run(
        "start", "forceload add 0 0", "gamerule spawn_mobs false", "difficulty easy", "time set noon",
        "gamerule fire_spread_radius_around_player 0", "fill 0 199 0 15 199 15 obsidian", "fill 0 200 0 15 206 15 air",
        "fill 0 200 1 15 203 1 obsidian", "setblock 7 200 3 oak_fence", "gamemode survival @s", "tp @s 4.5 200 4.8 180 0",
    ) + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])]
    # A named painting, however it comes down.
    ops = []
    for name, data in NAMES.items():
        painting = f'summon painting {AT} {{facing:0b,Tags:[t],{ID},variant:"minecraft:kebab"{data}}}'
        label = f"painting {name}"
        ops += clear(label) + run(label, painting, f"damage {ONE} 1") + look(label)
        ops += clear(label) + run(label, painting, "setblock 4 201 1 air") + tick(110) + look(label)
        ops += run(label, "setblock 4 201 1 obsidian")
        for mode in ("survival", "creative"):
            ops += clear(label) + run(f"{label} {mode}", f"gamemode {mode} @s", painting)
            ops += [{"op": "entity_attack", "uuid": UUID}] + look(f"{label} {mode}") + run(label, "gamemode survival @s")
        ops += clear(label) + run(label, "gamerule entity_drops false", painting, f"damage {ONE} 1") + look(label)
        ops += run(label, "gamerule entity_drops true")
    out.append(("named painting", ops))
    # A knot in a blast: near, far, invulnerable, with a lead, from water, and by a mob.
    ops = []
    for label, data, blast in (("near", "", "tnt 7.5 200 6.5 {fuse:1}"), ("edge", "", "tnt 7.5 200 10.5 {fuse:1}"),
                               ("far", "", "tnt 7.5 200 13.5 {fuse:1}"), ("invulnerable", ",Invulnerable:1b", "tnt 7.5 200 6.5 {fuse:1}"),
                               ("creeper", "", "creeper 7.5 200 6.5 {ignited:1b,Fuse:1s,NoAI:1b,Tags:[boom]}")):
        for rule in ("true", "false"):
            text = f"knot {label} {rule}"
            ops += clear(text) + run(text, f"gamerule mob_griefing {rule}", "setblock 7 200 3 oak_fence",
                                     f"summon leash_knot 7 200 3 {{Tags:[t]{data}}}", "summon " + blast) + tick(5) + look(text)
            ops += run(text, "kill @e[tag=boom]", "gamerule mob_griefing true")
    text = "knot with a lead"
    ops += clear(text) + run(text, "setblock 7 200 3 obsidian", "setblock 7 200 3 oak_fence",
                             "summon pig 9.5 200 4.5 {Tags:[led],NoAI:1b,Invulnerable:1b,leash:[I;7,200,3]}") + tick(3)
    ops += run(text, "execute if entity @e[type=leash_knot]", "summon tnt 7.5 200 6.5 {fuse:1}") + tick(5)
    ops += run(text, "execute if entity @e[type=leash_knot]", "data get entity @e[tag=led,limit=1] leash") + look(text)
    ops += run(text, "kill @e[tag=led]", "kill @e[type=leash_knot]")
    out.append(("knot in a blast", ops))
    # A cushion under a bolt: its item outlives the fire for 20 ticks.
    for name, data in (("plain", ""), ("named", ',CustomName:"Seat"')):
        ops = []
        for wait in (3, 10, 18, 22, 26, 40):
            text = f"cushion {name} {wait}"
            ops += clear(text) + run(text, "fill 0 200 2 15 203 15 air", f"summon cushion 4.5 200 8.5 {{Tags:[t]{data}}}",
                                     "summon lightning_bolt 4.5 200 8.5") + tick(wait) + look(text)
            ops += run(text, f"data get entity @e[{HERE},limit=1] Health")
        out.append((f"cushion {name}", ops))
    # A punch on a frame, fixed or not, in each mode; twice.
    ops = []
    for kind in ("item_frame", "glow_item_frame"):
        for state, data in (("full", APPLE + ",Fixed:0b"), ("fixed full", APPLE + ",Fixed:1b"), ("fixed empty", "Fixed:1b"),
                            ("fixed safe", APPLE + ",Fixed:1b,Invulnerable:1b")):
            for mode in ("survival", "creative", "adventure"):
                text = f"{mode} {kind} {state}"
                ops += clear(text) + run(text, f"gamemode {mode} @s", f"summon {kind} {AT} {{Facing:3b,Tags:[t],{ID},{data}}}")
                ops += [{"op": "entity_attack", "uuid": UUID}] + look(text) + run(text, "gamemode survival @s")
    out.append(("punched frame", ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
