import json,os,shutil,socket,subprocess,sys,time,glob
B=sys.argv[1]; D=os.path.expanduser('~/ju'); R=os.path.join(os.getcwd(),'.local/sunrise-client/26.3'); C=D+'/ctl.json'
os.makedirs(D+'/home',exist_ok=True)
def cmd(line,t=90):
    try:
        v=json.load(open(C)); s=socket.create_connection(('127.0.0.1',v['port']),timeout=t); f=s.makefile('rw',encoding='utf-8',newline='\n')
        f.write('auth '+v['token']+'\n'); f.flush(); f.readline(); f.write(line+'\n'); f.flush(); return f.readline().strip()
    except Exception as e: return 'ERRO '+repr(e)
def abre(*a):
    global P
    if os.path.exists(C): os.remove(C)
    P=subprocess.Popen([B,'--offscreen','--resources',R,'--game-dir',D,'--home',D+'/home','--render-distance','2','--width','854','--height','480','--control-socket',C,*a],cwd=D,stdout=open(D+'/saida.txt','a'),stderr=subprocess.STDOUT)
    for _ in range(300):
        if os.path.exists(C) or P.poll() is not None: break
        time.sleep(1)
def fecha():
    print('quit',cmd('quit')[:80])
    try: P.wait(90)
    except Exception: P.kill(); print('matei')
def tela():
    try: v=json.loads(cmd('ui')); return v['screen'],[(w['id'],w.get('label')) for w in v['widgets']][:12]
    except Exception as e: return repr(e)
def espera(f,t=120):
    for _ in range(t):
        if f(): return True
        time.sleep(1)
    return False
dentro=lambda:'"position"' in cmd('state')
seguro=lambda:'safe-mode' in cmd('ui')
def lista(): r=cmd('command datapack list'); print(r[:500])
def salvo():
    p=glob.glob(D+'/saves/w/datapacks.json'); print('datapacks.json',open(p[0]).read() if p else None)
abre(); espera(lambda:'title' in cmd('state'),60); print('cria',cmd('open w 1')[:150]); print(espera(dentro)); print('save',cmd('save')[:80]); fecha()
W=D+'/saves/w/datapacks'; print(os.listdir(D+'/saves'))
for n in ('broken','off'):
    os.makedirs(f'{W}/{n}',exist_ok=True); open(f'{W}/{n}/pack.mcmeta','w').write('{"pack":{"description":"%s","min_format":121,"max_format":121}}'%n)
print('--- com os dois pacotes; desliga o off'); abre('--world','w'); print(espera(dentro)); lista(); print(cmd('command datapack disable "file/off"')[:200]); lista(); fecha(); salvo()
os.makedirs(W+'/broken/data/test/enchantment'); open(W+'/broken/data/test/enchantment/bad.json','w').write('{}')
print('--- quebrado'); abre('--world','w'); print(espera(seguro)); print(tela())
print('esc',cmd('key esc tap')[:80]); time.sleep(2); print(tela())
print('back',cmd('click back')[:80]); time.sleep(3); print(tela()); salvo()
print('--- abre de novo'); print(cmd('open w')[:200]); print(espera(seguro)); print(tela())
print('safe',cmd('click safe-mode')[:80]); print(espera(dentro)); lista(); fecha(); salvo()
print('--- ainda quebrado, abre outra vez'); abre('--world','w'); print(espera(seguro)); print(tela()); fecha()
shutil.rmtree(W+'/broken/data')
print('--- consertado'); abre('--world','w'); print(espera(dentro)); lista(); fecha(); salvo()
print(open(D+'/saida.txt').read()[-1500:])
