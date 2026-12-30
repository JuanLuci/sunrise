#!/usr/bin/env python3
"""A neutral mob is angry at one player, not at whoever is nearest.

`NeutralMob` keeps the UUID of the player it is angry at, and its goals only take that player. Two real network players
join a dedicated server: the guest has made the mob angry, the host stands nearer to it. For each neutral mob:

- `lost`: the guest hits the mob, goes out of its range until it has no target, and comes back;
- `creative`: the same with the host in creative mode;
- `load`: the mob is given `angry_at` and `anger_end_time` as a saved world has them.

Whether each player was hurt and whom the mob is angry at afterwards are compared.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_golem_defense_guest_parity as pair, test_locator_bar_parity as net  # noqa: E402

HOST, GUEST = pair.A, pair.B
MOBS = {
    'wolf': '', 'polar_bear': '', 'enderman': '', 'zombified_piglin': ',equipment:{}', 'bee': '', 'iron_golem': ',PlayerCreated:0b',
}
PHASES = ['lost', 'creative', 'load']
Y = 100


def program():
    ops = []

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label, 'who': HOST})

    def stand(name, x, z, label):
        cmd(f'tp {name} {x} {Y} {z} 0 0', label)
        ops.append({'op': 'still', 'name': name})

    for text in ['gamerule log_admin_commands false', 'gamerule spawn_mobs false', 'gamerule advance_time false',
                 'gamerule natural_regeneration false', 'gamerule universal_anger false', 'difficulty normal', 'time set 18000',
                 'forceload add 0 0 111 31', f'fill 0 {Y - 1} 0 111 {Y - 1} 31 stone', f'fill 0 {Y} 0 111 {Y + 4} 31 air',
                 'scoreboard objectives add hurt minecraft.custom:minecraft.damage_taken',
                 f'effect give {HOST} resistance infinite 3 true', f'effect give {GUEST} resistance infinite 3 true']:
        cmd(text, 'setup')
    for kind, extra in MOBS.items():
        for phase in PHASES:
            key = f'{kind}.{phase}'
            # A tag of its own: the mob killed before is still there while it dies.
            tag = f'{kind}_{phase}'
            mob = f'@e[tag={tag},limit=1]'
            cmd('kill @e[type=!player]', key)
            cmd(f'gamemode {"creative" if phase == "creative" else "survival"} {HOST}', key)
            cmd(f'gamemode survival {GUEST}', key)
            stand(HOST, 100.5, 28.5, key)
            stand(GUEST, 20.5, 8.5, key)
            cmd(f'summon {kind} 14.5 {Y} 8.5 {{PersistenceRequired:1b,Tags:["{tag}"]{extra}}}', key)
            # A mob hit in the tick it appears never answers: `HurtByTargetGoal` compares the hit's age with 0.
            ops.append({'op': 'wait', 'ticks': 20})
            if phase == 'load':
                stand(HOST, 14.5, 12.5, key)
                cmd(f'data modify storage golem:proof load.angry_at set from entity {GUEST} UUID', key)
                cmd('data modify storage golem:proof load.anger_end_time set value 100000000L', key)
                for name in (HOST, GUEST):
                    cmd(f'scoreboard players set {name} hurt 0', key)
                cmd(f'data modify entity {mob} {{}} merge from storage golem:proof load', key)
            else:
                cmd(f'damage {mob} 1 minecraft:player_attack by {GUEST}', key)
                # Long enough for the mob to take its attacker as its target.
                ops.append({'op': 'wait', 'ticks': 20})
                stand(GUEST, 100.5, 4.5, key)
                # Longer than the 100 ticks it remembers who hit it, shorter than the anger.
                ops.append({'op': 'wait', 'ticks': 140})
                cmd(f'data modify storage golem:proof {key}.away set from entity {mob}', key)
                cmd(f'tp {mob} 14.5 {Y} 8.5', key)
                stand(HOST, 14.5, 12.5, key)
                stand(GUEST, 22.5, 8.5, key)
                for name in (HOST, GUEST):
                    cmd(f'scoreboard players set {name} hurt 0', key)
            ops.append({'op': 'wait', 'ticks': 100})
            cmd(f'data modify storage golem:proof {key}.after set from entity {mob}', key)
            for name in (HOST, GUEST):
                cmd(f'execute store result storage golem:proof {key}.hurt.{name} int 1 run scoreboard players get {name} hurt', key)
                cmd(f'effect give {name} instant_health 1 10 true', key)
    return ops


def facts(proof):
    out = {}
    for kind in MOBS:
        for phase in PHASES:
            p, key = proof[kind][phase], f'{kind}/{phase}'
            for name in (HOST, GUEST):
                out[f'{key}/{name} hurt'] = pair.value(p['hurt'][name]) > 0
            for when in ('away', 'after'):
                if when in p:
                    out[f'{key}/{when}/angry_at'] = p[when].get('angry_at')
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--side', choices=['java', 'native', 'both'], default='both')
    parser.add_argument('--binary', type=Path)
    args = parser.parse_args()
    net.PLAYERS = [HOST, GUEST]
    net.PROPERTIES['force-gamemode'] = 'false'
    _, build, java, native, client = net.sides('mob-anger-two-players-parity', args.binary.resolve() if args.binary else None)
    world = build / 'generate/world'
    if not world.exists():
        world = pair.generate(java, build)
    results = {}
    for side in ['java', 'native'] if args.side == 'both' else [args.side]:
        proof = pair.proof_of(side, java if side == 'java' else native, client, build, world, program())
        results[side] = facts(proof)
        (build / f'{side}-facts.json').write_text(json.dumps(results[side], indent=2, sort_keys=True) + '\n')
        print(side, len(results[side]), 'facts')
    if len(results) < 2:
        return 0
    different = [k for k, v in results['java'].items() if results['native'].get(k) != v]
    for k in different:
        print(f'{k}: vanilla {results["java"][k]}, Sunrise {results["native"].get(k)}')
    print(f'total {len(results["java"])}, different {len(different)}')
    return 1 if different else 0


if __name__ == '__main__':
    raise SystemExit(main())
