#!/usr/bin/env python3
"""What gets a sleeping network player out of bed, tick by tick, on the vanilla and Sunrise dedicated servers.

A data pack notes the player and the bed right before and after each case and in the ticks that follow. The world's
owner has the same cases in test_player_sleeper_wakes_parity.py.
"""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import lab, test_locator_bar_parity as net  # noqa: E402

HOST, GUEST = "BedHost", "BedGuest"
HEAD, FOOT = "8 201 8", "8 201 9"
TICKS = 28
SHIELD = f"item replace entity {GUEST} weapon.mainhand with shield"
COW = "summon cow %s {Tags:[c],NoAI:1b}"
BITE = f"damage {GUEST} 3 mob_attack by @e[tag=c,limit=1]"
# Someone they fought before the case, who stands too far away to keep them from sleeping.
ZOMBIE = ["summon zombie 24.5 201 8.5 {Tags:[c],NoAI:1b}", BITE]
PLAYER = [f"damage {GUEST} 3 player_attack by {HOST}"]
# name, what is there before the click on the bed, what happens to the sleeper. An awake player does not click it.
CASES = [
    ("nothing", [], []),
    ("no damage", [], [f"damage {GUEST} 0 generic"]),
    ("fireproof fire", [f"effect give {GUEST} fire_resistance 60 0 true"], [f"damage {GUEST} 3 in_fire"]),
    ("hit", [], [f"damage {GUEST} 3 generic"]),
    ("hit by a cow", [COW % "12.5 201 8.5"], [BITE]),
    ("arrow", [], [f"damage {GUEST} 3 arrow"]),
    ("starve", [], [f"damage {GUEST} 1 starve"]),
    ("poison", [], [f"effect give {GUEST} poison 10 0"]),
    ("instant damage", [], [f"effect give {GUEST} instant_damage 1 0"]),
    ("resisted", [f"effect give {GUEST} resistance 60 4 true"], [f"damage {GUEST} 3 generic"]),
    ("shield side", [SHIELD, COW % "12.5 201 8.5"], [BITE]),
    ("shield other side", [SHIELD, COW % "4.5 201 8.5"], [BITE]),
    ("shield foot", [SHIELD, COW % "8.5 201 12.5"], [BITE]),
    ("tp", [], [f"tp {GUEST} 12.5 201 12.5"]),
    ("tp turned", [], [f"tp {GUEST} 12.5 201 12.5 30 10"]),
    ("tp facing", [], [f"tp {GUEST} 12.5 201 12.5 facing 8 201 8"]),
    ("tp to a cow", [COW % "12.5 201 12.5"], [f"tp {GUEST} @e[tag=c,limit=1]"]),
    # Water all around one dry column: vanilla draws the place again until it is dry, so only one can be drawn.
    ("spread", ["fill 12 199 12 16 199 16 stone", "fill 13 200 13 15 200 15 water", "setblock 14 200 14 stone"],
     [f"spreadplayers 14.5 14.5 0 1 false {GUEST}"]),
    ("head broken", [], [f"setblock {HEAD} air"]),
    ("foot broken", [], [f"setblock {FOOT} air"]),
    ("bed mined", [], [f"setblock {HEAD} air destroy"]),
    ("bed under stone", [], [f"fill {HEAD} {FOOT} stone"]),
    ("another bed", [], [f"setblock {HEAD} blue_bed[facing=north,part=head,occupied=true]"]),
    ("dies by a hit", [], [f"damage {GUEST} 100 generic"]),
    ("dies by a cow", [COW % "12.5 201 8.5"], [f"damage {GUEST} 100 mob_attack by @e[tag=c,limit=1]"]),
    ("dies by a command", [], [f"kill {GUEST}"]),
    ("dies by wither", [f"damage {GUEST} 19 generic"], [f"effect give {GUEST} wither 10 4"]),
    ("dies by a command awake", [], [f"kill {GUEST}"]),
    ("dies by a command after a zombie", ZOMBIE, [f"kill {GUEST}"]),
    ("dies by a command after a zombie, awake", ZOMBIE, [f"kill {GUEST}"]),
    ("dies by a command after a player", PLAYER, [f"kill {GUEST}"]),
    ("dies by a command after a player, awake", PLAYER, [f"kill {GUEST}"]),
    ("dies by a command long after a zombie", ZOMBIE, [f"kill {GUEST}"]),
    ("dies by a command long after a zombie, awake", ZOMBIE, [f"kill {GUEST}"]),
    ("dies by a command long after a player, awake", PLAYER, [f"kill {GUEST}"]),
    ("dies by a command below the world, awake", [], [f"tp {GUEST} 8.5 -200 8.5", f"kill {GUEST}"]),
    ("dies below the world after a zombie, awake", [ZOMBIE[0], BITE.replace(" 3 ", " 18 ")], [f"tp {GUEST} 8.5 -200 8.5"]),
    ("to the nether", [], [f"execute in the_nether run tp {GUEST} 8.5 100 8.5"]),
]
READ = ("Pos", "Rotation", "Health", "LastDeathLocation")


