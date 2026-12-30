import json,sys
BLOCKS={
 # full cube, no client files at all
 'data/revmod/sunrise/block/glow.json':{'template':'minecraft:amethyst_block','properties':{'hardness':2.0,'light':7}},
 # own state property, own shapes, per state light; with blockstates/models
 'data/revmod/sunrise/block/lamp.json':{'template':'minecraft:oak_log','shapes':{'properties':['axis'],'values':{'x':[[0,.25,.25,1,.75,.75]],'y':[[.25,0,.25,.75,1,.75]],'z':[[.25,.25,0,.75,.75,1]]}},'properties':{'occludes':False,'light':11}},
 'assets/revmod/blockstates/lamp.json':{'variants':{'':{'model':'revmod:block/lamp'}}},
 'assets/revmod/models/block/lamp.json':{'parent':'minecraft:block/cube_all','textures':{'all':'minecraft:block/stone'}},
 'data/revmod/sunrise/block/pane.json':{'template':'minecraft:glass','properties':{'occludes':True}},
 'data/revmod/sunrise/block/door.json':{'template':'minecraft:oak_door'},
 'data/revmod/sunrise/block/slab.json':{'template':'minecraft:stone_slab'},
 'data/revmod/sunrise/block/leaf.json':{'template':'minecraft:oak_leaves','properties':{'sounds':'minecraft:amethyst_block','map_color':28}},
 'data/revmod/loot_table/blocks/glow.json':{'type':'minecraft:block','pools':[{'rolls':1,'entries':[{'type':'minecraft:item','name':'revmod:glow'}]}]},
 'data/minecraft/tags/block/mineable/pickaxe.json':{'values':['revmod:glow','revmod:lamp']},
 'data/revmod/tags/block/all.json':{'values':['revmod:glow','revmod:lamp','revmod:door']},
}
REST={
 'data/revmod/sunrise/item/gem.json':{'template':'minecraft:diamond','max_stack_size':16,'rarity':'rare'},
 'data/revmod/sunrise/item/ember.json':{'template':'minecraft:snowball'},
 'data/revmod/sunrise/item/oil_bucket.json':{'template':'minecraft:bucket','max_stack_size':1},
 'data/revmod/sunrise/fluid/oil.json':{'tint':4280427042,'world':{}},
 'data/revmod/sunrise/entity_type/ember.json':{'template':'minecraft:snowball','item':'revmod:ember','damage':2.0},
 'data/revmod/sunrise/menu/box.json':{'slots':9,'data_slots':2,'results':[7,8]},
 'data/revmod/sunrise/mob_effect/buzz.json':{'category':'beneficial','color':16746496},
}
MOD={**BLOCKS,**REST}
at=lambda x,b:f'setblock {x} -60 0 {b}'
CMDS=['forceload add -16 -16 47 31']+[at(2*i,b) for i,b in enumerate(['revmod:glow','revmod:lamp[axis=x]','revmod:pane','revmod:door[facing=east,half=lower]','revmod:slab[type=top]','revmod:leaf[distance=3]'])]+[
 'execute if block 0 -60 0 #revmod:all run say TAGOK','execute if block 0 -60 0 #minecraft:mineable/pickaxe run say PICKOK',
 'execute if block 2 -60 0 revmod:lamp[axis=x] run say STATEOK',
 'loot spawn 0 -58 4 mine 0 -60 0 minecraft:diamond_pickaxe','data get entity @e[type=item,limit=1] Item',
 'execute positioned 0 -59 0 if predicate {condition:"minecraft:location_check",predicate:{light:{light:{min:15}}}} run say SKY',
 'setblock 0 -57 20 minecraft:stone','fill -4 -60 16 4 -52 24 minecraft:stone hollow','setblock 0 -57 20 revmod:glow','setblock 3 -57 20 revmod:lamp',
 *[f'execute positioned {x} -57 21 if predicate {{condition:"minecraft:location_check",predicate:{{light:{{light:{l}}}}}}} run say LIGHT {x} {l}' for x in (0,2,-2) for l in range(1,12)],
 'summon revmod:ember 0 -50 4 {NoGravity:1b}','data get entity @e[type=revmod:ember,limit=1] Pos',
 'loot spawn 0 -58 6 loot {pools:[{rolls:1,entries:[{type:"minecraft:item",name:"revmod:gem"}]}]}',
 'setblock 0 -57 24 revmod:oil','reload','execute if block 0 -60 0 #revmod:all run say TAG AFTER RELOAD','execute if block 0 -57 24 revmod:oil run say OILOK','save-all flush']
