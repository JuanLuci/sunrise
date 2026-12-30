#!/usr/bin/env python3
"""A sleeping player gets up when hit or teleported: which hits, where they stand, and that the bed is free at once."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

HEAD = (8, 200, 8)
STEP = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
LOOK = ("data get entity @s Pos", "data get entity @s Rotation", "data get entity @s Health", "data get entity @s sleeping_pos", "data get entity @s Dimension")


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def scene(label, lines, facing="north", before=(), after=()):
    """A player asleep in a new bed, the lines, and what the bed and the player are right then."""
    low = (HEAD[0] - STEP[facing][0], HEAD[1], HEAD[2] - STEP[facing][1])
    head, foot = ("%d %d %d" % at for at in (HEAD, low))
    ops = run(label, f"setblock {head} air", f"setblock {foot} air")
    ops += run(label, "kill @e[type=!player]", "effect clear @s", "clear @s", "effect give @s instant_health 1 10", record=False)
    ops += run(label, "execute in overworld run tp @s 10.5 200 9.5 180 20")
    # The client answers the teleport before it can click.
    ops += [{"op": "tick", "n": 25}]
    ops += run(label, f"setblock {foot} red_bed[facing={facing},part=foot]", f"setblock {head} red_bed[facing={facing},part=head]", *before)
    ops += [{"op": "use_block", "pos": list(low), "face": 1}]
    free = [f"execute in overworld if block {at} red_bed[occupied=false]" for at in (head, foot)]
    ops += run(label, *free, "data get entity @s sleeping_pos", *lines, *free, *LOOK)
    return ops + run(label, *after)


def groups():
    out = [("start", run(
        "start", "forceload add -16 -16 31 31", "execute in the_nether run forceload add 0 0 15 15", "gamerule spawn_mobs false", "gamerule mob_drops false",
        "gamerule keep_inventory true", "gamerule immediate_respawn true", "gamerule natural_health_regeneration false", "difficulty normal", "time set midnight",
        "gamerule advance_time false", "gamerule advance_weather false", "fill -4 199 -4 20 199 20 stone", "fill -4 200 -4 20 213 20 air",
        "execute in the_nether run fill 0 99 0 15 99 15 stone", "execute in the_nether run fill 0 100 0 15 104 15 air", "gamemode survival @s",
    ) + [{"op": "wait_chunks", "chunks": [[x, z] for x in range(-1, 2) for z in range(-1, 2)]}, {"op": "settle"}])]
    ops = []
    for facing in STEP:
        ops += scene(f"hit {facing}", ["damage @s 2"], facing)
    for kind in ("generic", "mob_attack", "in_fire", "magic", "fall", "drown", "out_of_world", "arrow", "explosion"):
        for amount in ("0", "0.5"):
            ops += scene(f"{kind} {amount}", [f"damage @s {amount} {kind}"])
    ops += scene("two hits", ["damage @s 2", "damage @s 2"])
    ops += scene("from a cow", ["damage @s 3 mob_attack by @e[tag=c,limit=1]"], before=["summon cow 12.5 200 8.5 {Tags:[c],NoAI:1b}"])
    out.append(("hits", ops))
    ops = []
    resist, fireproof = "effect give @s resistance 60 4 true", "effect give @s fire_resistance 60 0 true"
    totem = "item replace entity @s weapon.mainhand with totem_of_undying"
    armor = "item replace entity @s armor.chest with netherite_chestplate"
    for name, before, line in (
        ("resisted", resist, "damage @s 5"), ("resisted mob", resist, "damage @s 5 mob_attack"), ("fireproof fire", fireproof, "damage @s 5 in_fire"),
        ("fireproof hit", fireproof, "damage @s 5"), ("totem", totem, "damage @s 100"), ("armor", armor, "damage @s 5 mob_attack"),
        ("effect magic", "time set midnight", "effect give @s instant_damage 1 0"), ("absorbed", "effect give @s absorption 60 4 true", "damage @s 3"),
    ):
        ops += scene(name, [line], before=[before])
    for mode in ("creative", "adventure"):
        for kind in ("generic", "out_of_world"):
            ops += scene(f"{mode} {kind}", [f"damage @s 3 {kind}"], before=[f"gamemode {mode} @s"], after=["gamemode survival @s"])
    for level in ("peaceful", "easy", "hard"):
        ops += scene(level, ["damage @s 5 mob_attack"], before=[f"difficulty {level}"], after=["difficulty normal"])
    ops += scene("rule", ["damage @s 5 in_fire"], before=["gamerule fire_damage false"], after=["gamerule fire_damage true"])
    ops += scene("explosion", ["execute at @s run summon creeper ~3 ~ ~ {Fuse:0s,ignited:1b,ExplosionRadius:1b}"])
    out.append(("held hits", ops))
    ops = []
    for facing in STEP:
        for name, line in {
            "far": "tp @s 14.5 200 3.5", "turned": "tp @s 14.5 200 3.5 30 10", "up": "tp @s ~ ~3 ~", "mixed": "tp @s ~2 201 ~-1", "local": "tp @s ^ ^ ^2",
            "turn by": "tp @s 14.5 200 3.5 ~30 ~10", "all by": "tp @s ~1 ~1 ~1 ~15 ~-5", "facing": "tp @s 14.5 200 3.5 facing 8 200 8",
            "facing by": "tp @s ~ ~1 ~ facing 2 205 2", "to a cow": "tp @s @e[tag=c,limit=1]", "spread": "spreadplayers 14.5 14.5 0 1 false @s",
        }.items():
            ops += scene(f"{name} {facing}", [line], facing, before=["summon cow 12.5 200 12.5 {Tags:[c],NoAI:1b,Rotation:[70f,0f]}"])
    ops += scene("nowhere", ["tp @s 14.5 99999999 3.5"])
    out.append(("teleports", ops))
    ops = []
    for name, line in {
        "far": "execute in the_nether run tp @s 8.5 100 8.5", "turned": "execute in the_nether run tp @s 8.5 100 8.5 30 10",
        "by": "execute in the_nether run tp @s 8.5 100 8.5 ~30 ~10",
    }.items():
        ops += scene(name, [line])
    out.append(("other dimension", ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
