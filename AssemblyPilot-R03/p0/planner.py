"""Rigid translations, tool access, exhaustive ordering and service checks for R0.3."""
from itertools import combinations, permutations
from math import dist, isfinite
from intake import match_circle, sections
from sweep import Part, Slab, path, piece

UP = (0, 0, 100)
ZERO = (0, 0, 0)


def state(hits):
    return 'blocked' if any(hit['state']=='blocked' for hit in hits) else 'review' if hits else 'clear'


def circle(shape, xy, diameter, height):
    found = match_circle(shape, xy, diameter, height)
    if dist(found, (*xy, diameter)) > .005:
        raise ValueError(f'{shape.label} 的同轴位置或直径与标称值不符，目标 {xy} Ø{diameter}')
    return found


def check_mounts(geometry, mounting, info):
    axes = mounting['axes']
    sleeves = sections(geometry['sleeves'])
    screws = sections(geometry['bolts'])
    board = next(part for name,part in sections(geometry['pcba']).items() if name.startswith('PCB_'))
    bounds = board.bounding_box()
    if set(axes)!=set(screws) or set(sleeves)!={'Sleeve_'+name for name in axes}:
        raise ValueError('隔套、安装孔和螺钉未逐一配对')
    info['mounts'] = {}
    for name, xy in axes.items():
        sleeve = sleeves['Sleeve_'+name]
        screw = screws[name]
        lower = sleeve.bounding_box()
        bolt = screw.bounding_box()
        if max(abs(lower.min.Z), abs(lower.max.Z-bounds.min.Z),
               abs(bolt.min.Z+2.4), abs(bolt.max.Z-9.5)) > .005:
            raise ValueError(name+' 隔套支撑高度或螺钉长度不匹配')
        pilot = circle(geometry['base'], xy, 2.1, 0)
        circle(geometry['base'], xy, 2.1, -4)
        bore = circle(sleeve, xy, mounting['bore_d'], 0)
        circle(sleeve, xy, mounting['bore_d'], lower.max.Z)
        circle(sleeve, xy, 6, 0)
        shaft = circle(screw, xy, 2.5, bolt.min.Z)
        circle(screw, xy, 2.5, bounds.max.Z)
        head = circle(screw, xy, 4.8, bounds.max.Z)
        drill = info['holes'][name]
        clearance = min((feature[2]-shaft[2])/2-dist(feature[:2], shaft[:2])
                        for feature in [bore, (*drill['step_xyz'][:2],drill['diameter'])])
        if clearance <= .008:
            raise ValueError(name+' 孔轴配合余量不足')
        info['mounts'][name] = dict(xy=xy,pilot_d=pilot[2],sleeve_d=bore[2],head_d=head[2],
                                    shaft_d=shaft[2],radial_mm=clearance,engagement_mm=-bolt.min.Z)
    tool = geometry['tool']
    tip = axes['H3']
    joint = 9.5 + mounting['reach']
    circle(tool, tip, mounting['tool_d'], 9.5)
    circle(tool, tip, mounting['tool_d'], joint)
    circle(tool, tip, mounting['holder_d'], joint)
    profile = sorted(piece('工具',tool).layers,key=lambda layer:layer.z0)
    if len(profile)!=2 or abs(profile[0].z0-9.5)>.005 or abs(profile[1].z0-joint)>.005:
        raise ValueError('工具轮廓与伸出量不一致')
    info['tool'] = dict(mounting,top_mm=profile[-1].z1)
    return profile


