#!/usr/bin/env python3
"""A stack keeps no component patch that says what its item already says, as on vanilla.

`PatchedDataComponentMap.fromPatch` and `set` drop a value equal to the item's own component, and the removal of one the
item doesn't have. Two stacks that read the same are then the same stack: they merge, match and save alike.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

# item, a patch as a command writes it, the same as data writes it
PATCHES = [
    ('ender_pearl', 'max_stack_size=16', '"minecraft:max_stack_size":16'),
    ('ender_pearl', 'max_stack_size=17', '"minecraft:max_stack_size":17'),
    ('stick', '!food', '"!minecraft:food":{}'),
    ('stick', '!max_stack_size', '"!minecraft:max_stack_size":{}'),
    ('stick', 'rarity=common,lore=[],enchantments={}', '"minecraft:rarity":"common","minecraft:lore":[],"minecraft:enchantments":{}'),
    ('apple', 'food={nutrition:4,saturation:2.4f}', '"minecraft:food":{nutrition:4,saturation:2.4f}'),
    ('apple', 'food={nutrition:5,saturation:2.4f},rarity=common', '"minecraft:food":{nutrition:5,saturation:2.4f},"minecraft:rarity":"common"'),
    ('iron_pickaxe', 'damage=0,max_damage=250', '"minecraft:damage":0,"minecraft:max_damage":250'),
    ('iron_pickaxe', 'damage=3,repair_cost=0', '"minecraft:damage":3,"minecraft:repair_cost":0'),
    ('iron_pickaxe', '!damage', '"!minecraft:damage":{}'),
    ('firework_rocket', 'fireworks={flight_duration:1}', '"minecraft:fireworks":{flight_duration:1b}'),
    ('goat_horn', 'instrument="minecraft:ponder_goat_horn"', '"minecraft:instrument":"minecraft:ponder_goat_horn"'),
    ('goat_horn', 'instrument="minecraft:sing_goat_horn"', '"minecraft:instrument":"minecraft:sing_goat_horn"'),
    ('potion', 'potion_contents={}', '"minecraft:potion_contents":{}'),
    ('crossbow', 'charged_projectiles=[]', '"minecraft:charged_projectiles":[]'),
    ('shulker_box', 'container=[]', '"minecraft:container":[]'),
    ('bundle', 'bundle_contents=[]', '"minecraft:bundle_contents":[]'),
    ('filled_map', 'map_decorations={}', '"minecraft:map_decorations":{}'),
    ('white_banner', 'banner_patterns=[]', '"minecraft:banner_patterns":[]'),
    ('elytra', 'glider={},rarity=epic', '"minecraft:glider":{},"minecraft:rarity":"epic"'),
    ('nether_star', 'enchantment_glint_override=true', '"minecraft:enchantment_glint_override":1b'),
    ('stick', 'item_model="minecraft:stick",item_name={translate:"item.minecraft.stick"}', '"minecraft:item_model":"minecraft:stick","minecraft:item_name":{translate:"item.minecraft.stick"}'),
    ('stick', 'custom_data={}', '"minecraft:custom_data":{}'),
]
BOX = '0 200 0'


def program():
    ops = []

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label})

    def tick(n=1):
        ops.append({'op': 'tick', 'n': n})
    cmd('/gamerule spawn_mobs false', 'no spawns')
    cmd('/gamerule show_advancement_messages false', 'no advancements')
    cmd('/gamerule mob_drops false', 'no drops')
    cmd('/forceload add 0 0', 'loaded')
    tick(40)
    cmd('/setblock 2 200 0 stone', 'floor')
    for item, typed, saved in PATCHES:
        name = f'{item}[{typed}]'
        stack = f'{{id:"minecraft:{item}",count:1,components:{{{saved}}}}}'

        def see(label, where):
            cmd(f'/data get {where}', f'{name}: {label}')
        cmd('/clear @s', f'{name}: clear')
        cmd(f'/setblock {BOX} barrel', f'{name}: box')
        # Beside a plain one: they are the same stack when the patch says nothing.
        cmd(f'/loot insert {BOX} loot {{pools:[{{rolls:1,entries:[{{type:"item",name:"{item}",functions:[{{function:"set_components",components:{{{saved}}}}}]}}]}}]}}', f'{name}: loot')
        cmd(f'/loot insert {BOX} loot {{pools:[{{rolls:1,entries:[{{type:"item",name:"{item}"}}]}}]}}', f'{name}: plain loot')
        see('loot beside a plain one', f'block {BOX} Items')
        cmd(f'/item replace block {BOX} container.5 with {item}[{typed}]', f'{name}: replace')
        see('/item replace', f'block {BOX} Items[-1]')
        cmd(f'/item modify block {BOX} container.5 {{function:"set_components",components:{{{saved}}}}}', f'{name}: modify')
        see('/item modify', f'block {BOX} Items[-1]')
        cmd(f'/data merge block {BOX} {{Items:[{stack[:-1]},Slot:7b}}]}}', f'{name}: merge')
        see('/data merge', f'block {BOX} Items')
        cmd(f'/setblock {BOX} air', f'{name}: gone')
        cmd(f'/setblock {BOX} barrel{{Items:[{stack[:-1]},Slot:3b}}]}}', f'{name}: placed')
        see('/setblock', f'block {BOX} Items')
        cmd(f'/setblock {BOX} air', f'{name}: gone again')
        cmd(f'/give @s {item}[{typed}]', f'{name}: give')
        cmd(f'/give @s {item}', f'{name}: give a plain one')
        see('inventory', 'entity @s Inventory')
        cmd(f'/execute if items entity @s container.* {item}[{typed.split(",")[0] if "{" not in typed and "[" not in typed and "!" not in typed else "count=1"}]', f'{name}: matches')
        cmd(f'/item replace entity @s armor.head with {item}[{typed}]', f'{name}: head')
        see('head', 'entity @s equipment')
        cmd('/item replace entity @s armor.head with air', f'{name}: no head')
        for kind, data, path in (('item', f'Item:{stack},NoGravity:1b', 'Item'), ('armor_stand', f'equipment:{{mainhand:{stack}}},NoGravity:1b', 'equipment'),
                                 ('husk', f'equipment:{{mainhand:{stack}}},NoGravity:1b,NoAI:1b', 'equipment'), ('item_display', f'item:{stack}', 'item'),
                                 ('item_frame', f'Item:{stack},Facing:1b,Fixed:1b', 'Item'), ('snowball', f'Item:{stack},NoGravity:1b', 'Item'),
                                 ('chest_minecart', f'Items:[{stack[:-1]},Slot:2b}}],NoGravity:1b', 'Items'), ('eye_of_ender', f'Item:{stack}', 'Item'),
                                 ('villager', f'Inventory:[{stack}],Offers:{{Recipes:[{{buy:{stack},sell:{stack}}}]}},NoAI:1b,NoGravity:1b,VillagerData:{{profession:"farmer",level:1,type:"plains"}}', 'Inventory')):
            cmd(f'/summon {kind} 4.5 200 4.5 {{Tags:["m"],{data}}}', f'{name}: summon {kind}')
            see(kind, f'entity @e[tag=m,limit=1] {path}')
            # A cost only takes values: a removal is no part of it.
            if kind == 'villager' and '!' not in typed:
                see('offer', 'entity @e[tag=m,limit=1] Offers.Recipes[0].buy')
                see('offered', 'entity @e[tag=m,limit=1] Offers.Recipes[0].sell')
            cmd('/kill @e[tag=m]', f'{name}: kill {kind}')
            tick()
            cmd('/kill @e[type=item]', f'{name}: clean {kind}')
        # Inside another stack.
        cmd(f'/setblock {BOX} barrel', f'{name}: outer box')
        cmd(f'/item replace block {BOX} container.0 with shulker_box[container=[{{slot:0,item:{stack}}}]]', f'{name}: in a box')
        see('in a box', f'block {BOX} Items')
        cmd(f'/item replace block {BOX} container.0 with bundle[bundle_contents=[{stack}]]', f'{name}: in a bundle')
        see('in a bundle', f'block {BOX} Items')
        cmd(f'/setblock {BOX} air', f'{name}: outer gone')
    # Two worn tools make an unpatched one.
    for a, b in ((100, 100), (240, 240), (0, 5)):
        cmd('/setblock 2 201 0 crafter[orientation=up_north]{Items:[{Slot:0b,id:"iron_pickaxe",count:1,components:{damage:%d}},{Slot:1b,id:"iron_pickaxe",count:1,components:{damage:%d}}]}' % (a, b), f'crafter {a} {b}')
        cmd('/setblock 2 201 1 redstone_block', f'crafter {a} {b}: power')
        tick(8)
        cmd('/data get entity @e[type=item,limit=1] Item', f'crafter {a} {b}: made')
        cmd('/setblock 2 201 1 air', f'crafter {a} {b}: off')
        cmd('/setblock 2 201 0 air', f'crafter {a} {b}: gone')
        cmd('/kill @e[type=item]', f'crafter {a} {b}: clean')
        tick(2)
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'component-default-patch')]
    driver.corpus_module.groups = lambda: [('component default patch', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
