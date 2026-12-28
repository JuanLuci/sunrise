#!/usr/bin/env python3
"""A byte in an inline loot table, modifier, predicate or number provider is a number where a number is read and a flag where a flag is read."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import test_command_exec_parity as driver

BYTES = ['0b', '1b', '2b', '5b', '-1b', 'true', 'false']


def program():
    ops = []

    def cmd(text, label):
        ops.append({'op': 'cmd', 'cmd': text, 'label': label})

    cmd('/forceload add 0 0', 'load')
    ops.append({'op': 'tick', 'n': 40})
    cmd('/setblock 0 200 0 barrel', 'barrel')
    cmd('/scoreboard objectives add t dummy', 'objective')
    for b in BYTES:
        entry = '{type:"item",name:"stick"%s}'
        tables = {
            'rolls': '{pools:[{rolls:%s,entries:[%s]}]}' % (b, entry % ''),
            'bonus rolls': '{pools:[{rolls:1,bonus_rolls:%s,entries:[%s]}]}' % (b, entry % ''),
            'uniform': '{pools:[{rolls:{type:"uniform",min:%s,max:%s},entries:[%s]}]}' % (b, b, entry % ''),
            'weight': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % f',weight:{b}'),
            'count': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:{type:"set_count",count:%s}' % b)),
            'count add': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:{type:"set_count",count:3,add:%s}' % b)),
            'limit': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:[{type:"set_count",count:9},{type:"limit_count",limit:{max:%s}}]' % b)),
            'chance': '{pools:[{rolls:1,predicate:{type:"random_chance",chance:%s},entries:[%s]}]}' % (b, entry % ''),
            'component': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:{type:"set_components",components:{repair_cost:%s}}' % b)),
            'flag component': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:{type:"set_components",components:{enchantment_glint_override:%s}}' % b)),
            'custom data': '{pools:[{rolls:1,entries:[%s]}]}' % (entry % (',modifier:{type:"set_components",components:{custom_data:{a:%s}}}' % b)),
        }
        for name, table in tables.items():
            cmd('/data merge block 0 200 0 {Items:[]}', f'{name} {b}: empty')
            cmd('/loot replace block 0 200 0 container.0 loot ' + table, f'{name} {b}: set')
            cmd('/data get block 0 200 0 Items', f'{name} {b}: read')
        cmd('/data merge block 0 200 0 {Items:[{Slot:0b,id:"stick",count:9}]}', f'modify {b}: stick')
        cmd('/item modify block 0 200 0 container.0 {type:"set_count",count:%s}' % b, f'modify {b}: set')
        cmd('/data get block 0 200 0 Items', f'modify {b}: read')
        cmd('/execute if predicate {type:"random_chance",chance:%s}' % b, f'predicate {b}: chance')
        cmd('/execute if predicate {type:"weather_check",raining:%s}' % b, f'predicate {b}: raining')
        cmd('/execute if predicate {type:"value_check",value:%s,range:%s}' % (b, b), f'predicate {b}: value')
    return ops


def main():
    if '--work-dir' not in sys.argv:
        sys.argv += ['--work-dir', str(driver.lab.LOCAL / 'inline-loot-bytes')]
    driver.corpus_module.groups = lambda: [('inline loot bytes', program())]
    return driver.main()


if __name__ == '__main__':
    raise SystemExit(main())
