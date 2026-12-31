import json,hashlib,os,sys,urllib.request,concurrent.futures as cf
lock=json.load(open('research-lock.json'))['minecraft']; v=lock['version']; D=sys.argv[1]
def get(url,path,sha):
    if os.path.exists(path): return
    os.makedirs(os.path.dirname(path),exist_ok=True)
    for t in range(4):
        try: b=urllib.request.urlopen(url,timeout=60).read(); break
        except Exception:
            if t==3: raise
    assert hashlib.sha1(b).hexdigest()==sha,(url,sha)
    open(path,'wb').write(b)
s=lock['manifest_sha1']; vj=f'{D}/versions/{v}/{v}.json'
get(f'https://piston-meta.mojang.com/v1/packages/{s}/{v}.json',vj,s)
j=json.load(open(vj)); c=j['downloads']['client']; get(c['url'],f'{D}/versions/{v}/{v}.jar',c['sha1'])
sv=j['downloads']['server']; assert sv['sha1']==lock['server_sha1']; get(sv['url'],f'{D}/server.jar',sv['sha1'])
jobs=[]
for l in j['libraries']:
    d=l.get('downloads',{})
    for a in [d.get('artifact'),*d.get('classifiers',{}).values()]:
        if a: jobs.append((a['url'],f"{D}/libraries/{a['path']}",a['sha1']))
ai=j['assetIndex']; ip=f"{D}/assets/indexes/{ai['id']}.json"; get(ai['url'],ip,ai['sha1'])
for o in json.load(open(ip))['objects'].values():
    h=o['hash']; jobs.append((f'https://resources.download.minecraft.net/{h[:2]}/{h}',f'{D}/assets/objects/{h[:2]}/{h}',h))
with cf.ThreadPoolExecutor(32) as e: list(e.map(lambda a:get(*a),jobs))
print(len(jobs),'files')