class Panel:
    def __init__(self, case, geometry, info):
        actions = case['actions']
        axes = case['mounting']['axes']
        if (set(actions)!={'P','S','T'} or sorted(case['requested'])!=['P','S','T']
                or actions['T']['requires']!=['P'] or actions['T']['xy']!=axes['H3']
                or actions['T']['operation']!='H3 screw and tool in -Z; tool retract +Z'):
            raise ValueError('本版仅支持指定的 P、S、T 操作及主板就位后锁紧 H3')
        self.delta = {}
        for key, group, axis in [('P',['pcba','sleeves'],0),('S',['carrier'],1)]:
            offset = tuple(actions[key]['from_offset'])
            if (actions[key]['group']!=group or len(offset)!=3 or not all(map(isfinite,offset))
                    or offset[axis]<=0 or sum(bool(value) for value in offset)!=1):
                raise ValueError(key+' 需要按规定方向从外侧平移')
            self.delta[key] = offset
        profile = check_mounts(geometry, case['mounting'], info)
        self.base = piece('底座', geometry['base'])
        def parts(key):
            return {name:piece(name,body) for name,body in sections(geometry[key]).items()}
        controls = parts('controls')
        display = parts('tft')
        required={'TFT glass','TFT module PCB','TFT rear clearance','CN1 header'}
        if set(controls)!={'Knob','Key plunger','M7 washer nut'} or set(display)!=required:
            raise ValueError('显示或上盖分件不完整')
        self.lock=controls.pop('M7 washer nut')
        from sweep import CS
        self.socket=Part('M7 深套筒', (
            Slab(16.6,19.1,(CS.circle(8,192)-CS.circle(6.35,192)).translate((92,34))),
            Slab(19.1,55,(CS.circle(8,192)-CS.circle(4.3,192)).translate((92,34)))))
        self.display=list(display.values())
        self.knob = controls.pop('Knob')
        self.lid = [piece('上盖',geometry['cover']), *controls.values()]
        self.bolts = parts('bolts')
        self.groups = {'P':[*parts('pcba').values(), *parts('sleeves').values()],
                       'S':[piece('支架',geometry['carrier'])],
                       'T':[self.bolts['H3']]}
        self.drivers = {}
        for name, xy in axes.items():
            shift = [value-origin for value,origin in zip(xy,axes['H3'])]
            self.drivers[name] = [Part(name+label,(layer.move(*shift),))
                                  for label,layer in zip((' 批杆',' 夹头'),profile)]
        for key, axis in [('P',0),('S',1)]:
            start = min(layer.shape.bounds()[axis] for body in self.groups[key] for layer in body.layers)
            end = max(layer.shape.bounds()[axis+2] for layer in self.base.layers)
            if start+self.delta[key][axis]<=end:
                raise ValueError(key+' 起点未完全离开底座范围')
        info['requested'] = ''.join(case['requested'])
        info['offsets_mm'] = dict(self.delta,vertical=UP)
        info['internal'] = []
        contacts=[{'支架','TFT module PCB'},{'TFT glass','TFT module PCB'},
                  {'TFT module PCB','TFT rear clearance'},{'TFT module PCB','CN1 header'},
                  {'CN1 header','J1'},{'上盖','ENC1'},{'上盖','M7 washer nut'}]
        bodies=sections(geometry['tft'])
        info['screen_mounts']=[]
        for xy in [(x,y) for x in (13.5,64.5) for y in (18,48)]:
            for z in [18.6,19.8]:circle(bodies['TFT module PCB'],xy,2,z)
            info['screen_mounts'].append(dict(xy_mm=xy,diameter=2,used=False))
        circle(geometry['cover'],(92,34),7.7,14.1)
        circle(geometry['cover'],(92,34),18,16.1)
        info['encoder']={'nut_install':'vertical','socket_OD_mm':16,'socket_radial_clearance_mm':1,'approach_depth_mm':2.2,'profile':'annular clearance only'}
        contacts.extend([{'底座',name} for name in ['上盖','支架',*sections(geometry['sleeves']),*self.bolts]])
        pcb=next(p.name for p in self.groups['P'] if p.name.startswith('PCB_'))
        contacts.extend({pcb,p.name} for p in self.groups['P'] if p.name!=pcb)
        contacts.extend({pcb,name} for name in self.bolts)
        self.contacts=set(map(frozenset,contacts))
        for group in (self.groups['P'], self.groups['S'], self.display, self.lid):
            for first, second in combinations(group,2):
                contact = frozenset((first.name,second.name)) in self.contacts
                result = path(first,second,ZERO,contact)
                if result:
                    info['internal'].append(result)
        if info['internal']:
            raise ValueError('预装组件内部有干涉或未确认接触')

    def motion(self, label, moving, fixed, delta):
        hits = []
        for body in moving:
            for obstacle in fixed:
                contact = frozenset((body.name,obstacle.name)) in self.contacts
                candidate = body
                if body.name in self.bolts:
                    if obstacle==self.base:
                        candidate = Part(body.name,tuple(Slab(max(0,layer.z0),layer.z1,layer.shape)
                                                         for layer in body.layers if layer.z1>0))
                hit = path(candidate,obstacle,delta,contact)
                if hit:
                    hits.append(hit)
        return dict(action=label,offset_mm=delta,state=state(hits),pairs=len(moving)*len(fixed),hits=hits)

    def fasten(self, name, fixed):
        return [self.motion(name+' 螺钉',[self.bolts[name]],fixed,UP),
                self.motion(name+' 工具进退',self.drivers[name],fixed,UP)]

    def trial(self, order):
        fixed = [self.base]
        steps = []
        for action in order:
            moves = self.fasten('H3',fixed) if action=='T' else [
                self.motion(action,self.groups[action],fixed,self.delta[action])]
            steps.extend(moves)
            problem = state([hit for move in moves for hit in move['hits']])
            if problem!='clear':
                return dict(state=problem,stop=action,steps=steps)
            fixed.extend(self.groups[action])
        return dict(state='clear',steps=steps)

    def finish(self):
        fixed = [self.base,*self.groups['P'],*self.groups['S'],*self.groups['T']]
        steps = []
        for name in sorted(self.bolts):
            if name!='H3':
                steps.extend(self.fasten(name,fixed))
                fixed.append(self.bolts[name])
        steps.append(self.motion('屏幕 CN1 垂直插入 J1',self.display,fixed,UP))
        fixed.extend(self.display)
        steps.append(self.motion('合盖及预装按键',self.lid,fixed,UP))
        fixed.extend(self.lid)
        steps.append(self.motion('M7 垫片与螺母套入',[self.lock],fixed,UP))
        steps.append(self.motion('M7 深套筒进退',[self.socket],fixed+[self.lock],UP))
        steps.append(self.motion('装 D 孔旋钮帽',[self.knob],fixed+[self.lock],UP))
        return dict(state=state([hit for step in steps for hit in step['hits']]),steps=steps)

    def service(self):
        result = {}
        for name in self.bolts:
            fixed = [self.base,*self.groups['P'],*[bolt for ref,bolt in self.bolts.items() if ref!=name]]
            direct = self.fasten(name,fixed+self.groups['S']+self.display)
            hits = [hit for move in direct for hit in move['hits']]
            entry = dict(state=state(hits),hits=hits)
            if entry['state']=='blocked':
                unplug=self.motion('向上拔出屏幕',self.display,fixed+[self.bolts[name]]+self.groups['S'],UP)
                removal = self.motion('反向抽出支架',self.groups['S'],fixed+[self.bolts[name]],self.delta['S'])
                retry = self.fasten(name,fixed)
                entry.update(unplug=unplug,removal=removal,retry=retry)
                if all(move['state']=='clear' for move in [unplug,removal,*retry]):
                    entry['state']='remove_S'
            result[name] = entry
        return result