def functions():
    out = {
        "rec": ["execute if score on t matches 1.. run function t:snap",
                "execute if score on t matches 1.. run scoreboard players remove on t 1"],
        "snap": ["data modify storage t:s log append value {}"]
        + [f"data modify storage t:s log[-1].{k} set from entity {GUEST} {k}" for k in READ]
        + [f"execute in overworld store success storage t:s log[-1].{name} byte 1 run "
           f"execute if block {at} #beds[occupied=true]" for name, at in (("head_taken", HEAD), ("foot_taken", FOOT))]
        + [f"execute as {GUEST} at @s if dimension the_nether run data modify storage t:s log[-1].nether set value 1b",
           "execute store result storage t:s log[-1].items int 1 if entity @e[type=item]"],
    }
    for i, (_, before, act) in enumerate(CASES):
        out[f"clear{i}"] = [
            "kill @e[type=!player]", f"gamemode survival {GUEST}", f"clear {GUEST}", f"effect clear {GUEST}",
            f"effect give {GUEST} instant_health 1 9", f"execute in overworld run tp {GUEST} 10.5 201 9.5 180 0",
            "fill 13 200 13 15 200 15 stone",
            f"setblock {HEAD} air", f"setblock {FOOT} air"]
        out[f"bed{i}"] = [
            "kill @e[type=item]", f"effect clear {GUEST}", f"item replace entity {GUEST} inventory.0 with diamond 3",
            f"setblock {FOOT} red_bed[facing=north,part=foot]", f"setblock {HEAD} red_bed[facing=north,part=head]", *before]
        out[f"act{i}"] = ["data modify storage t:s log set value []", "function t:snap", *act, "function t:snap",
                          f"scoreboard players set on t {TICKS}"]
    return out


def install(world):
    pack = world / "datapacks/t"
    for name, lines in functions().items():
        path = pack / f"data/t/function/{name}.mcfunction"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tag = pack / "data/minecraft/tags/function/tick.json"
    tag.parent.mkdir(parents=True)
    tag.write_text('{"values":["t:rec"]}', encoding="utf-8")
    meta = {"pack": {"description": "t", "min_format": 80, "max_format": 999}}
    (pack / "pack.mcmeta").write_text(json.dumps(meta), encoding="utf-8")


def run(label, command, client_command, build, world, properties):
    directory = build / label
    port = net.server_dir(directory, world, properties=properties)
    install(directory / "world")
    server = net.Server(command, directory, label)
    wire = build / f"{label}.txt"
    wire.unlink(missing_ok=True)
    both = [HOST, GUEST]
    client = None
    with (build / f"{label}-client.log").open("w") as log:
        try:
            server.wait_for(r"Done \(")
            client = net.Client(client_command, port, wire, log)

            def cmd(text, step="setup"):
                client.tell(f"step {step}")
                client.tell(f"send-cmd {HOST} {text}")
                client.sync(both)

            client.tell("chat on")
            client.tell("flat-chat on")
            client.tell("teleport-bits on")
            for name in both:
                client.tell(f"join {name}")
                server.wait_for(rf"{name} joined the game", timeout=120)
                client.sync([name])
            for text in (
                "scoreboard objectives add t dummy", "gamerule spawn_mobs false", "gamerule natural_health_regeneration false",
                "gamerule show_advancement_messages false", "gamerule mob_drops false", "difficulty normal", "time set midnight",
                "gamerule advance_time false", "gamerule advance_weather false", "forceload add 0 0 31 31",
                "execute in the_nether run forceload add 0 0 15 15", "fill 0 200 0 31 200 31 stone", "fill 0 201 0 31 205 31 air",
                "execute in the_nether run fill 0 99 0 15 99 15 stone", "execute in the_nether run fill 0 100 0 15 104 15 air",
                f"gamemode creative {HOST}", f"tp {HOST} 25.5 201 25.5",
            ):
                cmd(text)
            client.wait(server, both, 60)
            for i, (name, _, _) in enumerate(CASES):
                cmd(f"function t:clear{i}")
                client.wait(server, both, 30)
                cmd(f"function t:bed{i}")
                # A fight is forgotten after 300 ticks.
                client.wait(server, both, 310 if "long" in name else 15 if "wither" in name or "after" in name else 3)
                if "awake" not in name:
                    client.tell(f"use-on {GUEST} {FOOT}")
                    client.wait(server, both, 3)
                if "shield" in name:
                    client.tell(f"use {GUEST} 180")
                    client.wait(server, both, 8)
                cmd(f"function t:act{i}", f"c{i}")
                client.wait(server, both, TICKS + 12)
                away = "dies" in name or "nether" in name
                if not away:
                    # This client never falls: left in the air where the bed was, it is kicked for flying.
                    cmd(f"tp {GUEST} 10.5 201 9.5")
                for k in range(TICKS + 2):
                    cmd(f"data get storage t:s log[{k}]", f"r{i}.{k}")
                if "dies" in name:
                    client.tell(f"respawn {GUEST}")
                if away:
                    # A player just placed takes no damage until their client has loaded.
                    client.wait(server, both, 80)
            client.end()
        finally:
            if client:
                client.kill()
            server.stop()
    if any("panicked" in str(line) for line in server.lines):
        raise AssertionError(f"{label}: the server panicked (see {directory})")
    return read(wire)


