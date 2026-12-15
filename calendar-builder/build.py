#!/usr/bin/env python3
"""Rubiks Social Calendar builder.
Usage: python3 build.py <dir with Buffer list_posts page files> [window start ISO, e.g. 2026-12-01T00:00:00Z]
Without a window the pages must hold ALL posts since 2026-09-20.
Reads Buffer pages, updates state/ (reschedule history, image atlas), writes out/ (the artifact files)
and out/changed.json (files that must be republished)."""
import json,hashlib,datetime as dt,collections,re,os,sys,glob,subprocess,math,urllib.request,shutil
from PIL import Image,ImageDraw
ROOT=os.path.dirname(os.path.abspath(__file__));OUT=ROOT+'/out';ST=ROOT+'/state';CACHE=ROOT+'/cache'
for d in [OUT,ST,CACHE,OUT+'/a',OUT+'/s',OUT+'/data',OUT+'/img']:os.makedirs(d,exist_ok=True)
NOW=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)+dt.timedelta(hours=5)
def key(u):return hashlib.md5(u.encode()).hexdigest()[:12]
def pkt(s):return dt.datetime.fromisoformat(s[:19])+dt.timedelta(hours=5)
def jl(p,d):return json.load(open(p)) if os.path.exists(p) else d
def fh(p):return hashlib.md5(open(p,'rb').read()).hexdigest() if os.path.exists(p) else ''
# ---------- load Buffer pages
POSTS={}
for f in sorted(glob.glob(os.path.join(sys.argv[1],'*'))):
    try:raw=json.load(open(f))
    except Exception:continue
    if isinstance(raw,list):raw=json.loads(raw[0]['text'])
    for e in raw.get('edges',[]):
        n=e['node']
        if n.get('dueAt','')>='2026-09-20':POSTS[n['id']]=n
# merge with stored raw posts: pages may cover only a recent window (argv[2] = window start, ISO UTC)
RAW=jl(ST+'/raw.json',{});WIN=sys.argv[2] if len(sys.argv)>2 else ''
if WIN:
    for pid in [k for k,v in RAW.items() if v['dueAt']>=WIN and k not in POSTS]:del RAW[pid]
else:RAW={}
RAW.update(POSTS);json.dump(RAW,open(ST+'/raw.json','w'))
L=sorted(RAW.values(),key=lambda p:p['dueAt'])
print('posts',len(L))
# ---------- reschedule / change history
prev=jl(ST+'/due.json',None);hist=jl(ST+'/history.json',[])
cur={p['id']:p['dueAt'] for p in L}
PL={'instagram':'ig','facebook':'fb','linkedin':'li'}
def lab(p):
    t=next((l.strip() for l in p['text'].split('\n') if l.strip()),'')
    return t[:90] or ('Story' if not p['text'].strip() else '')
if prev is not None:
    stamp=NOW.strftime('%Y-%m-%d %H:%M')
    for p in L:
        if p['id'] in prev and prev[p['id']]!=p['dueAt'] and p['status']!='sent':
            hist.append({'t':'moved','pid':p['id'],'pl':PL[p['channelService']],'title':lab(p),'from':pkt(prev[p['id']]).strftime('%Y-%m-%d %H:%M'),'to':pkt(p['dueAt']).strftime('%Y-%m-%d %H:%M'),'seen':stamp})
        elif p['id'] not in prev:
            hist.append({'t':'added','pid':p['id'],'pl':PL[p['channelService']],'title':lab(p),'to':pkt(p['dueAt']).strftime('%Y-%m-%d %H:%M'),'seen':stamp,'cr':pkt(p['createdAt']).strftime('%Y-%m-%d %H:%M')})
    for pid,due in prev.items():
        if pid not in cur and due>NOW.strftime('%Y-%m-%d'):
            hist.append({'t':'removed','pid':pid,'from':pkt(due).strftime('%Y-%m-%d %H:%M'),'seen':stamp})
json.dump(cur,open(ST+'/due.json','w'));json.dump(hist,open(ST+'/history.json','w'))
MOVES=collections.defaultdict(list)
for h in hist:
    if h['t']=='moved':MOVES[h['pid']].append([h['from'],h['to'],h['seen']])
# ---------- group into content items
NAMES=jl(ROOT+'/reel_names.json',{})
OLD={'Rubiks_News_Tonight':'Rubiks News Tonight','Rubiks_Recipe':'The Recipe','Rubiks_Which_Number':'Which Number Pays the Bills?','Rubiks_Wild_Law_Firm_Owner':'The Wild Law Firm Owner'}
def kind(p):
    a=p['assets'];t=[x['type'] for x in a]
    if 'video' in t:return 'reel'
    if 'document' in t or len(a)>1:return 'carousel'
    if len(a)==1:
        im=a[0].get('image') or {}
        if im.get('height',0)>=1900 and not p['text'].strip():return 'story'
        return 'static'
    return 'text'
