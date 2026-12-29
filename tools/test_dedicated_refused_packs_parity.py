#!/usr/bin/env python3
"""Which bad entries of a data pack keep a world from opening, in vanilla's dedicated server and in Sunrise's.

Each case is one small pack: a file that doesn't parse, an entry or a tag that names what no pack has, or a registry left
empty by a filter. Both servers open the same kind of world with it; the case matches when both open it or both refuse it,
and end with the same exit code.
"""
import argparse, concurrent.futures as cf, copy, json, os, re, shutil, socket, subprocess, sys, threading, time, zipfile
from pathlib import Path

PARITY_MANUAL = 'a proof run by hand: --kind java, then --kind sunrise --binary BIN --resources DIR, both with --work-dir DIR --server-jar JAR --game-jar JAR'  # not a harness: tools/parity.py leaves it out

REGISTRIES = ['dimension_type', 'worldgen/biome', 'chat_type', 'worldgen/carver', 'worldgen/feature', 'worldgen/placed_feature', 'worldgen/structure', 'worldgen/structure_set', 'worldgen/processor_list', 'worldgen/template_pool', 'worldgen/noise_settings', 'worldgen/noise', 'worldgen/density_function', 'worldgen/material_rule', 'worldgen/material_condition', 'worldgen/world_preset', 'worldgen/flat_level_generator_preset', 'trim_pattern', 'trim_material', 'trial_spawner', 'wolf_variant', 'wolf_sound_variant', 'pig_variant', 'pig_sound_variant', 'frog_variant', 'cat_variant', 'cat_sound_variant', 'cow_variant', 'cow_sound_variant', 'sulfur_cube_archetype', 'chicken_variant', 'chicken_sound_variant', 'zombie_nautilus_variant', 'painting_variant', 'damage_type', 'worldgen/multi_noise_biome_source_parameter_list', 'banner_pattern', 'enchantment', 'enchantment_provider', 'jukebox_song', 'instrument', 'test_environment', 'test_instance', 'dialog', 'world_clock', 'timeline', 'villager_trade', 'trade_set', 'decorated_pot_pattern', 'block_transformer', 'worldgen/block_state_provider', 'dimension', 'loot_table', 'predicate', 'context_float_provider', 'context_int_provider', 'item_modifier', 'slot_source', 'advancement', 'recipe']
NO = 'test:none'
SAMPLES = {
    'worldgen/carver': 'cave', 'worldgen/feature': 'blue_ice', 'worldgen/placed_feature': 'blue_ice', 'worldgen/structure': 'village_plains',
    'worldgen/structure_set': 'igloos', 'worldgen/processor_list': 'mossify_10_percent', 'worldgen/template_pool': 'empty',
    'worldgen/noise_settings': 'end', 'worldgen/noise': 'patch', 'worldgen/world_preset': 'normal',
    'worldgen/flat_level_generator_preset': 'the_void', 'worldgen/multi_noise_biome_source_parameter_list': 'nether',
    'worldgen/block_state_provider': 'cave_vines_body', 'worldgen/material_rule': 'bedrock_floor',
    'worldgen/material_condition': 'deep_under_floor', 'trial_spawner': 'trial_chamber/breeze/normal', 'sulfur_cube_archetype': 'bouncy',
    'decorated_pot_pattern': 'angler', 'block_transformer': 'axe',
    'timeline': 'day', 'villager_trade': 'armorer/1/emerald_iron_boots', 'trade_set': 'armorer/level_1'}


