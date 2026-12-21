"""Continuous translation for Z-prismatic STEP solids.

Split only at real topology heights, then sweep whole cross-sections (including
holes) in XY, or extend each slab in Z. No time sampling. Bound arc error and
treat unresolved margins as indeterminate. No claims for curved motion.
"""
import math
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from build123d import GeomType,Plane
from manifold3d import CrossSection as CS, OpType

SAG=.002
GUARD=.008
EPS=1e-6

@dataclass(frozen=True,eq=False)
class Slab:
    z0:float
    z1:float
    shape:CS
    def move(self,x=0,y=0):
        return Slab(self.z0,self.z1,self.shape.translate((x,y)))

@dataclass(frozen=True)
class Part:
    name:str
    layers:tuple
    def move(self,x=0,y=0):
        return Part(self.name,tuple(l.move(x,y) for l in self.layers))

def union(shapes):
    return CS.batch_boolean(shapes,OpType.Add) if shapes else CS()

def contour(w):
    points=[];last=None
    for e in w.order_edges():
        a=tuple(e.position_at(0))[:2];end=tuple(e.position_at(1))[:2]
        if last is not None and math.dist(last,a)>EPS:raise ValueError('截面边线不连续')
        if e.geom_type==GeomType.LINE:points.append(a)
        elif e.geom_type==GeomType.CIRCLE:
            r=e.radius
            count=max(4,math.ceil(e.length/r/(2*math.acos(1-min(SAG/r,.01)))))
            # Parameterize the oriented circular edge using its midpoint.
            center=np.array(tuple(e.arc_center)[:2])
            d=np.array(a)-center;m=np.array(tuple(e.position_at(.25))[:2])-center
            direction=1 if d[0]*m[1]-d[1]*m[0]>0 else -1
            start=math.atan2(d[1],d[0])
            angles=start+np.arange(count)*(direction*e.length/r/count)
            points.extend(center+r*np.column_stack([np.cos(angles),np.sin(angles)]))
        else:raise ValueError('截面含未支持的曲线')
        last=end
    if math.dist(points[0],last)>EPS:raise ValueError('开放轮廓')
    return np.array(points,dtype=float)

@lru_cache(maxsize=120)
def layers(s):
    slabs=[]
    for solid in s.solids():
        for face in solid.faces():
            if face.geom_type==GeomType.PLANE:
                z=abs(face.normal_at().Z)
                ok=min(z,1-z)<1e-8
            elif face.geom_type==GeomType.CYLINDER:ok=abs(face.axis_of_rotation.direction.Z)>1-1e-9
            else:ok=False
            if not ok:raise ValueError(f'{s.label} 存在非竖直拉伸曲面，本版需复核')
        zs=sorted(set(round(v.Z,7) for v in solid.vertices()))
        if len(zs)<2:raise ValueError('高度信息不足')
        for lo,hi in zip(zs,zs[1:]):
            cut=solid.intersect(Plane.XY.offset((lo+hi)*.5))
            if not cut:raise ValueError('截面提取失败')
            profile=union([CS.even_odd([contour(w) for w in f.wires()]) for f in cut.faces()])
            if profile.is_empty():raise ValueError('空截面')
            slabs.append(Slab(lo,hi,profile))
    if not slabs:raise ValueError(s.label+' 缺少有效实体')
    v=sum(l.shape.area()*(l.z1-l.z0) for l in slabs)
    if abs(v-s.volume)>.005*max(1,s.volume):raise ValueError(s.label+' 截面体积核对失败')
    return tuple(slabs)

def piece(name,s):return Part(name,layers(s))

@lru_cache(maxsize=256)
def sweep_xy(layer,dx,dy):
    # The union of the initial region and the parallelograms swept by
    # every boundary edge covers every point reached during translation.
    if dx==dy==0:return layer.shape
    vec=np.array([dx,dy]);strips=[layer.shape,layer.shape.translate(vec)]
    for p in layer.shape.to_polygons():
        a=p;b=np.roll(p,-1,axis=0)
        cross=(b[:,0]-a[:,0])*dy-(b[:,1]-a[:,1])*dx
        # skip edges parallel to motion
        for i in np.flatnonzero(abs(cross)>1e-10):
            ring=np.array([a[i],b[i],b[i]+vec,a[i]+vec])
            strips.append(CS(ring if cross[i]>0 else ring[::-1].copy()))
    return union(strips)

@lru_cache(maxsize=1024)
def offset(region,d):
    return region.offset(d)

def interval(l,r):return min(l[1],r[1])-max(l[0],r[0])

def overlap(a,b,delta=(0,0,0),touch=False):
    """Bounds from final pose to declared starting offset. Returns first witness."""
    dx,dy,dz=delta
    if dz and (dx or dy):raise ValueError('本版仅接受平面平移或竖直平移')
    uncertain=None
    for l in a.layers:
        lx,ly,hx,hy=l.shape.bounds()
        for r in b.layers:
            z=interval((l.z0+min(0,dz),l.z1+max(0,dz)),(r.z0,r.z1))
            if z < -GUARD or touch and abs(z)<=EPS:continue
            x,y,u,v=r.shape.bounds()
            sx=interval((lx+min(0,dx),hx+max(0,dx)),(x,u))
            sy=interval((ly+min(0,dy),hy+max(0,dy)),(y,v))
            if min(sx,sy)<-GUARD or touch and (abs(sx)<=EPS or abs(sy)<=EPS):continue
            sweep=sweep_xy(l,dx,dy)
            area=(sweep^r.shape).area()
            if area>1e-8 and z>EPS and (offset(sweep,-SAG*1.1)^offset(r.shape,-SAG*1.1)).area()>1e-9:
                return dict(moving=a.name,obstacle=b.name,state='blocked',area_mm2=round(area,5),
                            bounds_xy=list((sweep^r.shape).bounds()),
                            z_range=[max(l.z0+min(0,dz),r.z0),min(l.z1+max(0,dz),r.z1)])
            if (offset(sweep,GUARD)^r.shape).area()>1e-8:
                if touch and abs(area)<1e-9 and (offset(sweep,EPS)^r.shape).area()>1e-9:continue
                uncertain=dict(moving=a.name,obstacle=b.name,state='review',reason='接触或间隙处于几何误差边界')
    return uncertain

@lru_cache(maxsize=6000)
def path(a,b,delta,contact=False):
    tests=[('起点',delta),('终点',(0,0,0)),('途中',delta)]
    pending=None
    for where,d in tests:
        if where=='起点':
            dx,dy,dz=d
            start=Part(a.name,tuple(Slab(l.z0+dz,l.z1+dz,l.shape.translate((dx,dy))) for l in a.layers))
            hit=overlap(start,b,touch=contact)
        else:hit=overlap(a,b,d,contact)
        if hit:
            if hit['state']=='blocked':return dict(phase=where,**hit)
            pending=dict(phase=where,**hit)
    return pending
