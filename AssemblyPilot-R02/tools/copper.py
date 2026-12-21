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
        contacts=[]
        for island in copper.decompose():
            hits=[xy for xy in vias if (CS.circle(.4,64).translate(xy)^island).area()>.49]
            if not hits:
                raise ValueError('存在未覆盖地过孔的覆铜分区')
            contacts.append(dict(area_mm2=round(island.area(),4),via_centers_mm=hits))
        if sorted(xy for group in contacts for xy in group['via_centers_mm'])!=sorted(vias):
            raise ValueError('地过孔未全部落入当前层覆铜')
        checks[layer]=contacts
    return checks
