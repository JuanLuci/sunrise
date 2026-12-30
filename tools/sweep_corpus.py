"""Shared parts of the sweep harnesses: many small cases on one floor, each engine's blocks, entities, inventory,
sounds, particles and events compared after them.

A round holds up to 25 cells (3 blocks apart, x and z 1..13, floor at y 199) or 9 wide ones (for mobs), so a sweep
of a thousand blocks takes forty rounds. Every cell draws from its own seed (`sync_randoms`), so a difference in one
does not move the numbers of the next.
"""
import hashlib
import json
import struct
import uuid
from collections import Counter

from tools import lab
from tools import test_command_exec_parity as driver

# UUIDUtil.createOfflinePlayerUUID("Player")
_digest = bytearray(hashlib.md5(b'OfflinePlayer:Player').digest())
_digest[6] = _digest[6] & 0x0f | 0x30
_digest[8] = _digest[8] & 0x3f | 0x80
PLAYER = uuid.UUID(bytes=bytes(_digest))
CELLS = [(x, z) for z in range(1, 14, 3) for x in range(1, 14, 3)]
WIDE = [(x, z) for z in (2, 7, 12) for x in (2, 7, 12)]


def ints(value):
    return '[I;' + ','.join(str(n) for n in struct.unpack('>4i', value.bytes)) + ']'


def table(name):
    return json.loads((lab.RESOURCES / name).read_text(encoding='utf-8'))