def solve(panel, info):
    info['stage'] = 2
    trials = {}
    for variant in permutations('PTS'):
        order = ''.join(variant)
        if order.index('P') < order.index('T'):
            trials[order] = panel.trial(order)
    info.update(trials=trials,stage=3,excluded=['TPS','TSP','STP'])
    legal = [order for order,trial in trials.items() if trial['state']=='clear']
    info['legal'] = legal
    edges = {'P→T':'主板就位后才能锁紧 H3'}
    for operation, prior in [('T','S'),('S','P')]:
        fixed = [panel.base,*panel.groups[prior]]
        probes = (panel.fasten('H3',fixed) if operation=='T' else
                  [panel.motion('S',panel.groups['S'],fixed,panel.delta['S'])])
        for move in probes:
            for hit in move['hits']:
                if hit['state']=='blocked' and hit['obstacle']!='底座':
                    edges[operation+'→'+prior] = hit['moving']+' 与 '+hit['obstacle']+' 在'+hit['phase']+'干涉'
    info.update(edges=edges,stage=4)
    if not legal:
        if all(trial['state']=='blocked' for trial in trials.values()):
            info['status']='infeasible_within_declared_scope'
        else:
            info['issues'].append('仍有顺序未能判定')
        return
    info['tail'] = panel.finish()
    if info['tail']['state']!='clear':
        info['issues'].append('后续装配有阻挡或待确认接触')
        return
    info['service'] = panel.service()
    info['recommended'] = info['requested'] if info['requested'] in legal else legal[0]
    info['status'] = 'feasible' if info['recommended']==info['requested'] else 'reorder'
