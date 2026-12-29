#!/usr/bin/env python3
"""Each tick's anger of a few hunters, by each server's own clock, so every row differs and shows both."""
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import test_command_exec_parity as driver  # noqa: E402
import test_mob_anger_without_ai_parity as a  # noqa: E402

def groups():
    out=a.groups()[:1]
    n=0
    for hunter in ("enderman","zombified_piglin","polar_bear"):
        for far in (4.5,7.5):
            n+=1; label=f"{hunter} {far}"
            ops=a.run(label,'kill @e[type=!player]',"fill -1 199 0 9 204 2 glass","fill 1 200 1 1 203 1 air",f"fill {int(far)} 200 1 {int(far)} 203 1 air")+[{"op":"tick","n":3}]
            ops+=[{"op":"sync_randoms","uniquifier":7211+7919*n,"entity_id":7211000+1000*n,"level_seed":7211+n}]
            ops+=a.run(label,"summon husk %s 200 1.5 {UUID:%s,Tags:[prey],NoAI:1b,%s}"%(far,a.UUID,a.STRONG),"summon %s 1.5 200 1.5 {Tags:[hunter],anger_end_time:1L,angry_at:%s,%s}"%(hunter,a.UUID,a.STRONG))
            for t in range(9):
                ops+=[{"op":"tick","n":1}]+a.run(f"{label} t{t+1}","execute store result score e t run data get entity @e[tag=hunter,limit=1] anger_end_time","execute store result score now t run time query gametime","scoreboard players get e t","scoreboard players get now t","data get entity @e[tag=hunter,limit=1] Pos","data get entity @e[tag=hunter,limit=1] Rotation")
            out.append((label,ops))
    return out
if __name__ == "__main__":
    driver.corpus_module.groups = groups
    raise SystemExit(driver.main())
