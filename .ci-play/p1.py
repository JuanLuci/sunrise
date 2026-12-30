import sys; import os; H=os.environ.get('SBM'); sys.path.insert(0,H or 'C:/workspace/sunrise-ferr/sbm')
import run; from mods import *
EXE=sys.argv[1]; tag=sys.argv[2]; which=sys.argv[3].split(',')
run.time_sleep=0
D={'full':'C:/workspace/horizon-w32/.local/sunrise-client/26.3','srv':'C:/workspace/sunrise-ferr/res-srv/out','sim':'C:/workspace/sunrise-ferr/sbm/res-sim'}
if H: D={'full':os.environ['SUNRISE_TEST_RESOURCES'],'srv':os.environ['SUNRISE_TEST_RESOURCES']+'-server'}
for w in which:
    run.RES=D[w]; run.go(f'{tag}_{w}',EXE,MOD,cmds=CMDS)
