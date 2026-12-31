#!/usr/bin/env python3
"""A sleeping player gets up when hit or teleported: which hits, where they stand, and that the bed is free at once."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

HEAD = (8, 200, 8)
STEP = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
LOOK = ("data get entity @s Pos", "data get entity @s Rotation", "data get entity @s Health", "data get entity @s Dimension")


def run(label, *lines, **more):
    return [{"op": "cmd", "cmd": "/" + line, "label": label, **more} for line in lines]


def scene(label, lines, facing="north", before=(), after=(), look=LOOK, up=(), clear=True, bed=True, wait=0):
    """A player asleep in a new bed (or beside it), the lines, and what the bed and the player are right then."""
    low = (HEAD[0] - STEP[facing][0], HEAD[1], HEAD[2] - STEP[facing][1])
    head, foot = ("%d %d %d" % at for at in (HEAD, low))
    ops = run(label, f"setblock {head} air", f"setblock {foot} air")
    ops += run(label, "kill @e[type=!player]", "effect clear @s", *["clear @s"] * clear, record=False)
    ops += run(label, "execute in overworld run tp @s 10.5 200 9.5 180 0")
    # The dead stay for 20 ticks.
    ops += [{"op": "tick", "n": 60 if "nether" in str(lines) else 25}]
    ops += run(label, f"setblock {foot} red_bed[facing={facing},part=foot]", f"setblock {head} red_bed[facing={facing},part=head]", *before)
    if wait:
        ops += [{"op": "player_loop", "n": wait, "label": label, "expect_result": wait}]
    if bed:
        ops += [{"op": "use_block", "pos": list(low), "face": 1}]
    free = [f"execute in overworld if block {at} red_bed[occupied=false]" for at in (head, foot)]
    ops += run(label, *free) + list(up) + run(label, *lines, *free, *look)
    return ops + run(label, *after)


IN_BED = [f"execute in overworld if block {at} #beds[occupied=true]" for at in ("8 200 8", "8 200 9")]


def turns(label, n):
    return [{"op": "player_loop", "n": n, "label": label, "expect_result": n}] + run(label, *IN_BED, *LOOK)


def groups():
    out = [("start", run(
        "start", "forceload add -16 -16 31 31", "execute in the_nether run forceload add 0 0 15 15", "gamerule spawn_mobs false", "gamerule mob_drops false",
        "gamerule keep_inventory true", "gamerule show_advancement_messages false", "gamerule immediate_respawn true", "gamerule natural_health_regeneration false", "difficulty normal", "time set midnight",
        "gamerule advance_time false", "gamerule advance_weather false", "fill -4 199 -4 20 199 20 stone", "fill -4 200 -4 20 213 20 air",
        "execute in the_nether run fill 0 99 0 15 99 15 stone", "execute in the_nether run fill 0 100 0 15 104 15 air", "gamemode survival @s",
    ) + [{"op": "wait_chunks", "chunks": [[x, z] for x in range(-1, 2) for z in range(-1, 2)]}, {"op": "settle"}])]
    ops = []
    for facing in STEP:
        ops += scene(f"hit {facing}", ["damage @s 0.5"], facing)
    for kind in ("generic", "mob_attack", "in_fire", "magic", "fall", "drown", "out_of_world", "arrow", "explosion"):
        for amount in ("0", "0.5"):
            ops += scene(f"{kind} {amount}", [f"damage @s {amount} {kind}"])
    ops += scene("two hits", ["damage @s 0.5", "damage @s 0.7"])
    ops += scene("from a cow", ["damage @s 0.5 mob_attack by @e[tag=c,limit=1]"], before=["summon cow 12.5 200 8.5 {Tags:[c],NoAI:1b}"])
    out.append(("hits", ops))
    ops = []
    resist, fireproof = "effect give @s resistance 60 4 true", "effect give @s fire_resistance 60 0 true"
    totem = "item replace entity @s weapon.mainhand with totem_of_undying"
    armor = "item replace entity @s armor.chest with netherite_chestplate"
    for name, before, line in (
        ("resisted", resist, "damage @s 5"), ("resisted mob", resist, "damage @s 5 mob_attack"), ("fireproof fire", fireproof, "damage @s 5 in_fire"),
        ("fireproof hit", fireproof, "damage @s 0.5"), ("armor", armor, "damage @s 0.5 mob_attack"),
        ("absorbed", "effect give @s absorption 60 4 true", "damage @s 0.5"),
    ):
        ops += scene(name, [line], before=[before])
    for mode in ("creative", "adventure"):
        for kind in ("generic", "out_of_world"):
            ops += scene(f"{mode} {kind}", [f"damage @s 0.5 {kind}"], before=[f"gamemode {mode} @s"], after=["gamemode survival @s"])
    for level in ("peaceful", "easy", "hard"):
        ops += scene(level, ["damage @s 0.5 mob_attack"], before=[f"difficulty {level}"], after=["difficulty normal"])
    ops += scene("rule", ["damage @s 5 in_fire"], before=["gamerule fire_damage false"], after=["gamerule fire_damage true"])
    # A shield raised in bed, and what it meets once its owner stands beside the bed. Java never lowers this player's shield, so they keep it.
    shield = "item replace entity @s weapon.mainhand with shield[blocks_attacks={block_delay_seconds:0}]"
    for n, (facing, spot) in enumerate((("north", "8.5 200 3.5"), ("north", "8.5 200 13.5"), ("east", "14.5 200 9.0"), ("east", "14.5 200 8.0"), ("east", "14.5 200 10.5"))):
        ops += scene(f"shield {facing} {spot}", ["damage @s 0.5 mob_attack by @e[tag=c,limit=1]"], facing, look=LOOK + ("data get entity @s SelectedItem",),
                     before=[f"summon cow {spot} {{Tags:[c],NoAI:1b}}"] + ([] if n else [shield]), up=[{"op": "use_item", "sequence": n + 1, "yaw": -180.0, "pitch": 0.0}],
                     clear=not n)
    out.append(("held hits", ops + scene("totem", ["damage @s 100"], before=[totem])))
    ops = []
    for facing in STEP:
        for name, line in {
            "far": "tp @s 14.5 200 3.5", "turned": "tp @s 14.5 200 3.5 30 10", "up": "tp @s ~ ~3 ~", "mixed": "tp @s ~2 201 ~-1", "local": "tp @s ^ ^ ^2",
            "turn by": "tp @s 14.5 200 3.5 ~30 ~10", "all by": "tp @s ~1 ~1 ~1 ~15 ~-5", "facing": "tp @s 14.5 200 3.5 facing 8 200 8",
            "facing by": "tp @s ~ ~1 ~ facing 2 205 2", "to a cow": "tp @s @e[tag=c,limit=1]",
        }.items():
            ops += scene(f"{name} {facing}", [line], facing, before=["summon cow 12.5 200 12.5 {Tags:[c],NoAI:1b,Rotation:[70f,0f]}"])
    ops += scene("spread", ["spreadplayers 14.5 14.5 0 1 false @s"], look=LOOK[1:])
    ops += scene("nowhere", ["tp @s 14.5 99999999 3.5"])
    out.append(("teleports", ops))
    ops = []
    for name, line in {
        "far": "execute in the_nether run tp @s 8.5 100 8.5", "turned": "execute in the_nether run tp @s 8.5 100 8.5 30 10",
        "by": "execute in the_nether run tp @s 8.5 100 8.5 ~30 ~10",
    }.items():
        ops += scene(name, [line])
    out.append(("other dimension", ops))
    # What the sleeper's own tick finds: here the player ticks too, on both sides. They come back from the
    # other dimension first, and start in full health.
    ops = run("own tick", "execute in overworld run tp @s 10.5 200 9.5 180 0") + [{"op": "answer_teleport"}]
    ops += run("own tick", "effect give @s instant_health 1 9") + turns("own tick", 2)
    for name, lines in {
        "nothing": [], "no damage": ["damage @s 0"], "head broken": ["setblock 8 200 8 air"], "foot broken": ["setblock 8 200 9 air"],
        "bed mined": ["setblock 8 200 8 air destroy"], "bed under stone": ["fill 8 200 8 8 200 9 stone"],
        "another bed": ["setblock 8 200 8 blue_bed[facing=north,part=head,occupied=true]"],
    }.items():
        ops += scene(name, lines, after=IN_BED) + turns(name, 1) + turns(name, 4)
    out.append(("own tick", ops))
    # Each death is told, then the dead get their life back on the spot. Time passes for the player only in a loop.
    ops = run("dies", "gamerule immediate_respawn false")
    zombie = ["summon zombie 18.5 200 18.5 {Tags:[c],NoAI:1b}", "damage @s 1 mob_attack by @e[tag=c,limit=1]"]
    for name, before, wait, line in (
        ("dies", [], 0, "damage @s 100"), ("killed", [], 0, "kill @s"), ("killed after a zombie", zombie, 15, "kill @s"),
        ("killed long after a zombie", zombie, 310, "kill @s"), ("killed after a hit of their own", ["damage @s 1 player_attack by @s"], 15, "kill @s"),
    ):
        for bed in (True, False):
            label = name + " asleep" * bed
            ops += scene(label, [line], before=before, look=LOOK + ("data get entity @s LastDeathLocation",), bed=bed, wait=wait)
            ops += [{"op": "revive"}, {"op": "player_loop", "n": 110, "label": label, "expect_result": 110}]
    out.append(("death", ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
