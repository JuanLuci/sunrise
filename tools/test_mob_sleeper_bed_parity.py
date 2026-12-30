#!/usr/bin/env python3
"""A mob saved asleep (`sleeping_pos`) and its bed: when the bed is free again, and where the mob is then.

Any living entity can sleep, not only villagers. Hits, deaths, a broken bed, teleports and removals, on the tick the mob
is summoned and after it has lain there a while.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

KINDS = ("zombie", "villager", "cow", "wandering_trader", "skeleton", "cat", "fox", "iron_golem", "pig", "zombie_villager", "bat", "slime",
         "armor_stand", "mannequin")
ONE = "@e[tag=t,limit=1]"
HEAD, FOOT = "4 200 3", "4 200 4"


def run(label, *lines):
    return [{"op": "cmd", "cmd": "/" + line, "label": label} for line in lines]


def tick(n):
    return [{"op": "tick", "n": n}]


def look(label):
    ops = run(label, f"execute if block {HEAD} red_bed[occupied=true]", f"execute if block {FOOT} red_bed[occupied=true]",
              f"data get entity {ONE} sleeping_pos", f"data get entity {ONE} Pos", f"data get entity {ONE} Rotation", f"data get entity {ONE} Health")
    # The box tells the pose: a sleeper's is 0.2 high.
    return ops + run(label, "execute positioned 4 201 3 if entity @e[tag=t,dx=0,dy=0,dz=0]", "execute positioned 4 200 3 if entity @e[tag=t,dx=0,dy=0,dz=0]")


def bed(label, occupied="true"):
    return run(label, "kill @e[type=!player]") + tick(21) + run(
        label, "kill @e[type=!player]", "fill 0 200 0 9 203 9 air", f"setblock {FOOT} red_bed[facing=north,part=foot,occupied={occupied}]",
        f"setblock {HEAD} red_bed[facing=north,part=head,occupied={occupied}]")


def sleeper(label, kind, at="4.5 200.5625 3.5", pos="4,200,3", extra=""):
    more = 'Size:1,' if kind == "slime" else ""
    return run(label, "summon %s %s {Tags:[t],NoAI:1b,PersistenceRequired:1b,Rotation:[30f,10f],%ssleeping_pos:[I;%s]%s}" % (kind, at, more, pos, extra))


def groups():
    out = [("start", run(
        "start", "forceload add 0 0", "gamerule spawn_mobs false", "difficulty normal", "time set midnight", "gamerule mob_drops false",
        "gamerule advance_time false", "fill 0 199 0 15 199 15 stone", "fill 0 200 0 15 206 15 air", "gamemode spectator @s", "tp @s 40 230 40",
    ) + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}])]
    hits = {"kill": [f"kill {ONE}"], "damage 1": [f"damage {ONE} 1"], "damage 0": [f"damage {ONE} 0"], "damage 1000": [f"damage {ONE} 1000"],
            "poison": [f"effect give {ONE} instant_damage 1 0", f"effect give {ONE} instant_health 1 0"], "nothing": []}
    for kind in KINDS:
        ops = []
        for wait in (0, 1, 5):
            for name, lines in hits.items():
                label = f"{kind} +{wait} {name}"
                ops += bed(label) + sleeper(label, kind) + (tick(wait) if wait else []) + look(label)
                ops += run(label, *lines) + look(label) + tick(1) + look(label + " +1") + tick(20) + look(label + " +21")
        out.append((f"hits {kind}", ops))
    for kind in ("zombie", "villager", "cow"):
        ops = []
        others = {
            "tp near": [f"tp {ONE} 7.5 200 7.5"], "tp self": [f"tp {ONE} ~ ~1 ~"], "tp other world": [f"execute in the_nether run tp {ONE} 0 100 0"],
            "bed broken": [f"setblock {HEAD} air"], "foot broken": [f"setblock {FOOT} air"], "bed replaced": [f"setblock {HEAD} blue_bed[facing=east,part=head,occupied=true]"],
            "bed destroyed": [f"setblock {HEAD} air destroy"], "gone from data": [f"data remove entity {ONE} sleeping_pos"],
            "other bed in data": [f"data merge entity {ONE} {{sleeping_pos:[I;4,200,4]}}"], "no bed in data": [f"data merge entity {ONE} {{sleeping_pos:[I;8,200,8]}}"],
            "rides": ["summon minecart 7.5 200 7.5 {Tags:[c]}", f"ride {ONE} mount @e[tag=c,limit=1]"],
            "safe": [f"data merge entity {ONE} {{Invulnerable:1b}}", f"damage {ONE} 1", f"kill {ONE}"],
            "fire": [f"data merge entity {ONE} {{Fire:100s}}"], "fire damage resisted": [f"effect give {ONE} fire_resistance", f"damage {ONE} 1 minecraft:lava"],
            "twice": [f"damage {ONE} 1", f"setblock {HEAD} red_bed[facing=north,part=head,occupied=true]", f"damage {ONE} 1", f"kill {ONE}"],
            "by a mob": ["summon husk 6.5 200 6.5 {NoAI:1b,Tags:[h]}", f"damage {ONE} 1 minecraft:mob_attack by @e[tag=h,limit=1]"],
            "tnt": ["summon tnt 6.5 200 6.5 {fuse:1}"], "lava": ["setblock 4 201 3 lava"], "peaceful": ["difficulty peaceful"],
        }
        for name, lines in others.items():
            label = f"{kind} {name}"
            ops += bed(label) + sleeper(label, kind) + tick(2) + look(label) + run(label, *lines) + look(label + " done")
            ops += tick(1) + look(label + " +1") + tick(5) + look(label + " +6") + tick(20) + look(label + " +26") + run(label, "difficulty normal")
        out.append((f"others {kind}", ops))
        # Where it stands up, by what is around the bed, and a bed that is not there or not a head.
        ops = []
        around = {
            "yaw": [], "closed in": ["fill 3 200 2 5 200 5 stone keep"], "under a roof": ["fill 3 201 2 5 201 5 stone"],
            "one way out": ["fill 3 200 2 5 201 5 stone keep", "fill 3 200 4 3 201 4 air"], "hole": ["fill 3 199 2 5 199 2 air"],
        }
        for name, lines in around.items():
            for yaw in ("0f", "95f", "200f", "300f"):
                label = f"{kind} {name} {yaw}"
                ops += bed(label) + run(label, *lines) + sleeper(label, kind, extra="") + run(label, "data merge entity %s {Rotation:[%s,20f]}" % (ONE, yaw))
                ops += tick(2) + run(label, f"damage {ONE} 1") + look(label) + run(label, "fill 0 199 0 9 199 9 stone")
        for name, pos in (("foot", "4,200,4"), ("no bed", "7,200,7"), ("above", "4,201,3")):
            label = f"{kind} in {name}"
            for lines in ([f"kill {ONE}"], [f"damage {ONE} 1"], []):
                ops += bed(label) + sleeper(label, kind, pos=pos) + look(label) + run(label, *lines) + look(label) + tick(1) + look(label) + tick(4) + look(label)
        ops += bed("free bed", "false") + sleeper("free bed", kind) + look("free bed") + tick(3) + look("free bed") + run("free bed", f"kill {ONE}") + look("free bed")
        for name, block in (("stone", "stone"), ("carpet", "red_carpet")):
            ops += bed(name) + sleeper(name, kind) + run(name, f"setblock {HEAD} {block}", f"kill {ONE}") + look(name)
        for two in ("damage @e[tag=t,limit=1] 1", "kill @e[tag=t]"):
            ops += bed("two") + sleeper("two", kind) + sleeper("two", kind) + tick(1) + run("two", two) + look("two") + tick(2) + look("two")
        out.append((f"places {kind}", ops))
    # What a sleeper turns into keeps the bed, not the pose.
    ops = []
    bolt = [f"execute at {ONE} run summon lightning_bolt ~ ~ ~"]
    turns = {
        "villager by lightning": ("villager", "", bolt, 3), "pig by lightning": ("pig", "", bolt, 3), "mooshroom by lightning": ("mooshroom", "", bolt, 3),
        "piglin": ("piglin", ",TimeInOverworld:299", [], 6), "hoglin": ("hoglin", ",TimeInOverworld:299", [], 6),
        "zombie villager cured": ("zombie_villager", ",ConversionTime:3", [], 6),
        "villager killed by a zombie": ("villager", "", ["difficulty hard", "summon zombie 7.5 200 7.5 {NoAI:1b,Tags:[h]}", f"damage {ONE} 1000 minecraft:mob_attack by @e[tag=h,limit=1]"], 3),
    }
    for name, (kind, extra, lines, wait) in turns.items():
        for ai in ("0b", "1b"):
            for later in ([], [f"damage {ONE} 1"], [f"damage {ONE} 1000"], [f"setblock {HEAD} air"]):
                label = f"{name} NoAI {ai} {later}"
                ops += bed(label) + sleeper(label, kind, extra=extra) + run(label, f"data merge entity {ONE} {{NoAI:{ai}}}") + tick(1) + look(label)
                for line in lines:
                    ops += run(label, line)
                for _ in range(wait):
                    ops += tick(1) + run(label, f"execute if entity @e[tag=t,type={kind}]") + look(label)
                ops += run(label, *later) + look(label) + tick(1) + look(label) + run(label, "difficulty normal")
    # These two count only while the mob is in water or powder snow, so it is taken there, still asleep.
    for kind, block, wait in (("zombie", "water", 897), ("skeleton", "powder_snow", 437)):
        for later in (f"damage {ONE} 1", f"kill {ONE}"):
            label = f"{kind} in {block} {later}"
            ops += bed(label) + run(label, "fill 6 200 6 8 203 8 glass", f"fill 7 200 7 7 201 7 {block}")
            ops += sleeper(label, kind) + run(label, f"data merge entity {ONE} {{NoAI:0b}}") + tick(1) + run(label, f"tp {ONE} 7.5 200 7.5") + tick(wait)
            for _ in range(8):
                ops += tick(1) + run(label, f"execute if entity @e[tag=t,type={kind}]") + look(label)
            ops += run(label, later) + look(label)
    out.append(("conversions", ops))
    # A bed that is not there on the first tick, for a fox that is awake or asleep.
    ops = []
    for asleep in ("0b", "1b"):
        for pos in ("7,200,7", "4,200,3"):
            label = f"fox {asleep} {pos}"
            ops += bed(label) + sleeper(label, "fox", pos=pos, extra=f",Sleeping:{asleep}") + look(label)
            for _ in range(3):
                ops += tick(1) + look(label)
    out.append(("fox without a bed", ops))
    # The other beds and a bed across the border of a chunk that is not loaded.
    ops = []
    for block in ("straw_bed",):
        for line in (f"kill {ONE}", f"damage {ONE} 1", f"setblock {FOOT} air"):
            label = f"{block} {line}"
            ops += bed(label) + run(label, f"setblock {HEAD} air", f"setblock {FOOT} {block}[facing=north,part=foot,occupied=true]",
                                    f"setblock {HEAD} {block}[facing=north,part=head,occupied=true]") + sleeper(label, "zombie") + tick(2) + look(label)
            ops += run(label, line) + look(label) + run(label, f"execute if block {HEAD} air") + tick(2) + look(label) + run(label, f"execute if block {HEAD} air")
    out.append(("straw bed", ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