def akey(a):return key(a['thumbnail'] if a['type']=='document' else a['source'])
SRC={}
G=collections.OrderedDict()
for p in L:
    w=pkt(p['dueAt']);k=kind(p);pl=PL[p['channelService']]
    vv=next((x['source'].split('/')[-1] for x in p['assets'] if x['type']=='video' and 'github' in x['source']),'')
    base=(w.strftime('%Y-%m-%d %H:%M'),k,vv);n=0
    while base+(n,) in G and pl in G[base+(n,)]['p']:n+=1
    g=G.setdefault(base+(n,),{'d':w.strftime('%Y-%m-%d'),'t':w.strftime('%H:%M'),'k':k,'p':{},'img':[],'vid':None,'title':''})
    a=p['assets']
    for x in a:SRC[akey(x)]=(x['thumbnail'] if x['type']=='document' else x['source'],x['type'],x.get('thumbnail'))
    imgs=[akey(x) for x in a]
    if len(imgs)>len(g['img']) and not (pl=='li' and k=='carousel' and g['img']):g['img']=imgs
    pdf=None
    for x in a:
        if x['type']=='video' and 'github' in x['source']:
            g['vid']=x['source'];m=re.search(r'rubiks-reel-(\d+)',x['source'])
            if m:
                g['rn']=int(m.group(1));nm=NAMES.get(m.group(1))
                if nm:g['title']=f"Reel {m.group(1)}: {nm}"
            for o,nm in OLD.items():
                if o in x['source']:g['title']=nm
        if x['type']=='document':
            pdf=x['source']
            if x['document'].get('title'):g['title']=g['title'] or x['document']['title']
    alts=[x['image']['altText'] for x in a if x['type']=='image' and x.get('image',{}).get('altText')]
    g['p'][pl]={'st':p['status'],'sent':pkt(p['sentAt']).strftime('%b %-d, %-I:%M %p') if p.get('sentAt') else None,'via':p['via'],'mode':p['shareMode'],
      'text':p['text'],'n':len(a),'err':(p.get('error') or {}).get('message'),'alt':alts[:12],'pdf':pdf,'pid':p['id'],
      'cr':pkt(p['createdAt']).strftime('%Y-%m-%d %H:%M') if p.get('createdAt') else None,'mv':MOVES.get(p['id'],[]),
      'size':(lambda im:f"{im.get('width')}×{im.get('height')}")(a[0].get('image') or {}) if a and a[0]['type']=='image' else None}
for g in G.values():
    if not g['title']:
        txt=next((v['text'] for v in g['p'].values() if v['text'].strip()),'')
        g['title']=next((l.strip() for l in txt.split('\n') if l.strip()),'')[:110]
    if g['k']=='reel' and not g['title']:g['title']='Reel'
items=[g for g in G.values() if g['img']]
def mins(g):h,m=map(int,g['t'].split(':'));return h*60+m
feed=[g for g in items if g['k']!='story']
for g in items:
    if g['k']=='story' and not g['title']:
        c=[f for f in feed if f['d']==g['d'] and abs(mins(f)-mins(g))<=25]
        if c:g['title']='Story for: '+min(c,key=lambda f:abs(mins(f)-mins(g)))['title']
        else:
            alt=next((a for v in g['p'].values() for a in v['alt']),'')
            g['title']=('Story: '+alt[:90]) if alt else 'Story'
def phase(d):
    if d<='2026-10-24':return 'Days 1–30: FAQ answer bank'
    if d<='2026-10-31':return 'Days 31–37 + Halloween'
    if d<='2026-11-11':return 'Reel tests (clay, isometric, flat 2D)'
    if d<='2026-12-11':return '30-day plan: Nov 12 – Dec 11'
    return 'After Dec 11'
for i,g in enumerate(items):g['id']=i;g['ph']=phase(g['d'])
# ---------- images: cache (720px max) -> atlas (append-only, shelf packed)
OLDSHA=jl(ROOT+'/old_reel_shas.json',[])
def placeholder():
    im=Image.new('RGB',(720,900),(233,231,255));d=ImageDraw.Draw(im);d.text((260,440),'Image not available',fill=(98,95,153));return im
