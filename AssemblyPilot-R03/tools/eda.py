"""Generate a fresh offline EPRJ3 from board.json. Do not run on an open project."""
from board import ROOT,OUT,parts,holes,W,H
import json,hashlib,time,datetime,sys
T=ROOT/'tools'/'layers.json'
cfg=json.loads(T.read_text(encoding='utf8'))
board=json.loads((OUT/'board.json').read_text());assert board['parts']==parts
dest=OUT/'PanelR03'
if dest.exists(): raise FileExistsError('Generate from an empty stage0/PanelR03 destination in a separate work copy.')
def uid(s):return hashlib.sha256(('AP.panel.R03.x1.'+s).encode()).hexdigest()[:16]
def js(obj):return json.dumps(obj,separators=(',',':'),ensure_ascii=False)
stamp=int(time.time()*1000)
def emit(k,b,id=None):
 global seq
 seq+=1;h=dict(type=k,ticket=seq)
 if k!='DOCHEAD':h['id']=id or uid(str(seq))
 lines.append(js(h)+'||'+js(b)+'|');return h.get('id')
def head(typ,key,meta):
 emit('DOCHEAD',dict(docType=typ,client=uid('client'),uuid=uid(key),updateTime=stamp,version=str(stamp),editVersion='4.1.128',user={}))
 emit('META',meta,'META')
def save(rel):
 f=dest/rel;f.parent.mkdir(parents=True,exist_ok=True)
 f.write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
def mm(v):return round(v/.0254,5)
def xy(x,y):return dict(x=mm(x),y=mm(y))
def comp(k,**kv):return dict(groupId=0,locked=False,zIndex=k,**kv)
def attr(pid,k,v,x=None,y=None,size=10,show=False,align='LEFT_BOTTOM',**extra):
 return emit('ATTR',dict(parentId=pid,key=k,value=v,x=x,y=y,rotation=0,color=None,fillColor=None,fontFamily=None,fontSize=size,fontWeight=False,italic=False,underline=False,align=align,keyVisible=False,valueVisible=show,zIndex=seq,locked=False,yAxisDirection='up',**extra))
def pa(pid,key,v,x=None,y=None,show=False,id=None):
 return emit('ATTR',comp(seq,parentId=pid,key=key,value=v,layerId=3,x=x,y=y,keyVisible=False,valueVisible=show,fontFamily='default',fontSize=40,strokeWidth=6,bold=False,italic=False,origin='CENTER_MIDDLE',angle=0,reverse=False,expansion=0,mirror=False),id)
def symatt(pid,k,v,x=None,y=None,show=False,align='LEFT_BOTTOM'):
 attr(pid,k,v,x,y,8,show,align,partId=pn,groupId='',strikeout=False,version='2.0')
def poly(path,layer=3,width=5):
 emit('POLY',comp(seq,netName='',layerId=layer,width=width,path=path,polyType='NORMAL'))
def rect(x,y,w,h,layer=3):
 a,b,c,d=map(mm,[x-w/2,y-h/2,x+w/2,y+h/2]);poly([a,b,'L',c,b,c,d,a,d,a,b],layer)
boardid=uid('board')
seq=0;lines=[]
head('SCH','sch',dict(title='Panel',source='',board=boardid,zIndex=None))
save('sch/Panel/Panel.ecfg')
seq=0;lines=[]
def coords(p):
 n=len(p['pins']);rows=(n+1)//2
 for j,a in enumerate(p['pins']):
    sign=-1 if j<rows else 1
    yield a,sign*75,10*(rows-1)-20*(j%rows),sign
def pad(a,id,plated=True):
 slot=a.get('name','').startswith('MP')
 d=mm(a['d']);o=mm(a['od'])
 emit('PAD',comp(seq,netName='',layerId=12,num=a['num'],centerX=mm(a['x']),centerY=mm(a['y']),padAngle=0,hole=dict(holeType='SLOT',width=d,height=mm(2.2)) if slot else dict(holeType='ROUND',width=d,height=d),defaultPad=dict(padType='ELLIPSE',width=o,height=o),specialPad=[],padOffsetX=0,padOffsetY=0,relativeAngle=90 if slot else 0,plated=plated,padType='NORMAL',topSolderExpansion=None,bottomSolderExpansion=None,topPasteExpansion=None,bottomPasteExpansion=None,connectMode=None,spokeSpace=None,spokeWidth=None,spokeAngle=None,padLen=0),id)
