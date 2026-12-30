import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import test_command_exec_parity as driver
ops=[]
def c(label,*l):
    for x in l: ops.append({'op':'cmd','cmd':x,'label':label})
def tick(n): ops.append({'op':'tick','n':n})
def clear(): c('clear','/fill 0 200 0 14 203 14 air strict','/kill @e[type=item]','/item replace entity @s weapon.mainhand with air')
def use(): ops.append({'op':'use_block','pos':[2,199,2],'face':1,'sequence':1})
L='container_loot:{loot_table:"chests/igloo_chest",seed:5L}'
SAVE='structure_block[mode=save]{mode:"SAVE",name:"sunrise:rev",sizeX:%d,sizeY:1,sizeZ:1,posX:0,posY:1,posZ:0}'
def look(l,p='2 200 2'): c(l,f'/data get block {p}',f'/execute if items block {p} container.* diamond',f'/data get block {p}',f'/execute if items block {p} container.* *')
# A: filled shulker with loot among its components, mined and placed again
clear()
c('A shulker','/setblock 2 200 2 shulker_box{components:{%s}}'%L,'/item replace block 2 200 2 container.0 with diamond 7','/data get block 2 200 2',
 '/loot replace entity @s weapon.mainhand mine 2 200 2 diamond_pickaxe','/data get entity @s SelectedItem','/setblock 2 200 2 air'); use(); look('A shulker')
# A2: items and loot in one item
for b in ('barrel','shulker_box','chest'):
    clear(); c('A2 '+b,'/item replace entity @s weapon.mainhand with %s[container=[{slot:0,item:{id:"diamond",count:7}}],container_loot={loot_table:"chests/igloo_chest",seed:5L}]'%b); use(); look('A2 '+b)
    c('A2 '+b,'/loot replace entity @s weapon.mainhand mine 2 200 2 diamond_pickaxe','/data get entity @s SelectedItem')
# F: loot in block_entity_data
clear(); c('F','/item replace entity @s weapon.mainhand with barrel[block_entity_data={id:"barrel",LootTable:"chests/igloo_chest",LootTableSeed:5L}]'); use(); look('F')
# B: comparator with an output through a template, a wire in front
for mode in ('subtract','compare'):
    clear()
    c('B '+mode,'/setblock 2 200 2 comparator[mode=%s,powered=true,facing=west]{OutputSignal:7,components:{repair_cost:5}} strict'%mode,'/data get block 2 200 2','/setblock 2 199 2 '+SAVE%1,'/setblock 2 199 3 redstone_block','/setblock 2 199 3 stone','/setblock 2 199 2 stone',
      '/setblock 9 200 2 redstone_wire','/place template sunrise:rev 8 200 2')
    for t in range(4):
        c(f'B {mode} t{t}','/data get block 8 200 2','/execute if block 8 200 2 comparator[powered=true]','/execute if block 9 200 2 redstone_wire[power=7]','/execute if block 9 200 2 redstone_wire[power=0]'); tick(1)
# H: pots cloned/moved/covered: nothing doubled
P='decorated_pot{sherds:{front:"brick"},item:{id:"diamond",count:3}}'
N=['/execute if entity @e[type=item]','/data get block 2 200 2','/data get block 4 200 2']
clear(); c('H clone','/setblock 2 200 2 '+P,'/setblock 4 200 2 decorated_pot{item:{id:"stone",count:2}}','/clone 2 200 2 2 200 2 4 200 2',*N)
clear(); c('H move','/setblock 2 200 2 '+P,'/clone 2 200 2 2 200 2 4 200 2 replace move',*N)
clear(); c('H over chest','/setblock 2 200 2 '+P,'/setblock 4 200 2 chest{Items:[{Slot:0b,id:"stone",count:2}]}','/clone 2 200 2 2 200 2 4 200 2',*N,'/clone 4 200 2 4 200 2 3 200 2','/setblock 4 200 2 air',*N)
clear(); c('H loot','/setblock 2 200 2 decorated_pot{LootTable:"chests/igloo_chest",LootTableSeed:5L}','/clone 2 200 2 2 200 2 4 200 2',*N,'/execute if items block 4 200 2 container.* *',*N,'/setblock 4 200 2 air destroy',*N[:1])
clear(); c('H template','/setblock 2 200 2 '+P,'/setblock 2 199 2 '+SAVE%1,'/setblock 2 199 3 redstone_block','/setblock 2 199 3 stone','/setblock 2 199 2 stone','/setblock 4 200 2 decorated_pot{item:{id:"stone",count:2}}','/place template sunrise:rev 4 200 2',*N,'/setblock 4 200 2 air destroy',*N[:1])
# I: pot and comparator items with a type's data and components
for i in ('decorated_pot[pot_decorations={front:"brick"},container=[{slot:0,item:{id:"diamond",count:3}}],repair_cost=5,container_loot={loot_table:"chests/igloo_chest",seed:5L}]','decorated_pot[block_entity_data={id:"decorated_pot",LootTable:"chests/igloo_chest",LootTableSeed:5L}]','decorated_pot','comparator','comparator[block_entity_data={id:"comparator",OutputSignal:7},repair_cost=5]'):
    clear(); c('I '+i,'/item replace entity @s weapon.mainhand with '+i); use(); c('I '+i,'/data get block 2 200 2','/setblock 2 200 2 air destroy','/execute if entity @e[type=item]')
setup=[{'op':'cmd','cmd':x,'label':'setup'} for x in ('/forceload add 0 0','/gamemode creative @s','/gamerule random_tick_speed 0','/fill 0 199 0 15 199 15 stone','/tp @s 2.5 200 5.5')]+[{'op':'wait_chunks','chunks':[[0,0]]},{'op':'settle'},{'op':'tick','n':40},{'op':'settle'}]
driver.corpus_module.groups=lambda:[('rev setup',setup),('rev',ops)]
if __name__=='__main__': driver.main()
