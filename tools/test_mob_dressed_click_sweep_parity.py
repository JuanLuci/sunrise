#!/usr/bin/env python3
"""A survival player right-clicks mobs that wear, carry or are led by something: shears, food, leads, armour repair and the hand."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import sweep_corpus as sweep
from tools.test_mob_item_click_sweep_parity import clicked

HANDS = ['air', 'shears', 'lead', 'saddle', 'name_tag', 'golden_carrot', 'iron_axe', 'diamond_horse_armor', 'red_carpet', 'blue_harness', 'chest',
         'armadillo_scute', 'bone', 'iron_sword', 'water_bucket', 'glass_bottle', 'white_dye', 'iron_ingot']


def item(name, extra=''):
    return f'{{id:"minecraft:{name}",count:1{extra}}}'


def dressed():
    owner = sweep.ints(sweep.PLAYER)
    tame = f',Tame:1b,Owner:{owner}'
    worn = {'horse': 'iron_horse_armor', 'zombie_horse': 'iron_horse_armor', 'nautilus': 'iron_nautilus_armor', 'zombie_nautilus': 'iron_nautilus_armor',
            'llama': 'white_carpet', 'trader_llama': 'white_carpet', 'happy_ghast': 'red_harness', 'wolf': 'wolf_armor'}
    for mob, body in worn.items():
        yield mob, f'{tame},equipment:{{body:{item(body)}}}'
        yield mob, f'{tame},equipment:{{body:{item(body)},saddle:{item("saddle")}}}'
        yield mob, f',equipment:{{body:{item(body)}}}'
    yield 'wolf', f'{tame},equipment:{{body:{item("wolf_armor", ",components:{damage:40}")}}}'
    yield 'horse', f'{tame},equipment:{{body:{item("iron_horse_armor", ",components:{enchantments:{binding_curse:1}}")}}}'
    yield 'horse', f'{tame},equipment:{{saddle:{item("saddle", ",components:{custom_name:Seat}")}}}'
    for mob in ('horse', 'donkey', 'mule', 'skeleton_horse', 'zombie_horse', 'camel', 'camel_husk', 'pig', 'strider', 'nautilus', 'zombie_nautilus'):
        yield mob, f'{tame},equipment:{{saddle:{item("saddle")}}}'
    for mob in ('donkey', 'mule', 'llama', 'trader_llama'):
        yield mob, f'{tame},ChestedHorse:1b,Items:[{{Slot:0b,id:"minecraft:dirt",count:3}}]'
    for mob in ('cow', 'horse', 'wolf', 'bee', 'iron_golem', 'zombie', 'villager', 'happy_ghast', 'camel', 'sniffer', 'copper_golem', 'snow_golem', 'sulfur_cube'):
        yield mob, f',leash:{{UUID:{owner}}}'
        yield mob, ',leash:[I;8,200,8]'
    for mob in ('sheep', 'bogged', 'snow_golem', 'mooshroom', 'copper_golem', 'zombie', 'fox', 'allay', 'cow'):
        yield mob, f',equipment:{{head:{item("carved_pumpkin")},mainhand:{item("iron_sword")},offhand:{item("poppy")}}}'
    for n in range(4):
        yield 'copper_golem', f',weather_state:{["unaffected", "exposed", "weathered", "oxidized"][n]}'
    yield 'copper_golem', ',weather_state:weathered,next_weather_age:-2L'
    yield 'mooshroom', ',Type:brown'
    yield 'sheep', ',Sheared:1b'
    yield 'sheep', ',Color:14b'
    yield 'axolotl', ',Variant:4'
    yield 'villager', ',VillagerData:{type:"minecraft:plains",profession:"minecraft:farmer",level:1}'
    yield 'villager', ',VillagerData:{type:"minecraft:plains",profession:"minecraft:nitwit",level:1}'
    yield 'zombie_villager', f',active_effects:[{{id:weakness,duration:200}}]'
    yield 'creeper', ',powered:1b'
    yield 'goat', ',IsScreamingGoat:1b'
    yield 'panda', ',MainGene:lazy,HiddenGene:lazy'
    yield 'sulfur_cube', f',equipment:{{body:{item("dirt")}}}'
    yield 'sulfur_cube', f',equipment:{{body:{item("tnt")}}}'


def groups():
    yield sweep.setup()
    yield from clicked([(mob, nbt, hand) for mob, nbt in dressed() for hand in HANDS], 60_000)


if __name__ == '__main__':
    sweep.run('mob_dressed_click_sweep', groups())