nc={}
for r,p in parts.items():
 title='AP_'+r+'_'+p['name'];pn=title+'.1';designator=r.rstrip('1234567890')+'?'
 head('SYMBOL','s'+r,dict(title=title,description=p['name'],tags=[],docType=2,source=''))
 emit('CANVAS',dict(originX=0,originY=0,yAxisDirection='up'),'CANVAS')
 height=10*((len(p['pins'])+1)//2)+5
 emit('PART',dict(BBOX=[-60,-height,60,height],title=pn),pn)
 symatt('','Symbol',title);symatt('','Designator',designator)
 emit('RECT',dict(partId=pn,groupId='',locked=False,zIndex=seq,dotX1=-60,dotY1=height,dotX2=60,dotY2=-height,radiusX=0,radiusY=0,rotation=0,strokeColor=None,strokeStyle=None,fillColor=None,strokeWidth=None,fillStyle=None,yAxisDirection='up'))
 for a,x,y,sign in coords(p):
    i=emit('PIN',dict(partId=pn,groupId='',locked=False,zIndex=seq,display=True,x=x,y=y,length=15,rotation=0 if sign<0 else 180,color=None,pinShape='NONE',noConnect=not bool(a['net']),yAxisDirection='up'))
    if not a['net']:nc[r,a['num']]=i
    symatt(i,'Pin Name',a['name'],sign*55,y-4,True,'LEFT_BOTTOM' if sign<0 else 'RIGHT_BOTTOM')
    symatt(i,'Pin Number',a['num'],sign*68,y+1,True,'CENTER_BOTTOM')
    symatt(i,'Pin Type','Undefined',x,y)
 head('FOOTPRINT','f'+r,dict(title=title,tags=[],source='',description=p['name']))
 for kind,id,b in cfg:
    if kind in ('CANVAS','LAYER','ACTIVE_LAYER','LAYER_PHYS'):emit(kind,b,id)
 for a in p['pins']:pad(a,'e'+a['num'])
 rect(0,0,p['w'],p['h'],48)
 # Polarity and pin grids are carried by copper pads, not a guessed silkscreen orientation.
 pa('','Footprint',title,id='e90')
 head('DEVICE','d'+r,dict(title=title,tags=[],source='',images=[],attributes={'Symbol':uid('s'+r),'Footprint':uid('f'+r),'Designator':designator,'Name':p['name'],'Value':p['name'],'Add into BOM':'yes','Convert to PCB':'yes'},description='AssemblyPilot R0.3'))
library=lines[:];libseq=seq
head('SCH_PAGE','page',dict(title='P1',schematic=uid('sch'),source='',zIndex=1))
emit('CANVAS',dict(originX=0,originY=0,yAxisDirection='up'),'CANVAS')
def note(x,y,s,sz=11):
 emit('TEXT',dict(x=x,y=y,rotation=0,color=None,fontFamily=None,fontSize=sz,strikeout=False,fontWeight=True,italic=False,underline=False,align='LEFT_BOTTOM',value=s,fillColor=None,zIndex=seq,yAxisDirection='up'))
note(60,840,'AssemblyPilot   /   ROOM PANEL     R0.3     •     USB-C  /  3V3 logic     •     ENGINEERING SAMPLE',20)
note(60,808,'01    CONTROLLER                               02    DISPLAY + SENSING                       03    USER INPUT',14)
locs=dict(U1=(180,690),J1=(620,690),J2=(620,520),ENC1=(1100,690),SW1=(1100,520),C1=(180,510),C2=(180,405),R1=(180,285),R2=(620,285),R3=(1100,285),R4=(620,405),R5=(180,175),R6=(620,175),R7=(1100,175),R8=(180,70),C3=(620,70),R9=(1100,70))
for r,p in parts.items():
 x,y=locs[r];title='AP_'+r+'_'+p['name']
 c=emit('COMPONENT',dict(partId=title+'.1',x=x,y=y,rotation=0,isMirror=False,attrs=dict(Footprints='[]',Devices='[]',DeviceName=None,FootprintName=None,pinClass={},differentialPairClass={},Symbols='[]'),zIndex=seq,yAxisDirection='up'))
 for k,v in {'Symbol':uid('s'+r),'Device':uid('d'+r),'Unique ID':uid('u'+r),'Add into BOM':'yes','Convert to PCB':'yes','Footprint':uid('f'+r),'Value':p['name']}.items():attr(c,k,v)
 hy=10*((len(p['pins'])+1)//2)+5
 attr(c,'Designator',r,x-60,y+hy+5,12,True);attr(c,'Name',p['name'],x-60,y-hy-19,10,True)
 for a,dx,dy,sign in coords(p):
    net=a['net'];xx,yy=x+dx,y+dy
    if not net:
        attr(c+'-'+nc[r,a['num']],'NO_CONNECT','yes',xx,yy,None,True);continue
    w=emit('WIRE',dict(zIndex=seq))
    emit('LINE',dict(fillColor=None,fillStyle=None,strokeColor=None,strokeStyle=None,strokeWidth=None,startX=xx,startY=yy,endX=xx+sign*80,endY=yy,lineGroup=w,yAxisDirection='up'))
    attr(w,'NET',net,xx+sign*40,yy,9,True,'CENTER_BOTTOM')
note(60,-20,'HS180S10B CN1 ONLY | FSO NC | FCS HIGH | BL via R8 | AM2320 FRONT TOWARD -Y',12)
note(60,-44,'USB +Y | D9 BOOT and VUSB NC | D6/D7 dedicated to display | serial logs via USB only',11)
save('sch/Panel/P1.esch2')
lines=library;seq=libseq
head('PCB','pcb',dict(title='Panel',parent='',source='',board=boardid,zIndex=None))
for k,id,b in cfg:emit(k,b,id)
for n in sorted({a['net'] for p in parts.values() for a in p['pins'] if a['net']}):
 emit('NET',dict(netType=None,specialColor=None,retLine=True,differentialName=None,isPositiveNet=False,equalLengthGroupName=None),js(['NET',n]))
rect(W/2,H/2,W,H,11)
def silk(x,y,t,fs=40):
 emit('STRING',comp(seq,layerId=3,text=t,fontFamily='default',fontSize=fs,strokeWidth=6,bold=0,italic=0,origin='CENTER_MIDDLE',angle=0,reverse=False,expansion=0,mirror=False,**xy(x,y)))
for label,(x,y) in holes.items():
 pad(dict(num='',x=x,y=y,d=2.9,od=2.9),uid(label),False)
 poly(['CIRCLE',mm(x),mm(y),mm(3.25)],3,6.5)
 silk(x+(5 if x<50 else -5),y,label)
silk(25,35,'AP / ROOM',78);silk(25,31,'PANEL   R0.3',50)
silk(59,44.43,'1 GND');silk(59,21.57,'10 FCS');silk(32,3,'1 VDD');silk(37,8.5,'FRONT -Y');silk(65,54,'+');silk(82,64,'USB +Y');silk(71,64,'D0');silk(25,27,'3V3    110 x 66',40);silk(92,24,'A  C  B');silk(25,22,'CN1 ONLY >')
for r,p in parts.items():
 c=uid('p'+r);x,y=p['x'],p['y'];title='AP_'+r+'_'+p['name']
 emit('COMPONENT',comp(-1,partitionId='',layerId=1,angle=0,attrs={'Unique ID':uid('u'+r),'Reuse Block':'','Group ID':'','Channel ID':'$1I'+str(list(parts).index(r)+1),'DeviceName':js(dict(name=title,source='',uuid=uid('d'+r)))},pinSwap=False,pinSwapInfo={c+'e'+a['num']:dict(pinClass='',differentialPairClass='') for a in p['pins']},footprintPrimitives=True,**xy(x,y)),c)
 for a in p['pins']:
    emit('PAD_NET',dict(partitionId='',padNet=a['net'],padLen=None,propagationDelay=None,attrsMap={}),js(['PAD_NET',c,a['num'],'e'+a['num']]))
 pa(c,'Footprint',uid('f'+r),id=c+'e90');pa(c,'Device',uid('d'+r),id=c+'e0')
 tx,ty=dict(U1=(82,60),J1=(61.5,33),J2=(36,11),SW1=(92,7.7),ENC1=(92,39),C1=(60,48),C2=(68,57),C3=(24,10),R7=(55,36.5),R8=(74,19.6),R9=(74,28.3),R3=(76,33),R5=(59,6),R6=(59,10)).get(r,(x-6.5,y))
 pa(c,'Designator',r,mm(tx),mm(ty),True,id=c+'e91')
for net,layer,x,y,u,v,width in board['traces']:
 emit('LINE',comp(-1,partitionId='',netName=net,layerId=layer+1,startX=mm(x),startY=mm(y),endX=mm(u),endY=mm(v),width=mm(width)))
for net,x,y in board['vias']:
 emit('VIA',dict(partitionId='',groupId=0,netName=net,ruleName='',centerX=mm(x),centerY=mm(y),holeDiameter=mm(.35),viaDiameter=mm(.8),viaType='NORMAL',topSolderExpansion=None,bottomSolderExpansion=None,locked=False,unusedInnerLayers=[],propagationDelay=0))
for layer in (1,2):
 emit('POUR',comp(-1,partitionId='',netName='GND',layerId=layer,width=.2,name=f'GND_L{layer}',order=layer,
     path=[['R',mm(10),mm(65.25),mm(90),mm(64.5),0,0]],pourType=dict(pourType='SOLID',fineness=8),keepIsland=False))
save('pcb/Panel.epcb2')
common=dict(source='',version=str(stamp),updateTime=stamp)
def item(key,**fields):return {uid(key):dict(uuid=uid(key),**fields)}
profile=dict(boards=item('board',title='Panel',zIndex=1),schematics=item('sch',name='Panel',board=boardid,**common),sheets=item('page',title='P1',schematic_uuid=uid('sch'),zIndex=1,**common),pcbs=item('pcb',title='Panel',board=boardid,parent_uuid='',**common),panels={},blockSymbols={},simSchematics={},simulations={})
tm=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
proj=dict(name='PanelR03',created_at=tm,updated_at=tm,content='AssemblyPilot panel R0.3 / ENGINEERING REVIEW',archive=False,cbb_project=0,thumb='',ticket=1,g_ticket=1,boards=[],block_symbol_attrs_groups={},default_sheet='',branch_uuid='',pcb_count=1,format='folder',profile=profile,config=dict(defaultSheet='',settings={}))
(dest/'PanelR03.eprj3').write_text(json.dumps(proj,indent=2),encoding='utf8')

