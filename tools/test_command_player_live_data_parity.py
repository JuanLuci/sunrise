#!/usr/bin/env python3
"""What `/data get entity` and nbt selectors read of a player that glides, is hurt, sleeps, freezes, starves, dies or comes back.

The player takes the real START_FALL_FLYING packet and the real click on a bed, and ticks as a connected player does.
`OnGround` and `Motion` follow the movement packets of a client, which neither side has here, so they are left out.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402

FIELDS = ("FallFlying", "HurtTime", "DeathTime", "SleepTimer", "Health", "TicksFrozen", "foodExhaustionLevel",
          "foodTickTimer", "fall_distance", "Fire", "Air")
GLIDE = {"op": "player_command", "action": "start_fall_flying", "data": 0}


def run(label, *lines):
    return [{"op": "cmd", "cmd": "/" + line, "label": label} for line in lines]


def loop(label, n, dead=False):
    return [{"op": "player_loop", "n": n, "label": label, "dead": dead}]


def look(label):
    return run(label, *(f"data get entity @s {field}" for field in FIELDS), "execute if entity @s[nbt={FallFlying:1b}]",
               "execute if entity @s[nbt={HurtTime:10s}]", "execute store result score @s d run data get entity @s SleepTimer", "scoreboard players get @s d")


def steps(label, *waits, dead=False):
    ops = look(label)
    for wait in waits:
        ops += loop(f"{label} +{wait}", wait, dead) + look(f"{label} +{wait}")
    return ops


def calm(label):
    return run(label, "gamemode creative @s", "effect clear @s", "item replace entity @s armor.chest with air", "fill 0 200 0 15 240 15 air",
               "tp @s 4.5 200 4.5 0 0") + loop(label, 25) + run(label, "gamemode survival @s")


def groups():
    out = [("start", run(
        "start", "forceload add 0 0", "gamerule spawn_mobs false", "gamerule natural_health_regeneration false", "difficulty normal", "time set midnight",
        "gamerule advance_time false", "scoreboard objectives add d dummy", "gamerule keep_inventory true", "fill 0 199 0 15 199 15 stone", "fill 0 200 0 15 240 15 air",
    ) + [{"op": "wait_chunks", "chunks": [[0, 0]]}, {"op": "settle"}] + calm("start") + steps("still", 1, 5))]
    high = run("high", "tp @s 4.5 230 4.5 0 0") + loop("high", 3)
    wear = run("wear", "item replace entity @s armor.chest with elytra")
    ops = calm("no elytra") + high + [GLIDE] + steps("no elytra", 1)
    ops += calm("glide") + wear + high + [GLIDE] + steps("glide", 1, 1, 10)
    ops += run("glide hurt", "damage @s 1") + steps("glide hurt", 1, 5) + run("no more elytra", "item replace entity @s armor.chest with air") + steps("no more elytra", 1, 1)
    ops += calm("creative") + wear + run("creative", "gamemode creative @s") + high + [GLIDE] + steps("creative", 1, 3)
    ops += calm("levitates") + wear + high + run("levitates", "effect give @s levitation 10") + [GLIDE] + steps("levitates", 1, 3)
    ops += calm("ends by levitation") + wear + high + [GLIDE] + look("ends") + run("ends", "effect give @s levitation 10") + steps("ends", 1, 3)
    ops += calm("spectator") + wear + high + [GLIDE] + run("spectator", "gamemode spectator @s") + steps("spectator", 1, 3)
    ops += calm("worn out") + run("worn out", "item replace entity @s armor.chest with elytra[damage=431]") + high + [GLIDE] + steps("worn out", 1)
    ops += calm("rides") + wear + run("rides", "summon minecart 4.5 200 6.5 {Tags:[c]}") + high + [GLIDE] + look("rides")
    ops += run("rides", "ride @s mount @e[tag=c,limit=1]") + steps("rides", 1, 3) + run("rides", "ride @s dismount", "kill @e[tag=c]")
    out.append(("glide", ops))
    ops = calm("hurt")
    for name, line in (("damage", "damage @s 1"), ("no damage", "damage @s 0"), ("mob", "damage @s 2 minecraft:mob_attack at 1 200 4.5"),
                       ("fall", "damage @s 1 minecraft:fall"), ("magic", "effect give @s instant_damage")):
        ops += run(name, line) + steps(name, 1, 4, 5, 1, 12)
    ops += run("twice", "damage @s 1") + loop("twice", 5) + run("twice", "damage @s 2") + steps("twice", 1, 9, 12)
    ops += run("creative", "gamemode creative @s", "damage @s 1") + steps("creative", 1) + run("creative", "damage @s 1 minecraft:out_of_world") + steps("creative", 1)
    ops += run("resists", "gamemode survival @s") + loop("resists", 25) + run("resists", "effect give @s resistance 10 4", "damage @s 1") + steps("resists", 1)
    ops += run("fire", "effect clear @s", "data get entity @s Fire", "setblock 4 200 4 fire") + steps("fire", 1, 5) + run("fire", "setblock 4 200 4 air", "effect give @s instant_health 1 4")
    ops += run("snow", "fill 4 200 4 4 202 4 powder_snow") + steps("snow", 1, 5, 20)
    out.append(("hurt", ops))
    ops = calm("starves") + run("starves", "effect give @s hunger 6 255") + steps("starves", 1, 40, 40, 40) + loop("starves", 40)
    ops += steps("starves", 1, 40, 40, 80) + run("starves", "effect give @s saturation 1 10", "effect give @s instant_health 1 4")
    out.append(("starves", ops + loop("starves", 5)))
    bed = run("bed", "setblock 4 200 7 red_bed[facing=south,part=foot]", "setblock 4 200 8 red_bed[facing=south,part=head]", "time set midnight")
    click = [{"op": "use_block", "pos": [4, 200, 7]}]
    ops = calm("sleep") + bed + click + steps("sleep", 1, 1, 5, 40)
    ops += run("woken", "damage @s 1") + steps("woken", 1, 5, 4, 1)
    ops += calm("long sleep") + bed + click + steps("long sleep", 99, 1, 1, 1, 10)
    ops += calm("bed gone") + bed + click + loop("bed gone", 20) + run("bed gone", "setblock 4 200 8 air") + steps("bed gone", 1, 9, 1)
    ops += calm("moved") + bed + click + loop("moved", 20) + run("moved", "tp @s 9.5 200 9.5") + steps("moved", 1, 12)
    ops += calm("day") + bed + run("day", "time set noon") + loop("day", 1) + click + steps("day", 1)
    out.append(("sleep", ops))
    ops = calm("dies") + wear + high + [GLIDE] + look("dies") + run("dies", "damage @s 1") + look("dies") + run("dies", "kill @s") + steps("dies", 1, 1, 8, 9, 1, 1, 5, dead=True)
    # The respawn packet of the death screen's button.
    ops += run("comes back", "spawnpoint @s 8 200 8") + [{"op": "respawn"}] + steps("comes back", 1, 1, 10, 60)
    ops += run("comes back", "damage @s 1") + steps("comes back", 1, 10) + run("comes back", "kill @s") + steps("comes back", 1, 5, dead=True)
    out.append(("dies", ops))
    return out


if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
