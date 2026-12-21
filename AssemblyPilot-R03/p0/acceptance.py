"""Post-solve acceptance. References never enter the motion or ordering logic."""
import json
import math
from eda import digest
from intake import fit, load_step
from sweep import CS, Part, Slab, path


def read(file):
    return json.loads(file.read_text(encoding='utf8'))


def motion_checks(checks):
    def block(name, left, width=1):
        return Part(name,(Slab(0,1,CS.square((width,1)).translate((left,0))),))
    moving = block('滑块',0)
    stop = block('薄挡片',4.123,.01)
    hit = path(moving,stop,(10,0,0))
    checks['两端清空时检出途中 0.01 mm 挡片'] = bool(hit and hit['state']=='blocked' and hit['phase']=='途中')
    checks['起点重叠'] = path(moving,block('起点',10),(10,0,0))['phase']=='起点'
    checks['终点重叠'] = path(moving,block('终点',0),(10,0,0))['phase']=='终点'
    checks['近边界转复核'] = path(moving,block('近邻',1.005),(0,0,0))['state']=='review'
    checks['指定接触不放过穿透'] = (path(moving,block('接触',1),(0,0,0),True) is None
                            and path(moving,block('穿透',.9),(0,0,0),True)['state']=='blocked')
    plate = Part('孔板',(Slab(3,4,CS.circle(6,128)-CS.circle(2,128)),))
    pin = Part('销',(Slab(0,1,CS.circle(1,128)),))
    checks['通孔允许穿过，偏移后拦截'] = (path(pin,plate,(0,0,8)) is None
                          and path(pin.move(1.5),plate,(0,0,8))['state']=='blocked')
    for name,points in [('镜像',[[0,0,0],[-1,0,0],[0,1,0]]),('共线',[[0,0,0],[1,0,0],[2,0,0]])]:
        try:
            fit([[0,0,0],[1,0,0],[0,1,0]],points)
            checks[name+'基准拦截']=False
        except ValueError:
            checks[name+'基准拦截']=True


def compare(results, cases):
    original, modified = results['C'], results['C2']
    before, after = [read(cases/(name+'.json')) for name in ('C','C2')]
    for data in [before,after]:
        for field in ('case','expected','files'):
            data.pop(field,None)
    changed = [key for key,value in original['sha256'].items() if value!=modified['sha256'].get(key)]
    bodies = []
    for name in ('C','C2'):
        carrier = (cases/read(cases/(name+'.json'))['files']['carrier']).resolve()
        if digest(carrier)!=results[name]['sha256']['carrier']:
            raise ValueError('比对期间支架文件发生变化')
        bodies.append(load_step(carrier,digest(carrier)))
    removed = bodies[0].cut(bodies[1])
    return dict(changed=changed, same_settings=before==after,
                removed_mm3=removed.volume, added_mm3=abs(bodies[1].volume-bodies[0].volume+removed.volume),
                size_mm=list(removed.bounding_box().size), center_mm=list(removed.center()),
                removed_edges=sorted(set(original['edges'])-set(modified['edges'])),
                retained_edges=sorted(set(original['edges'])&set(modified['edges'])))


def verify(results, cases, run):
    checks={}
    record=dict(checks=checks,restored={},release=False)
    try:
        reference = read(cases/'index.json')['expected']
        baseline = read(cases/'A.json')
        for name in ('D1','D2'):
            result = results[name]
            key = reference[name].split()[-1]
            checks[name+' 拦截并指明 '+key] = (result['status']=='review' and 'trials' not in result
                                      and any(key in issue for issue in result['issues']))
            file = cases/(name+'.json')
            repaired = read(file)
            if name=='D1':
                repaired['files']['pcba']=baseline['files']['pcba']
                repaired['models']['J1']=baseline['models']['J1']
            else:
                repaired['check']['xyz']=baseline['check']['xyz']
            rerun = run(file,override=repaired)
            record['restored'][name]=dict(status=rerun['status'],legal=rerun.get('legal'),issues=rerun['issues'])
            checks[name+' 仅恢复异常项后回到 A'] = (rerun['status']=='feasible' and rerun['legal']==reference['A'])
        for name in ('A','B','C','C2'):
            result = results[name]
            expected = read(cases/(name+'.json'))['expected']
            checks[name+' 顺序集合与结论'] = (result.get('legal')==reference[name] and result['status']==expected['result']
                            and list(result.get('recommended',''))==(expected['legal_example'] or []))
            checks[name+' 枚举三条工艺允许路径'] = set(result.get('trials',{}))==set(read(cases/'index.json')['permutations'])
            if reference[name]:
                checks[name+' 补锁、合盖和旋钮'] = result.get('tail',{}).get('state')=='clear'
                checks[name+' 五孔检修'] = (len(result.get('service',{}))==5 and
                    all(entry['state']==('remove_S' if name=='B' and hole=='H3' else 'clear')
                        for hole,entry in result['service'].items()))
        checks['C 闭环与逐条阻挡'] = (set(results['C'].get('edges',{}))=={'P→T','T→S','S→P'}
                                   and all(item['state']=='blocked' for item in results['C']['trials'].values()))
        checks['所有案例均未放行生产'] = all(result['release'] is False for result in results.values())
        c2=results['C2']
        tail={m['action']:m for m in c2.get('tail',{}).get('steps',[])}
        for key in ['屏幕 CN1 垂直插入 J1','M7 垫片与螺母套入','M7 深套筒进退','装 D 孔旋钮帽']:
            checks[key]=tail.get(key,{}).get('state')=='clear' and tail[key]['pairs']>0
        # Deliberate one-position error must collide with the socket or surrounding geometry.
        from planner import Panel,UP
        from intake import inspect
        case=read(cases/'C2.json'); info={'issues':[]}
        panel=Panel(case,inspect(case,cases,cases.parents[1]/'reports',info),info)
        bad=panel.motion('排针偏移',[next(p for p in panel.display if p.name=='CN1 header').move(.6)],panel.groups['P'],UP)
        checks['屏幕横偏 0.6 mm 被排母阻挡']=any(h['obstacle']=='J1' and h['state']=='blocked' for h in bad['hits'])
        record['connector_negative_control']=bad
        motion_checks(checks)
        if all(results[name].get('stage')==4 for name in ('C','C2')):
            diff=compare(results,cases)
            record['diff']=diff
            checks['C2 仅修改支架，消除工具约束'] = (diff['changed']==['carrier'] and diff['same_settings']
                and diff['removed_edges']==['T→S'] and diff['retained_edges']==['P→T','S→P']
                and diff['added_mm3']<1e-6 and math.dist(diff['center_mm'],[5,33,17.6])<.001
                and math.dist(diff['size_mm'],[9,9,2])<.001 and abs(diff['removed_mm3']-math.pi*4.5**2*2)<.001)
        else:
            checks['支架差异核对']=False
    except Exception as error:
        checks['验收执行完整']=False
        record['error']=str(error)[:180]
    return record
