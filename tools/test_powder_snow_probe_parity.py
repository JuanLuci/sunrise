#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver
from tools import test_powder_snow_landing_motion_parity as h
F='fall_distance:5.0d'
h.BODIES = [
 ('arrow fallen','arrow',F),('snowball fallen','snowball',F),('trident fallen','trident',F),('pearl','ender_pearl',F),
 ('egg','egg',F),('firework','firework_rocket',F+',LifeTime:200'),('small fireball','small_fireball',F+',Motion:[0.0d,-0.2d,0.0d]'),
 ('wind charge','wind_charge',F+',Motion:[0.0d,-0.2d,0.0d]'),('chicken','chicken',h.STILL),('ghast fallen','bat',F),
 ('stand','armor_stand',''),('stand boots','armor_stand',h.BOOTS),('stand small','armor_stand','Small:1b'),
 ('pig','pig',h.STILL),('horse','horse',h.STILL),('spider','spider',h.STILL),('slime','slime','Size:1,'+h.STILL),
 ('cow a','cow','PersistenceRequired:1b'),('raft','bamboo_raft',''),('hopper cart','hopper_minecart','')]
h.DROPS=[(4.0,32),(8.0,40)]
if __name__ == '__main__':
    raise SystemExit(h.main())
