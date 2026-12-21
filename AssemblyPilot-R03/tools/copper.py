"""Reader for the linear, metric G36 polygons of this EDA export only."""
import re
from manifold3d import CrossSection as CS


def planes(archive):
    for layer in ('TopLayer.GTL','BottomLayer.GBL'):
        text=archive.read('Gerber_'+layer).decode('ascii')
        if not all(tag in text for tag in ('%FSLAX45Y45*%','%MOMM*%')) or '%LPC' in text:
            raise ValueError('当前仅支持正片公制 4.5 坐标')
        regions=[]
        for data in re.findall(r'G36\*(.*?)G37\*',text,re.S):
            points=[]
            for line in data.strip().splitlines():
                match=re.fullmatch(r'G01X(\d+)Y(\d+)D0([12])\*',line)
                if not match or match[3]!=('1' if points else '2'):
                    raise ValueError('未支持的 Gerber 区域')
                points.append((int(match[1])/1e5,int(match[2])/1e5))
            regions.append(points)
        if not regions or len(regions)!=text.count('G36*'):
            raise ValueError('Gerber 缺区')
        yield layer,regions


def check_planes(archive,board):
    checks={}
    vias=[(x,y) for net,x,y in board['vias'] if net=='GND']
    for layer,regions in planes(archive):
        copper=CS()
        for region in regions:
            copper=copper+CS.even_odd([region])
        # G36 alone excludes thermal relief spokes. Reconstruct GND connectivity
        # using the exported D11 strokes, verified pad flashes and routed copper.
        raw=archive.read('Gerber_'+layer).decode('ascii')
        assert '%ADD11C,0.254*%' in raw and '%ADD20C,0.8*%' in raw
        spokes=raw.split('G04 Copper Start*')[1].split('G04 Copper End*')[0].split('G54D11*')[1]
        def stroke(a,b,w):
            return CS.batch_hull([CS.circle(w/2,64).translate(q) for q in [a,b]])
        additions=[]
        pads=[(round(p['x']+q['x'],4),round(p['y']+q['y'],4),q['od']) for p in board['parts'].values() for q in p['pins'] if q['net']=='GND']
        for x,y,d in pads:
            assert f'X{round(x*1e5)}Y{round(y*1e5)}D03*' in raw
            additions.append(CS.circle(d/2,128).translate((x,y)))
        for line in spokes.strip().splitlines():
            m=re.fullmatch(r'G01X(\d+)Y(\d+)D0([12])\*',line);assert m,line
            pt=tuple(int(t)/1e5 for t in m.groups()[:2])
            if m[3]=='1':
                assert any(start==(x,y) for x,y,_ in pads)
                additions.append(stroke(start,pt,.254))
            start=pt
        for n,l,x,y,u,v,w in board['traces']:
            if n=='GND' and l==int(layer.startswith('Bottom')):additions.append(stroke((x,y),(u,v),w))
        for x,y in vias:
            assert f'X{round(x*1e5)}Y{round(y*1e5)}D03*' in raw
        for item in additions:copper=copper+item
        contacts=[]
        for island in copper.decompose():
            hits=[xy for xy in vias if (CS.circle(.4,64).translate(xy)^island).area()>.49]
            pth=[(x,y) for x,y,d in pads if (CS.circle(d/2,64).translate((x,y))^island).area()>.1]
            if not hits and not pth:raise ValueError(('孤立铜区',layer,island.bounds(),island.area()))
            contacts.append(dict(area_mm2=round(island.area(),4),via_centers_mm=hits,pth=pth))
        assert sorted(q for group in contacts for q in group['via_centers_mm'])==sorted(vias)
        assert sorted(q for group in contacts for q in group['pth'])==sorted((x,y) for x,y,d in pads)
        checks[layer]=contacts
    # Traverse common plated holes and vias on both sides back to U1 GND.
    reached={(89.62,61.58)}
    nodes=[set(c['pth']+c['via_centers_mm']) for groups in checks.values() for c in groups]
    for _ in nodes:
        for node in nodes:
            if reached.intersection(node):reached.update(node)
    assert all(n<=reached for n in nodes),'地铜跨层不连通'
    return checks