def fetch(k):
    p=f'{CACHE}/{k}.jpg'
    if os.path.exists(p):return Image.open(p).convert('RGB')
    u,t,th=SRC[k]
    try:
        if t=='video':
            ss='1.0' if any(s in u for s in OLDSHA) else '0.05'
            tmp='/tmp/_v.mp4';urllib.request.urlretrieve(u,tmp)
            subprocess.run(['ffmpeg','-v','error','-y','-ss',ss,'-i',tmp,'-frames:v','1','/tmp/_f.png'],check=True);im=Image.open('/tmp/_f.png').convert('RGB')
        else:
            tmp='/tmp/_i';urllib.request.urlretrieve(u,tmp);im=Image.open(tmp).convert('RGB')
        im.thumbnail((720,1280));im.save(p,quality=82);return im
    except Exception as e:
        print('image fail',k,u[:80],e);return None
AW,AH=3600,4096
SL=jl(ST+'/slides.json',{});AT=jl(ST+'/atlas.json',{'n':0,'shelves':[]})
changed=set();missing=[]
def atlas_img(i):
    p=f'{OUT}/a/{i}.jpg'
    return Image.open(p).convert('RGB') if os.path.exists(p) else Image.new('RGB',(AW,AH),(233,231,255))
open_img={}
def place(k):
    if k in SL:return SL[k]
    im=fetch(k)
    if im is None:
        missing.append(k)
        if '_placeholder' in SL:return SL['_placeholder']  # one shared tile, so missing images do not grow the atlas
        im=placeholder();k='_placeholder'
    w,h=im.size
    if AT['n']==0:AT['n']=1;AT['shelves']=[]
    a=AT['n']-1;spot=None
    for s in AT['shelves']:
        if s['h']==h and s['x']+w<=AW:spot=s;break
    if spot is None:
        y=sum(s['h'] for s in AT['shelves'])
        if y+h>AH:AT['n']+=1;a=AT['n']-1;AT['shelves']=[];y=0
        spot={'y':y,'h':h,'x':0};AT['shelves'].append(spot)
    x,y=spot['x'],spot['y'];spot['x']+=w
    if a not in open_img:open_img[a]=atlas_img(a)
    open_img[a].paste(im,(x,y));changed.add(f'a/{a}.jpg')
    r=[a,x,y,w,h]
    SL[k]=r
    return r
COV={}
# state/art.json: first image key -> thumbnail/strip already published on the artifact (cv/, k/, st/), used when
# Buffer's image host cannot be reached. Keyed by image, so a post whose image changes in Buffer drops it.
ART=jl(ST+'/art.json',{});kept=0
for g in items:
    COV[g['id']]=g['img'][0];ar=ART.get(g['img'][0])
    if ar and not all(k in SL for k in g['img']) and any(fetch(k) is None for k in g['img'][:1]):
        g.update(ar);kept+=1;continue
    g['sl']=[place(k) for k in g['img']]
for a,im in open_img.items():im.save(f'{OUT}/a/{a}.jpg',quality=80,optimize=True)
json.dump(SL,open(ST+'/slides.json','w'));json.dump(AT,open(ST+'/atlas.json','w'))
# ---------- month sprites of covers (4:5 crops)
bym=collections.defaultdict(list)
for g in items:bym[g['d'][:7]].append(g)
for m,gs in bym.items():
    rows=math.ceil(len(gs)/12);sh=Image.new('RGB',(3360,rows*350),(233,231,255))
    for i,g in enumerate(gs):
        g['si']=i;p=f"{CACHE}/{COV[g['id']]}.jpg"
        c=Image.open(p).convert('RGB') if os.path.exists(p) else placeholder()
        w,h=c.size;th=int(w*1.25)
        if h>th:c=c.crop((0,(h-th)//2,w,(h-th)//2+th))
        sh.paste(c.resize((280,350),Image.LANCZOS),((i%12)*280,(i//12)*350))
    p=f'{OUT}/s/{m}.jpg';old=fh(p);sh.save(p,quality=80,optimize=True)
    if fh(p)!=old:changed.add(f's/{m}.jpg')
for g in items:del g['img']
data={'meta':{'updated':NOW.strftime('%Y-%m-%d %H:%M'),'AW':AW,'AH':AH,'history':hist[-400:]},'posts':items}
p=f'{OUT}/data/posts.json';old=fh(p);json.dump(data,open(p,'w'),separators=(',',':'))
if fh(p)!=old:changed.add('data/posts.json')
for f in glob.glob(ROOT+'/web/**/*',recursive=True):
    if os.path.isfile(f):
        rel=os.path.relpath(f,ROOT+'/web');dst=f'{OUT}/{rel}';os.makedirs(os.path.dirname(dst),exist_ok=True)
        if fh(dst)!=fh(f):shutil.copy(f,dst);changed.add(rel)
json.dump(sorted(changed),open(OUT+'/changed.json','w'))
print('items',len(items),'atlases',AT['n'],'changed',len(changed),'missing images',len(missing),'kept published art',kept)