def blocks(per_class=None):
    """Every block with a cell of its own, or up to `per_class` of each block class."""
    skip = {'air', 'cave_air', 'void_air', 'end_portal', 'end_gateway', 'nether_portal', 'moving_piston', 'structure_block',
            'jigsaw', 'test_block', 'test_instance_block'}
    classes = {}
    for row in table('block-behaviours.json')['blocks']:
        name = row['name'].removeprefix('minecraft:')
        if name not in skip and 'command_block' not in name:
            classes.setdefault(row['class'][0], []).append(name)
    out = []
    for names in classes.values():
        n = len(names) if per_class is None else min(per_class, len(names))
        out += [names[i * len(names) // n] for i in range(n)]
    return out


def mobs(skip=()):
    skip = {'player', 'ender_dragon', 'armor_stand', 'mannequin', 'wither', *skip}
    return [k.removeprefix('minecraft:') for k, v in table('entity-types.json').items()
            if 'attributes' in v and k.removeprefix('minecraft:') not in skip]


def quiet(*commands):
    return [{'op': 'cmd', 'cmd': c, 'record': False} for c in commands]


def shown(label, *commands):
    return [{'op': 'cmd', 'cmd': c, 'label': label} for c in commands]


def tick(n=1):
    return [{'op': 'tick', 'n': n}]


def sync(n):
    return [{'op': 'sync_randoms', 'uniquifier': 90_000 + 1000 * n, 'entity_id': 1_000_000 + 256 * n, 'level_seed': 777 + n}]


def dump(label, top=208, low=199):
    return [{'op': 'blocks', 'label': label, 'from': [0, low, 0], 'to': [15, top, 15]}]


def sent(label, record=True):
    return [{'op': 'sent', 'label': label, 'record': record}]


def entities(label, kinds='type=!player'):
    return shown(label, f'/execute as @e[{kinds},x=-8,y=150,z=-8,dx=32,dy=120,dz=32] run data get entity @s')


def kill():
    """Nothing alive is left: a dead body goes after twenty ticks, a cube of the smallest size leaves no others."""
    return quiet(
        '/clear @s', *[f'/execute as @e[type={kind}] run data merge entity @s {{Size:0}}' for kind in ('slime', 'magma_cube', 'sulfur_cube')],
        '/kill @e[type=!player]', '/kill @e[type=!player]') + tick(21) + quiet('/kill @e[type=!player]') + tick(1) + sent('', False)


def clear(floor='dirt', low=199):
    """An empty floor without neighbour updates, and nothing alive on it."""
    return quiet(f'/fill 0 {low} 0 15 209 15 air strict', f'/fill 0 {low} 0 15 199 15 {floor} strict') + kill()


def setup(mode='survival'):
    ops = quiet('/forceload add 0 0', '/gamerule spawn_mobs false', '/gamerule random_tick_speed 0', '/gamerule advance_time false',
                '/gamerule advance_weather false', '/gamerule spawn_wandering_traders false', '/gamerule spawn_patrols false',
                '/gamerule spawn_phantoms false', '/gamerule spawn_wardens false', '/gamerule show_advancement_messages false',
                '/gamerule send_command_feedback true', '/time set 6000', '/weather clear', '/difficulty normal', '/gamemode creative',
                '/setblock 8 210 8 barrier', '/tp @s 8.5 211 8.5 0 0')
    ops += [{'op': 'wait_chunks', 'chunks': [[0, 0]]}, {'op': 'settle'}] + tick(80) + [{'op': 'settle'}]
    ops += quiet('/effect give @s resistance infinite 4 true', '/effect give @s saturation infinite 4 true',
                 '/attribute @s minecraft:block_interaction_range base set 60',
                 '/attribute @s minecraft:entity_interaction_range base set 60',
                 f'/gamemode {mode}', '/advancement grant @s everything', '/recipe give @s *')
    return ops + tick(5) + quiet('/xp set @s 0 levels', '/xp set @s 0 points') + clear()


def rounds(cases, cells=CELLS):
    cases = list(cases)
    for start in range(0, len(cases), len(cells)):
        yield start // len(cells), [(start + i, cell, case) for i, (cell, case) in enumerate(zip(cells, cases[start:start + len(cells)]))]


# ---- the player's packets

def packet_op(data, window=None, queued=False):
    op = {'op': 'packet', 'hex': data.hex()}
    if window is not None:
        op['window'] = window
    if queued:
        op['queued'] = True
    return [op]


def click(slot, button=0, mode=0):
    """A click in the open window. Modes: 0 pick up, 1 quick move, 2 swap, 3 clone, 4 throw, 5 drag, 6 pick up all."""
    return packet_op(bytes([18, 0, 0]) + struct.pack('>hb', slot, button) + bytes([mode, 0, 0]), 1)


def button(number):
    return packet_op(bytes([17, 0, number]), 1)


def rename(text):
    data = text.encode()
    return packet_op(bytes([49, len(data)]) + data)


def respawn():
    return packet_op(bytes([12, 0]), queued=True)


def accept_teleport():
    return [{'op': 'packet', 'accept_teleport': True}]


def move(x, y, z, ground=False):
    """A step, and the end of the client's tick: a second step in one client tick is a kick."""
    return packet_op(bytes([30]) + struct.pack('>dddb', x, y, z, int(ground)), queued=True) + packet_op(bytes([13]), queued=True)


def use_on(x, y, z, face=1, off_hand=False):
    op = {'op': 'use_block', 'pos': [x, y, z], 'face': face}
    if off_hand:
        op['off_hand'] = True
    return [op]


def use_on_packet(pos, face, cursor=(0.5, 0.5, 0.5), hand=0, sequence=0):
    """The real use-item-on packet: the server's own reach, cursor and teleport checks run."""
    x, y, z = pos
    at = (x & 0x3FFFFFF) << 38 | (z & 0x3FFFFFF) << 12 | y & 0xFFF
    return packet_op(bytes([66, hand]) + struct.pack('>Q', at) + bytes([face]) + struct.pack('>fff', *cursor) + bytes([0, 0, sequence & 0x7F]))


def dig(action, pos=(0, 0, 0), face=1, sequence=0):
    """0 start, 2 abort, 3 stop, 4 drop all, 5 drop one, 6 release, 7 swap hands."""
    x, y, z = pos
    at = (x & 0x3FFFFFF) << 38 | (z & 0x3FFFFFF) << 12 | y & 0xFFF
    return packet_op(bytes([41, action]) + struct.pack('>Q', at) + bytes([face, sequence & 0x7F]))


def turn(yaw, pitch):
    return packet_op(bytes([32]) + struct.pack('>ffb', yaw, pitch, 1), queued=True)


def keys(forward=False, back=False, left=False, right=False, jump=False, sneak=False, sprint=False):
    return packet_op(bytes([43, forward | back << 1 | left << 2 | right << 3 | jump << 4 | sneak << 5 | sprint << 6]), queued=True)


def command(action, data=0):
    """0 stop sleeping, 1 start sprint, 2 stop sprint, 3 start ride jump, 4 stop, 5 open the mount's inventory, 6 start gliding."""
    return packet_op(bytes([42, 1, action, data]))


def stand(x, y, z, yaw=0.0, pitch=0.0):
    """The player teleported, its client having answered."""
    return quiet(f'/tp @s {x} {y} {z} {yaw} {pitch}') + accept_teleport() + tick(1) + turn(yaw, pitch) + tick(1)


def on(entity, off_hand=False):
    return [{'op': 'entity_interact', 'uuid': str(entity), **({'off_hand': True} if off_hand else {})}]


def window(label):
    return [{'op': 'window_state', 'label': label}]


def states():
    """Every block state as a command writes it, by block name."""
    found = {}
    for row in table('facts.json')['states']:
        name = row[4]['id'].removeprefix('minecraft:')
        props = ','.join(f'{k}={v}' for k, v in sorted(row[4].get('properties', {}).items()))
        found.setdefault(name, []).append(f'{name}[{props}]' if props else name)
    return found


# ---- comparison

def varint(data, at):
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7f) << shift
        shift += 7
        if byte < 0x80:
            return value, at


_names = {}


def names(registry):
    if registry not in _names:
        try:
            _names[registry] = {row['protocol_id']: key.removeprefix('minecraft:')
                                for key, row in table('registries.json')[registry]['entries'].items()}
        except (OSError, KeyError):
            _names[registry] = {}
    return _names[registry]


PACKETS = {2: 'animate', 5: 'block destruction', 17: 'container close', 25: 'damage event', 36: 'explode', 43: 'hurt animation', 60: 'open screen',
           69: 'combat kill', 79: 'remove effect', 124: 'system chat', 127: 'take item'}


def packet(text):
    """A sent packet in words, without what is drawn for the ears only (pitch, seed)."""
    data = bytes.fromhex(text)
    kind, at = data[0], 1
    if kind in (118, 119):
        sound, at = varint(data, at)
        if sound == 0:
            size, at = varint(data, at)
            name = data[at:at + size].decode()
            at += size
            at += 5 if data[at] else 1
        else:
            name = names('minecraft:sound_event').get(sound - 1, sound - 1)
        source, at = varint(data, at)
        if kind == 119:
            x, y, z, volume = struct.unpack_from('>iiif', data, at)
            return f'sound {name} source {source} at {x / 8} {y / 8} {z / 8} volume {volume:.4g}'
        entity, at = varint(data, at)
        return f'sound {name} source {source} on entity {entity} volume {struct.unpack_from(">f", data, at)[0]:.4g}'
    if kind == 47:
        event, pos, value = struct.unpack_from('>iqi', data, at)
        return f'level event {event} at {pos >> 38} {(pos << 52 & (1 << 64) - 1) >> 52} {(pos << 26 & (1 << 64) - 1) >> 38} data {value} global {data[-1]}'
    if kind == 34:
        return 'entity event %d %d' % struct.unpack_from('>ib', data, at)
    if kind == 7:
        pos = struct.unpack_from('>q', data, at)[0]
        return f'block event at {pos >> 38} {(pos << 26 & (1 << 64) - 1) >> 38} {data[at + 8:].hex()}'
    if kind == 19:
        return 'container data %d = %d' % struct.unpack_from('>hh', data, varint(data, at)[1])
    if kind == 105:
        progress, = struct.unpack_from('>f', data, at)
        level, at = varint(data, at + 4)
        return f'experience {progress:.4g} level {level} total {varint(data, at)[0]}'
    if kind == 106:
        health, = struct.unpack_from('>f', data, at)
        food, at = varint(data, at + 4)
        return f'health {health:.5g} food {food} saturation {struct.unpack_from(">f", data, at)[0]:.4g}'
    if kind in PACKETS:
        return PACKETS[kind] + ' ' + data[at:].hex()
    if kind == 48:
        particle, _ = varint(data, at)
        return f'particles {names("minecraft:particle_type").get(particle, particle)} {data[at:].hex()}'
    return text


def text_of(message):
    return ''.join(span[0] for span in message)


def normal(record):
    """What must match: packets and entity lists as multisets, the rest as it is."""
    if record['cmd'].startswith('#sent'):
        # Chat lines go to the command records; what is written over the hotbar (a last byte of 1) stays.
        return sorted(packet(p) for p in record['state'] if not (p.startswith('7c') and p.endswith('00')))
    if 'data get entity' in record['cmd']:
        rows = [driver.unordered_attributes({'cmd': '/data get entity x', 'messages': [m]})['messages'][0] for m in record['messages']]
        return [sorted(map(text_of, rows)), record['results'] if record['cmd'].startswith('/data') else len(rows)]
    if record['cmd'].startswith('#blocks'):
        return record['state']
    return [record.get('state'), driver.masked(record), record['results']]


def run(name, groups):
    labels = []
    listed = [(f'{name} {i}', ops) for i, ops in enumerate(groups)]

    def labelled(ops):
        labels.extend(op.get('label', '') for op in driver.records(ops))
        return ops

    driver.corpus_module.groups = lambda: listed
    driver.corpus_module.group_cleanup = lambda: []
    driver.corpus_module.TICK_PLAYER = True
    script_records = driver.records

    def records(ops):
        found = script_records(ops)
        if len(found) > len(labels):
            labels[:] = [op.get('label', '') for op in found]
        return found

    driver.records = records
    position = iter(range(1 << 60))

    def compare(v, r, comparison=None):
        label = labels[next(position)]
        a, b = normal(v), normal(r)
        if a == b:
            return None
        v['label'] = r['label'] = label
        v['normal'], r['normal'] = a, b
        return 'blocks' if v['cmd'].startswith('#blocks') else 'sent' if v['cmd'].startswith('#sent') else 'data'

    driver.compare = compare
    driver.main()


def differences(a, b):
    """The two normal forms' own parts, for reading a mismatch."""
    if isinstance(a, dict):
        keys = [k for k in {**a, **b} if a.get(k) != b.get(k)]
        return {k: a.get(k) for k in keys}, {k: b.get(k) for k in keys}
    if a and isinstance(a[0], str) or b and isinstance(b[0], str):
        x, y = Counter(a), Counter(b)
        return list((x - y).elements()), list((y - x).elements())
    return a, b