def cases(jar):
    game = zipfile.ZipFile(jar)

    def like(name, *edits):
        value = json.loads(game.read(f'data/minecraft/{name}.json'))
        for path, new in edits:
            at = value
            for step in path[:-1]:
                at = at[step]
            at[path[-1]] = new
        return value
    out = {}
    for r in REGISTRIES:
        out[f'{r}: true'] = {f'data/test/{r}/bad.json': True}
        out[f'{r}: cut'] = {f'data/test/{r}/bad.json': '{'}
        out[f'{r}: tag'] = {f'data/test/tags/{r}/named.json': {'values': [NO]}}
    for r in ('wolf_variant', 'enchantment', 'loot_table', 'recipe', 'item', 'block'):
        out[f'{r}: optional tag'] = {f'data/test/tags/{r}/named.json': {'values': [{'id': NO, 'required': False}]}}
        out[f'{r}: tag of a missing tag'] = {f'data/test/tags/{r}/named.json': {'values': [f'#{NO}']}}
        out[f'{r}: tag that is no tag'] = {f'data/test/tags/{r}/named.json': {'values': 3}}
    for r in ('item', 'block', 'entity_type', 'fluid', 'game_event', 'potion', 'point_of_interest_type'):
        out[f'{r}: tag'] = {f'data/test/tags/{r}/named.json': {'values': [NO]}}
    for r in [n for n in REGISTRIES if n.endswith('_variant')] + ['timeline', 'damage_type', 'instrument', 'dialog', 'villager_trade']:
        out[f'{r}: none left'] = {'filter': f'{r}/.*', 'tags': f'tags/{r}/.*'}

    # What a filter or a pack's own file takes from the game's definitions.
    for r in ('worldgen/structure', 'worldgen/biome', 'world_clock', 'recipe', 'dimension_type', 'worldgen/template_pool'):
        out[f'{r}: none left'] = {'filter': f'{r}/.*', 'tags': f'tags/{r}/.*'}
    out['timeline: no tags left'] = {'filter': 'none', 'tags': 'tags/timeline/.*'}
    out['enchantment: no tags left'] = {'filter': 'none', 'tags': 'tags/enchantment/.*'}
    out['item: no tags left'] = {'filter': 'none', 'tags': 'tags/item/.*'}
    out['painting_variant: no tags left'] = {'filter': 'none', 'tags': 'tags/painting_variant/.*'}
    out['timeline: own tag unbound'] = {'data/minecraft/tags/timeline/in_overworld.json': {'replace': True, 'values': [f'#{NO}']}}
    out['timeline: own tag emptied'] = {'data/minecraft/tags/timeline/in_overworld.json': {'replace': True, 'values': []}}
    out['item: own tag unbound'] = {'data/minecraft/tags/item/enchantable/mining_loot.json': {'values': [f'#{NO}']}}
    out['dimension: tag of a level'] = {'data/test/tags/dimension/named.json': {'values': ['minecraft:overworld']}}
    out['recipe: tag with a missing tag and entry'] = {'data/test/tags/recipe/named.json': {'values': [f'#{NO}', NO]}}
    out['wolf_variant: tag of a real one'] = {'data/test/tags/wolf_variant/named.json': {'values': ['minecraft:pale']}}
    for r in ('processor_list', 'density_function'):
        for name, value in (('list', []), ('number', 1.0), ('text', 'a'), ('object', {})):
            out[f'worldgen/{r}: {name}'] = {f'data/test/worldgen/{r}/bad.json': value}
    for r in ('worldgen/block_state_provider', 'context_int_provider', 'slot_source', 'predicate', 'item_modifier', 'world_clock',
              'worldgen/structure', 'villager_trade', 'trade_set'):
        for name, value in (('list', []), ('number', 1), ('text', 'a'), ('object', {})):
            out[f'{r}: {name}'] = {f'data/test/{r}/bad.json': value}

    # One of the game's own definitions of each kind, without one of its fields or of a type there isn't.
    for r, sample in SAMPLES.items():
        whole = like(f'{r}/{sample}')
        for key in whole if isinstance(whole, dict) else ():
            out[f'{r}: without {key}'] = {f'data/test/{r}/bad.json': {k: v for k, v in whole.items() if k != key}}
        if 'type' in whole:
            out[f'{r}: of no type'] = {f'data/test/{r}/bad.json': dict(whole, type=NO)}
    out['worldgen/density_function: name'] = {'data/test/worldgen/density_function/bad.json': 'minecraft:zero'}
    holds = {'type': 'minecraft:killed_by_player'}
    out['predicate: a full list'] = {'data/test/predicate/bad.json': [holds]}
    out['item_modifier: a full list'] = {'data/test/item_modifier/bad.json': [{'type': 'minecraft:furnace_smelt'}]}

    def ref(name, registry, value):
        out[f'{registry}: {name}'] = {f'data/test/{registry}/named.json': value}
    ref('feature', 'worldgen/placed_feature', {'feature': NO, 'placement': []})
    ref('feature tag', 'worldgen/biome', like('worldgen/biome/end_barrens', (['features'], [f'#{NO}'])))
    ref('feature', 'worldgen/biome', like('worldgen/biome/end_barrens', (['features'], [[NO]])))
    ref('carver', 'worldgen/biome', like('worldgen/biome/end_barrens', (['carvers'], [NO])))
    ref('carver tag', 'worldgen/biome', like('worldgen/biome/end_barrens', (['carvers'], f'#{NO}')))
    ref('biomes', 'worldgen/structure', like('worldgen/structure/igloo', (['biomes'], NO)))
    ref('biome tag', 'worldgen/structure', like('worldgen/structure/igloo', (['biomes'], f'#{NO}')))
    ref('start pool', 'worldgen/structure', like('worldgen/structure/village_plains', (['start_pool'], NO)))
    ref('no biomes', 'worldgen/structure', like('worldgen/structure/igloo', (['biomes'], [])))
    ref('structures', 'worldgen/flat_level_generator_preset', like('worldgen/flat_level_generator_preset/the_void', (['settings', 'structure_overrides'], f'#{NO}')))
    ref('settings', 'worldgen/world_preset', like('worldgen/world_preset/amplified', (['dimensions', 'minecraft:overworld', 'generator', 'settings'], NO)))
    ref('points', 'worldgen/world_preset', like('worldgen/world_preset/amplified', (['dimensions', 'minecraft:overworld', 'generator', 'biome_source', 'preset'], NO)))
    ref('type', 'dimension', {'type': NO, 'generator': {'type': 'minecraft:flat', 'settings': {'layers': [], 'biome': 'minecraft:plains'}}})
    ref('biome', 'dimension', {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:flat', 'settings': {'layers': [], 'biome': NO}}})
    ref('biomes', 'dimension', {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:noise', 'settings': 'minecraft:overworld', 'biome_source': {'type': 'minecraft:checkerboard', 'biomes': [NO], 'scale': 1}}})
    ref('structures', 'dimension', {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:flat', 'settings': {
        'layers': [], 'biome': 'minecraft:plains', 'structure_overrides': f'#{NO}'}}})
    ref('settings', 'dimension', {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:noise', 'settings': NO, 'biome_source': {'type': 'minecraft:fixed', 'biome': 'minecraft:plains'}}})
    ref('no generator', 'dimension', {'type': 'minecraft:overworld'})
    ref('biome', 'worldgen/world_preset', {'dimensions': {'minecraft:overworld': {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:flat', 'settings': {'layers': [], 'biome': NO}}}}})
    ref('recipe', 'advancement', {'criteria': {'a': {'trigger': 'minecraft:impossible'}}, 'rewards': {'recipes': [NO]}})
    ref('loot', 'advancement', {'criteria': {'a': {'trigger': 'minecraft:impossible'}}, 'rewards': {'loot': [NO]}})
    ref('right', 'dimension', {'type': 'minecraft:overworld', 'generator': {'type': 'minecraft:flat', 'settings': {'layers': [], 'biome': 'minecraft:plains'}}})
    ref('feature', 'worldgen/template_pool', {'fallback': 'minecraft:empty', 'elements': [{'weight': 1, 'element': {
        'element_type': 'minecraft:feature_pool_element', 'feature': NO, 'projection': 'rigid'}}]})
    ref('sound in place', 'jukebox_song', like('jukebox_song/5', (['sound_event'], {'sound_id': NO})))
    ref('wants', 'villager_trade', {'gives': {'id': 'minecraft:stick'}, 'wants': {'id': NO}})
    ref('primary', 'enchantment', like('enchantment/fortune', (['primary_items'], f'#{NO}')))
    ref('structure', 'worldgen/structure_set', like('worldgen/structure_set/igloos', (['structures', 0, 'structure'], NO)))
    ref('fallback', 'worldgen/template_pool', {'elements': [], 'fallback': NO})
    ref('processors', 'worldgen/template_pool', {'fallback': 'minecraft:empty', 'elements': [{'weight': 1, 'element': {
        'element_type': 'minecraft:single_pool_element', 'location': 'minecraft:empty', 'processors': NO, 'projection': 'rigid'}}]})
    ref('function', 'worldgen/density_function', {'type': 'minecraft:abs', 'input': NO})
    ref('biome', 'worldgen/flat_level_generator_preset', like('worldgen/flat_level_generator_preset/the_void', (['settings', 'biome'], NO)))
    ref('type', 'worldgen/world_preset', like('worldgen/world_preset/debug_all_block_states', (['dimensions', 'minecraft:overworld', 'type'], NO)))
    ref('clock', 'dimension_type', like('dimension_type/the_nether', (['default_clock'], NO)))
    ref('timelines', 'dimension_type', like('dimension_type/the_nether', (['timelines'], f'#{NO}')))
    ref('clock', 'timeline', like('timeline/early_game', (['clock'], NO)))
    ref('sound', 'jukebox_song', like('jukebox_song/5', (['sound_event'], NO)))
    ref('sound', 'instrument', like('instrument/call_goat_horn', (['sound_event'], NO)))
    ref('exclusive tag', 'enchantment', like('enchantment/fortune', (['exclusive_set'], f'#{NO}')))
    ref('exclusive', 'enchantment', like('enchantment/fortune', (['exclusive_set'], NO)))
    ref('item tag', 'enchantment', like('enchantment/fortune', (['supported_items'], f'#{NO}')))
    ref('item', 'enchantment', like('enchantment/fortune', (['supported_items'], NO)))
    ref('enchantment', 'enchantment_provider', like('enchantment_provider/pillager_spawn_crossbow', (['enchantment'], NO)))
    ref('trades tag', 'trade_set', like('trade_set/mason/level_1', (['trades'], f'#{NO}')))
    ref('trade', 'trade_set', like('trade_set/mason/level_1', (['trades'], NO)))
    ref('item', 'villager_trade', {'gives': {'id': NO}, 'wants': {'id': 'minecraft:emerald'}})
    ref('environment', 'test_instance', like('test_instance/always_pass', (['environment'], NO)))
    ref('environment of a list', 'test_environment', {'type': 'minecraft:all_of', 'definitions': [NO]})
    ref('dialog', 'dialog', {'type': 'minecraft:dialog_list', 'title': 'a', 'dialogs': NO})
    ref('dialog tag', 'dialog', {'type': 'minecraft:dialog_list', 'title': 'a', 'dialogs': f'#{NO}'})
    spawn = [{'priority': 0, 'condition': {'type': 'minecraft:biome', 'biomes': f'#{NO}'}}]
    ref('biome tag', 'wolf_variant', like('wolf_variant/pale', (['spawn_conditions'], spawn)))
    ref('biome', 'cat_variant', like('cat_variant/red', (['spawn_conditions'], [{'priority': 0, 'condition': {'type': 'minecraft:biome', 'biomes': NO}}])))
    ref('structure', 'cat_variant', like('cat_variant/red', (['spawn_conditions'], [{'priority': 0, 'condition': {'type': 'minecraft:structure', 'structures': NO}}])))
    pool = {'type': 'minecraft:chest', 'pools': [{'rolls': 1, 'entries': [{'type': 'minecraft:loot_table', 'value': NO}]}]}
    ref('table', 'loot_table', pool)
    ref('item', 'loot_table', {'pools': [{'rolls': 1, 'entries': [{'type': 'minecraft:item', 'name': NO}]}]})
    ref('item tag', 'loot_table', {'pools': [{'rolls': 1, 'entries': [{'type': 'minecraft:tag', 'name': NO, 'expand': False}]}]})
    ref('predicate', 'loot_table', {'pools': [{'rolls': 1, 'conditions': [{'type': 'minecraft:reference', 'name': NO}], 'entries': [{'type': 'minecraft:empty'}]}]})
    ref('modifier', 'loot_table', {'functions': [{'type': 'minecraft:reference', 'name': NO}]})
    ref('enchantment', 'loot_table', {'functions': [{'type': 'minecraft:set_enchantments', 'enchantments': {NO: 1}}]})
    ref('enchantment tag', 'loot_table', {'functions': [{'type': 'minecraft:enchant_randomly', 'options': f'#{NO}'}]})
    ref('predicate', 'predicate', {'type': 'minecraft:reference', 'name': NO})
    ref('modifier', 'item_modifier', {'type': 'minecraft:reference', 'name': NO})
    ref('item', 'recipe', {'type': 'minecraft:crafting_shapeless', 'ingredients': [NO], 'result': {'id': 'minecraft:stick'}})
    ref('item tag', 'recipe', {'type': 'minecraft:crafting_shapeless', 'ingredients': [f'#{NO}'], 'result': {'id': 'minecraft:stick'}})
    ref('result', 'recipe', {'type': 'minecraft:crafting_shapeless', 'ingredients': ['minecraft:stick'], 'result': {'id': NO}})
    ref('parent', 'advancement', {'parent': NO, 'criteria': {'a': {'trigger': 'minecraft:impossible'}}})
    ref('trigger', 'advancement', {'criteria': {'a': {'trigger': NO}}})
    # Worlds that open: every definition of the game again under a pack's own name, also with short ids, and one of each
    # type without each of its fields, which only the ones a codec needs may close.
    def short(value):
        if isinstance(value, dict):
            return {k: short(v) for k, v in value.items()}
        if isinstance(value, list):
            return [short(v) for v in value]
        return re.sub('^(#?)minecraft:', r'\1', value) if isinstance(value, str) else value
    for r in REGISTRIES:
        whole, types = {}, {}
        for name in sorted(game.namelist()):
            if name.startswith(f'data/minecraft/{r}/') and name.endswith('.json'):
                path, value = name[len(f'data/minecraft/{r}/'):], json.loads(game.read(name))
                whole[f'data/test/{r}/{path}'] = value
                types.setdefault(str(value.get('type')) if isinstance(value, dict) else '', value)
        if not whole:
            continue
        out[f'{r}: all again'] = whole
        out[f'{r}: all again, short'] = {name: short(value) for name, value in whole.items()}
        for kind, value in types.items():
            for key in value if isinstance(value, dict) and f'{r}: without {key}' not in out else ():
                out[f'{r}: {kind} without {key}'] = {f'data/test/{r}/bad.json': {k: v for k, v in value.items() if k != key}}
    for name, value in (('id', {'id': 'minecraft:stone'}), ('Name', {'Name': 'minecraft:stone'}), ('text of a block', 'minecraft:stone'),
                        ('short text', 'stone'), ('no block', {'id': NO}), ('id and type', {'id': 'stone', 'type': NO}),
                        ('properties', {'id': 'minecraft:oak_log', 'properties': {'axis': 'x'}}), ('text of no block', NO)):
        ref(name, 'worldgen/block_state_provider', value)
    none = {'type': NO, 'settings': NO, 'preset': NO, 'biomes': NO, 'biome_source': {'type': NO}}
    ref('generator of no type', 'dimension', {'type': 'minecraft:overworld', 'generator': none})
    ref('biomes of no type', 'dimension', {'type': 'minecraft:overworld', 'generator': {
        'type': 'minecraft:noise', 'settings': 'minecraft:overworld', 'biome_source': none}})
    ref('generator of no type', 'worldgen/world_preset', {'dimensions': {'minecraft:overworld': {'type': 'minecraft:overworld', 'generator': none}}})
    ref('element of no type', 'worldgen/template_pool', {'fallback': 'minecraft:empty', 'elements': [{'weight': 1, 'element': {
        'element_type': NO, 'processors': NO, 'projection': 'rigid'}}]})
    ref('condition of no type', 'wolf_variant', like('wolf_variant/pale', (['spawn_conditions'], [{'priority': 0, 'condition': none}])))
    ref('sound of no pack', 'jukebox_song', like('jukebox_song/5', (['sound_event'], 'test:tune')))
    ref('one item', 'enchantment', like('enchantment/fortune', (['supported_items'], 'stick')))
    ref('a list of items', 'enchantment', like('enchantment/fortune', (['supported_items'], ['stick', 'minecraft:dirt'])))
    ref('no items', 'enchantment', like('enchantment/fortune', (['supported_items'], [])))
    ref('feature in place', 'worldgen/placed_feature', {'feature': like('worldgen/feature/blue_ice'), 'placement': []})
    ref('sound in place, short', 'instrument', like('instrument/call_goat_horn', (['sound_event'], {'sound_id': 'none'})))
    return out


def write(pack, case):
    shutil.rmtree(pack, ignore_errors=True)
    meta = {'pack': {'description': 'test', 'min_format': 121, 'max_format': 121}}
    if 'filter' in case:
        meta['filter'] = {'block': [{'namespace': '.*', 'path': case['filter']}, {'namespace': '.*', 'path': case['tags']}]}
    pack.mkdir(parents=True)
    (pack / 'pack.mcmeta').write_text(json.dumps(meta), encoding='utf-8')
    for path, value in case.items():
        if path.startswith('data/'):
            (pack / path).parent.mkdir(parents=True, exist_ok=True)
            (pack / path).write_text(value if value == '{' else json.dumps(value), encoding='utf-8')


def start(command, game, env, log):
    began = time.monotonic()
    p = subprocess.Popen(command, cwd=game, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding='utf-8', errors='replace')
    lines = []
    reader = threading.Thread(target=lambda: [lines.append(line.rstrip()) for line in p.stdout], daemon=True)
    reader.start()
    while p.poll() is None and not any('Done (' in line for line in lines) and time.monotonic() - began < 120:
        time.sleep(.1)
    opened = any('Done (' in line for line in lines)
    if opened:
        p.stdin.write('stop\n')
        p.stdin.flush()
    try:
        p.wait(60)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()
        lines.append('the test ended it')
    reader.join(5)
    log.write_text('\n'.join(lines), encoding='utf-8')
    return {'opened': opened, 'exit': p.returncode, 'refused in words': any("can't proceed with server load. You can" in line for line in lines)}


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--kind', choices=['java', 'sunrise'], required=True)
    a.add_argument('--work-dir', type=Path, required=True)
    a.add_argument('--binary', type=Path)
    a.add_argument('--java', default='java')
    a.add_argument('--server-jar', type=Path, required=True)
    a.add_argument('--game-jar', type=Path, required=True)
    a.add_argument('--resources', type=Path)
    a.add_argument('--jobs', type=int, default=3)
    a.add_argument('--only', default='')
    o = a.parse_args()
    out = o.work_dir.resolve() / o.kind
    out.mkdir(parents=True, exist_ok=True)
    done = json.loads((out / 'results.json').read_text()) if (out / 'results.json').exists() else {}
    todo = [(n, c) for n, c in cases(o.game_jar).items() if re.search(o.only, n) and n not in done]
    base = ([o.java, '-Xms256M', '-Xmx1000M', '-jar', str(o.server_jar.resolve()), '--nogui'] if o.kind == 'java' else
            [str(o.binary.resolve()), '--resources', str(o.resources.resolve()), '--dedicated', '--nogui'])
    lock = threading.Lock()

    def worker(i):
        game = out / f'game{i}'
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            port = s.getsockname()[1]
        game.mkdir(exist_ok=True)
        props = {'server-ip': '127.0.0.1', 'server-port': port, 'online-mode': 'false', 'level-type': 'minecraft:flat',
                 'generate-structures': 'false', 'view-distance': 2, 'simulation-distance': 2, 'max-tick-time': -1}
        (game / 'server.properties').write_text(''.join(f'{k}={v}\n' for k, v in props.items()))
        (game / 'eula.txt').write_text('eula=true\n')
        env = dict(os.environ, SUNRISE_HOME=str(out / f'home{i}'), SUNRISE_TELEMETRY_URL='off')
        while True:
            with lock:
                if not todo:
                    return
                name, case = todo.pop(0)
            shutil.rmtree(game / 'world', ignore_errors=True)
            write(game / 'world/datapacks/bad', case)
            got = start(base, game, env, out / (re.sub(r'\W+', '_', name) + '.log'))
            with lock:
                done[name] = got
                (out / 'results.json').write_text(json.dumps(done, indent=1))
                print(name, got, flush=True)
    with cf.ThreadPoolExecutor(o.jobs) as pool:
        list(pool.map(worker, range(o.jobs)))
    other = o.work_dir / ('sunrise' if o.kind == 'java' else 'java') / 'results.json'
    if not other.exists():
        return 0
    theirs = json.loads(other.read_text())
    both = [n for n in done if n in theirs]
    wrong = [n for n in both if done[n] != theirs[n]]
    for n in wrong:
        print('DIFFERS', n, o.kind, done[n], 'other', theirs[n])
    print(f'total: {len(both) - len(wrong)}/{len(both)} cases match')
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
