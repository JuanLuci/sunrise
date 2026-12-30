import json,os,re,shutil,socket,subprocess,sys,threading,time
from pathlib import Path
R=Path(os.environ.get('SBM','C:/workspace/sunrise-ferr/sbm'))
RES='C:/workspace/horizon-w32/.local/sunrise-client/26.3'
NS=''
def go(name,exe,mod=None,pack=None,args=(),env={},keep=False,only_id='revmod',cmds=()):
    g=R/'w'/re.sub(r'\W+','_',name)
    if not keep:
        shutil.rmtree(g,ignore_errors=True); g.mkdir(parents=True)
    with socket.socket() as s: s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
    (g/'eula.txt').write_text('eula=true\n')
    (g/'server.properties').write_text(f'server-ip=127.0.0.1\nserver-port={port}\nonline-mode=false\nlevel-type=minecraft:flat\nview-distance=2\nsimulation-distance=2\nmax-tick-time=-1\n')
    if mod is not None and not keep:
        m=g/'sunrise-mods'/only_id; m.mkdir(parents=True)
        (m/'sunrise-mod.toml').write_text(f'id = "{only_id}"\nname = "Rev"\nversion = "0.1.0"\ndescription = ""\nauthors = []\nside = "both"\n'+NS)
        (g/'sunrise-mods.txt').write_text(f'mod.{only_id}:true\n')
        for n,d in mod.items():
            f=m/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(d[4:] if isinstance(d,str) and d[:4]=='RAW:' else json.dumps(d))
    if pack is not None and not keep:
        p=g/'world/datapacks/bad'; p.mkdir(parents=True)
        meta={'pack':{'description':'t','min_format':121,'max_format':121}}
        if 'meta' in pack: meta.update(pack['meta'])
        (p/'pack.mcmeta').write_text(json.dumps(meta))
        for n,d in pack.items():
            if n!='meta':
                f=p/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(d[4:] if isinstance(d,str) and d[:4]=='RAW:' else json.dumps(d))
    e=dict(os.environ,SUNRISE_HOME=str(g/'home'),SUNRISE_TELEMETRY_URL='off',**env)
    cmd=([exe] if isinstance(exe,str) else exe)+(['--resources',RES,'--dedicated','--nogui'] if isinstance(exe,str) else ['--nogui'])+list(args)
    p=subprocess.Popen(cmd,cwd=g,env=e,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    L=[]; th=threading.Thread(target=lambda:[L.append(x.rstrip()) for x in p.stdout],daemon=True); th.start()
    t=time.monotonic(); ok=False
    while time.monotonic()-t<150 and p.poll() is None and not ok:
        ok=any('Done (' in x for x in L); time.sleep(.1)
    if ok:
        for c in cmds: p.stdin.write(c+'\n'); p.stdin.flush(); time.sleep(float(os.environ.get("PAUSA","1")))
        p.stdin.write('stop\n'); p.stdin.flush()
    try: p.wait(60)
    except subprocess.TimeoutExpired: p.kill()
    th.join(5)
    (g/'out.log').write_text('\n'.join(L),encoding='utf-8')
    print(('OPENED ' if ok else 'REFUSED ')+name+f' {time.monotonic()-t:.1f}s',flush=True)
    for x in [x for x in L if re.search('unbound|WARN|ERROR|efus|data/|rev',x)][:14]: print('    ',x[:330],flush=True)
EXE='C:/workspace/sunrise-ferr/p-exe229b-g/sunrise-client.exe'
