"""Stage 1. Only registered, horizontal, top-populated panel assemblies."""
import math,json
from functools import lru_cache
import numpy as np
from build123d import import_step,GeomType
from eda import digest,read_design

@lru_cache(maxsize=40)
def load_step(file,sha):
    shape=import_step(file)
    if not shape.solids() or not shape.is_valid or not shape.volume>0:
        raise ValueError(f'{file.name} 无有效实体')
    return shape

def sections(shape):
    nodes=shape.children or [shape]
    if len({n.label for n in nodes})!=len(nodes):raise ValueError('同级 STEP 组件重名')
    return {s.label:s for s in nodes}

def match_circle(s,xy,diameter,z):
    choices=[(e.arc_center.X,e.arc_center.Y,e.radius*2) for e in s.edges()
             if e.geom_type==GeomType.CIRCLE and abs(e.arc_center.Z-z)<.002]
    if not choices:raise ValueError(f'{s.label} 没有可核对的孔')
    return min(choices,key=lambda h:math.dist(h,(*xy,diameter)))

def fit(src,dst):
    a,b=np.asarray(src,float),np.asarray(dst,float)
    if a.shape!=b.shape or a.shape[1]!=3 or len(a)<3 or not np.isfinite([a,b]).all():
        raise ValueError('配准点格式无效')
    x,y=a[:,:2],b[:,:2]
    if min(np.linalg.matrix_rank(v-v.mean(0),tol=1e-6) for v in (x,y))<2:
        raise ValueError('基准点共线')
    u,_,vt=np.linalg.svd((x-x.mean(0)).T@(y-y.mean(0)))
    R=np.eye(3);R[:2,:2]=(u@vt).T
    if np.linalg.det(R)<0:raise ValueError('基准点发生镜像或板面翻转')
    t=b.mean(0)-R@a.mean(0)
    return R,t

def inspect(c,base,out,info):
    issues=info['issues']
    def require(valid,reason):
        if not valid:issues.append(reason)
    project=(base/c['project']).resolve()
    board=read_design(project)
    info['board']=board
    if c['unit']!='mm':raise ValueError('装配坐标必须以 mm 声明')
    cap=json.loads((out/'capture.json').read_text(encoding='utf8'))
    eda_file=out/'eda.step'
    if cap['source']!=board['source'] or cap['uuid']!=board['uuid'] or cap['step_hash']!=digest(eda_file):
        raise ValueError('工程或导出文件版本变化，须重新运行 eda.py')
    require(cap['drc'] is True,'EDA DRC 未通过')
    info['nets']=cap['nets']
    paths={k:(base/v).resolve() for k,v in c['files'].items()}
    paths['native']=eda_file
    info['sha256']={k:digest(f) for k,f in paths.items()}
    g={k:load_step(f,info['sha256'][k]) for k,f in paths.items()}
    native=g['native'];models=sections(g['pcba'])
    refs=board['components']
    require(set(refs)==set(c['required'])=={i[0] for i in cap['parts']}
            and len(cap['parts'])==len(refs),'工程、CLI 与声明位号不一致')
    for ref,x,y,l,r in cap['parts']:
        p=refs[ref]
        require(math.dist(p['xy'],[x*.0254,y*.0254])<.005 and l==p['layer']==1 and
                r==p['angle']==0,ref+' 坐标、层或方向不匹配当前包络')
    body=[s for k,s in models.items() if k.startswith('PCB_')]
    if len(body)!=1 or len(native.solids())!=1:raise ValueError('本版要求一个裸板实体')
    body=body[0]; bb=body.bounding_box(); nb=native.bounding_box()
    require(len(body.solids())==1 and abs(native.volume-body.volume)<.001 and
            math.dist(nb.size,bb.size)<.001,'简化装配与原生板体不一致')
    info['native_size_mm']=list(nb.size)
    require(math.dist(board['size'],list(nb.size)[:2])<.05 and abs(board['thickness']-bb.size.Z)<.005,
            '板框或叠层厚度不一致')
    require(set(models)-{body.label}<=set(refs),'装配中存在工程未登记的器件')
    info['models']={}
    for ref,p in refs.items():
        spec=c['models'].get(ref,{})
        s=models.get(ref)
        h=spec.get('height_mm')
        if s is None or not s.volume>0 or not h or not math.isfinite(h) or h<=0:
            issues.append(f'{ref} 缺少三维实体或高度')
            continue
        bounds=s.bounding_box()
        # A declared envelope may overestimate height, but may not hide geometry.
        require(bounds.max.Z-bb.max.Z<=h+.01 and bounds.min.Z>=bb.max.Z-.01 and
                all(lo-.01<=v<=hi+.01 for lo,v,hi in zip(bounds.min,p['xy'],bounds.max)),
                ref+' 包络与位号位置、高度或板面不符')
        info['models'][ref]=dict(xy=p['xy'],height_mm=h,source=spec['source'],
                                 step_bounds=[list(bounds.min),list(bounds.max)])
    mounting=c['mounting'];axes=mounting['axes'];d=mounting['bore_d']
    raw=board['holes'];check=c['check'];tol=check['fixture_threshold_mm']
    if not 0<tol<=.1:raise ValueError('校核容差须在 (0,0.1] mm')
    if len(raw)!=len(axes) or len(raw)!=len(cap['pads']):raise ValueError('安装孔数量不一致')
    located={};used=set();info['holes']={}
    for label,xy in axes.items():
        pad=min(raw,key=lambda p:math.dist(xy,p['xy']))
        require(pad['id'] not in used and math.dist(xy,pad['xy'])<=tol and
                abs(d-pad['diameter'])<=.005,label+' 缺孔或孔径、坐标错误')
        used.add(pad['id'])
        require(any(h[0]=='ROUND' and math.dist(pad['xy'],[x*.0254,y*.0254])<.005
                    and abs(h[1]*.0254-d)<.005 for x,y,h in cap['pads']),label+' 与 CLI 有差异')
        n=match_circle(native,pad['xy'],d,nb.max.Z)
        m=match_circle(body,xy,d,bb.max.Z)
        require(math.dist(n,(*pad['xy'],d))<.005 and math.dist(m,(*xy,d))<.005,label+' 的 STEP 孔位不符')
        located[label]=[*n[:2],nb.max.Z]
        info['holes'][label]=dict(pad=pad['id'],eda_xy=pad['xy'],step_xyz=located[label],diameter=n[2])
    ids=list(c['targets']);ind=check['id']
    if ind in ids:raise ValueError('校核点不能参与拟合')
    R,t=fit([located[k] for k in ids],list(c['targets'].values()))
    residuals={}
    for k,dst in {**c['targets'],ind:check['xyz']}.items():
        err=math.dist(R@located[k]+t,dst);residuals[k]=err
        require(err<=tol,f'{k} 偏差 {err:.4f} mm 超出 {tol:g} mm')
    for label,xy in axes.items():
        require(math.dist(R@located[label]+t,[*xy,bb.max.Z])<=tol,label+' 对齐后与装配坐标不符')
    info['registration']=dict(rotation=R.tolist(),translation_mm=t.tolist(),normal=[0,0,1],
                              references=ids,independent=ind,residuals_mm=residuals,tolerance_mm=tol)
    return g