def read(wire):
    """Each case's rows: what the pack noted, by field, the first teleport the sleeper's client was sent, the one that
    gets them up, and last what the other player read, a death message included."""
    rows = {(i, TICKS + k): [] for i in range(len(CASES)) for k in (2, 3)}
    for line in wire.read_text(encoding="utf-8", errors="replace").splitlines():
        if m := re.match(rf"{GUEST} step=c(\d+) (teleport-bits .*)", line):
            if rows[int(m[1]), TICKS + 2]:
                continue
            rows[int(m[1]), TICKS + 2].append(m[2])
        if m := re.match(rf"{HOST} step=c(\d+) chat-flat (.*)", line):
            rows[int(m[1]), TICKS + 3].append("".join(span[0] for span in json.loads(m[2])))
        if (m := re.match(rf"{HOST} step=r(\d+)\.(\d+) chat-flat (.*)", line)) is None:
            continue
        text = "".join(span[0] for span in json.loads(m[3]))
        if "following contents: " not in text:
            continue
        text = text.split("following contents: ", 1)[1]
        row = {k: v for k in (*READ, "head_taken", "foot_taken", "nether", "items")
               if (v := value(text, k)) is not None}
        if CASES[int(m[1])][0] == "tp facing" and int(m[2]) > 1:
            # The client answers the teleport with the way it faced before: in which tick that arrives is the network's.
            row.pop("Rotation", None)
        if CASES[int(m[1])][0] == "to the nether" and int(m[2]) == 1:
            # Sunrise moves a network player, asleep or not, to another dimension once the command is over.
            row.pop("Pos", None), row.pop("nether", None)
        rows[int(m[1]), int(m[2])] = row
    return rows


def value(text, key):
    m = re.search(rf"\b{key}: (\[[^\]]*\]|\{{[^}}]*\}}|[^,}}]+)", text)
    # The order of a compound's keys is not vanilla's to keep.
    return m and (sorted(re.findall(r"\w+: (?:\[[^\]]*\]|[^,}]+)", m[1])) if m[1].startswith("{") else m[1])


def asleep(row):
    return row.get("head_taken") == "1b"


def compare(left, right, names=("vanilla", "sunrise"), limit=6):
    bad = 0
    for i, (name, _, _) in enumerate(CASES):
        rows = [(k, left.get((i, k)), right.get((i, k))) for k in range(TICKS + 4)]
        # Row 0 is the sleeper before anything happened: without it the case shows nothing.
        for side, first in zip(names, rows[0][1:]):
            if first is None or asleep(first) == ("awake" in name):
                raise AssertionError(f"{name}: {side}'s player did not start as the case says: {first}")
        if "dies" in name and not any(GUEST in text for text in rows[-1][1]):
            raise AssertionError(f"{name}: {names[0]} told nobody of the death: {rows[-1][1]}")
        wrong = [row for row in rows if row[1] is None or row[1] != row[2]]
        bad += len(wrong)
        print(f"{name}: {len(rows) - len(wrong)}/{len(rows)} rows match")
        for k, a, b in wrong[:limit]:
            print(f"  row {k}\n    {names[0]} {a}\n    {names[1]} {b}")
    return bad


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, help="use an already built Sunrise game instead of building it")
    parser.add_argument("--seed", type=int, default=12345, help="the world's seed")
    parser.add_argument("--vanilla-twice", action="store_true", help="compare vanilla with vanilla instead of Sunrise")
    args = parser.parse_args()
    net.PLAYERS = [HOST, GUEST]
    properties = {"level-seed": str(args.seed), "force-gamemode": "false"}
    lock, build, vanilla, sunrise, client = net.sides("guest-sleeper-wakes", args.binary and args.binary.resolve())
    world = net.generate_world(vanilla, build, properties=properties)
    names = ("vanilla", "vanilla-again" if args.vanilla_twice else "sunrise")
    left, right = (run(label, command, client, build, world, properties)
                   for label, command in zip(names, (vanilla, vanilla if args.vanilla_twice else sunrise)))
    kept, up = left[0, TICKS + 1], left[3, 1]
    if not asleep(kept) or asleep(up):
        raise AssertionError(f"vanilla's controls: the undisturbed sleeper {kept}, the one hit {up}")
    bad = compare(left, right, names)
    total = len(CASES) * (TICKS + 4)
    print(f"total: {total - bad}/{total} rows match (seed {args.seed}, {names[0]} and {names[1]})")
    if bad:
        return 1
    lab.write_json(build / "report.json", dict(schema=1, minecraft=lock["minecraft"]["version"], seed=args.seed,
                                               sides=names, rows=total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
