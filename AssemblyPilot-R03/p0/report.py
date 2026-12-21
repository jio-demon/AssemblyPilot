"""Self-contained, offline report from solver traces and independent acceptance."""
from html import escape
import json
from eda import digest


def engineering(file,case):
    root=file.parents[1]
    checks=root/'checks'
    review=checks/'recheck.json'
    if not review.exists():
        return '<section>本次未附简化装配及 CAM 复核记录。</section>'
    data=json.loads(review.read_text(encoding='utf8'))
    pcb,models,slot=data['pcb'],data['models'],data['encoder']
    if (pcb['source']!=case.get('board',{}).get('source',{}).get('pcb/Panel.epcb2')
        or any(not (root/'stage0/STEP'/k).exists() or digest(root/'stage0/STEP'/k)!=v
               for k,v in models['local_hash'].items())
        or not (checks/'PanelR03-CAM-review.zip').exists()
        or digest(checks/'PanelR03-CAM-review.zip')!=data['cam']['sha256']):
        return '<section class="note">工程、装配或 CAM 与附加复核快照不符，请先更新复核记录。</section>'
    return f"""<section><h2>R0.3 工程复核</h2>
    <div class="grid"><div><b>编码器槽距</b><br>{slot['pitch_mm']} mm</div>
    <div><b>SCLK / MOSI</b><br>顶层直连，均无过孔</div>
    <div><b>屏端插座至支架</b><br>最近 {models['socket_tray_distance_mm']:.2f} mm</div></div>
    <p>原理图与 PCB 共 {pcb['nets']} 个网络，{pcb['connected']} 个联网引脚一致。两层 GND 覆铜，{pcb['tracks']} 段走线，{pcb['vias']} 个过孔。R4 为 LCD_CS 增加 10 kΩ 上拉。</p>
    <p>U1 采用 XIAO ESP32-C3，J2 为 AM2320。HS180S10B 的 CN1 位于右侧，1 脚朝 USB 侧。屏幕从上方插接，背光通过 R8 常亮。已按图纸建简化模型，未使用原厂 STEP。</p>
    <p class="note">暂缓投板。M7 下沉座承担夹紧，2.2 × 4.6 mm 圆端槽只作卡脚避让。以 1.8 × 2.6 mm 参考矩形计算，名义角点余量 {slot['nominal_1p8_by_2p6_corner_margin_mm']:.4f} mm。该槽超出原厂推荐矩形尺寸，须用实件试插并核工艺。另核背光极性、供电范围、屏幕插接和天线。</p>
    <a href="../checks/recheck.json">复核数据</a>　<a href="../stage0/STEP/06_carrier_C2.step">支架 STEP</a>　<a href="../stage0/STEP/PanelR03_C2.step">总装 STEP</a>　<a href="../README.md">修订说明</a></section>"""

STATUS={'review':'待复核','infeasible_within_declared_scope':'限定条件下无解','reorder':'换序可装','feasible':'原顺序可装',
        'clear':'通过','blocked':'受阻','remove_S':'须先卸支架'}
NAMES={'P':'插入主板与隔套','T':'锁紧 H3 并退出工具','S':'滑入空支架'}

STYLE="""
*{box-sizing:border-box}body{margin:0;background:#f3f5f4;color:#193538;font:15px/1.7 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1060px;margin:auto;padding:32px 16px 70px}header,section{padding:24px 30px;margin-bottom:18px;border-radius:14px;background:white;border:1px solid #dce5e1}
header{background:#103f41;color:#f2f9f7}header a{color:#ade8d9}a{color:#006d66;text-underline-offset:4px}h1,h2,h3,p{margin:0 0 12px}h1{font-size:clamp(23px,4vw,34px)}
h2{font-size:21px}h3{font-size:16px;margin-top:16px}small,.meta{font-size:13px;color:#4b6667}header small{color:#c3e8dd;letter-spacing:1px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(185px,1fr));gap:12px}.grid div{background:#eef6f3;border-radius:9px;padding:14px}
.scroll{overflow:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}td,th{padding:10px;text-align:left;border-bottom:1px solid #e5ebea}th{color:#527073;font-weight:500}
summary{cursor:pointer;padding:10px 0;font-weight:600}details{border-top:1px solid #dce5e1}ol{margin-top:0;padding-left:24px}
b{color:#086e60}.review,.remove_S,.reorder{color:#93610a}.blocked,.infeasible_within_declared_scope{color:#ad3c23}
code{font:600 14px monospace;letter-spacing:1.1px}.note{border-left:4px solid #e7ac4c;padding:10px 14px;background:#fff8e9}
li{margin:4px 0}section{scroll-margin-top:15px}section:target{border-color:#188476} @media(max-width:650px){header,section{padding:16px}main{padding:10px}td,th{padding:8px}}
@media print{body{background:white}section{break-inside:avoid}header,header small,header a{color:#193538}}
"""


def badge(status):
    return f'<b class="{status}">{STATUS[status]}</b>' if status else '—'


def steps(moves):
    rows=[]
    for move in moves:
        label=move['action']
        rows.append(f'<li>{escape(NAMES.get(label,label))}　{badge(move["state"])}　<small>{move["pairs"]} 对检查</small>')
        for hit in move['hits']:
            message=f'{hit["moving"]} 与 {hit["obstacle"]} · {hit["phase"]}'
            if 'bounds_xy' in hit:
                left,bottom,right,top=hit['bounds_xy']
                low,high=hit['z_range']
                message+=f' · X {left:.2f}–{right:.2f}　Y {bottom:.2f}–{top:.2f}　Z {low:.2f}–{high:.2f} mm'
            rows.append(f'<div class="{hit["state"]}">{escape(message)}</div>')
        rows.append('</li>')
    return '<ol>'+''.join(rows)+'</ol>'


def build(results,record,file):
    passed=sum(record['checks'].values())
    total=len(record['checks'])
    rows=[]
    details=[]
    for name,result in sorted(results.items()):
        service=result.get('service',{})
        legal=' · '.join(result['legal']) if result.get('legal') else ('无' if result['status']=='infeasible_within_declared_scope' else '—')
        rows.append(f'<tr><td><a href="#{name}">{name}</a></td><td>{badge(result["status"])}</td>'
                    f'<td>{escape(result.get("requested","—"))}</td><td><code>{legal}</code></td>'
                    f'<td>{badge(service.get("H3",{}).get("state"))}</td><td><a href="{name}.json">记录</a></td></tr>')
        details.append(f'<section id="{name}"><h2>{name}　{badge(result["status"])}</h2>')
        for issue in result['issues']:
            details.append(f'<p class="note">{escape(issue)}</p>')
        if name in record['restored']:
            repaired=record['restored'][name]
            details.append(f'<p>只恢复异常输入后重跑　{badge(repaired["status"])}　{" · ".join(repaired["legal"] or [])}</p>')
        if 'registration' in result:
            registration=result['registration']
            point=registration['independent']
            details.append(f'<p class="meta">配准基准 {" / ".join(registration["references"])}　独立点 {escape(point)} 偏差 '
                           f'{registration["residuals_mm"][point]:.6f} mm　样例阈值 {registration["tolerance_mm"]} mm</p>')
        if 'recommended' in result:
            details.append('<p><b>推荐顺序　'+' → '.join(NAMES[key] for key in result['recommended'])+'</b></p>')
        for edge,reason in result.get('edges',{}).items():
            details.append(f'<div>{edge}　{escape(reason)}</div>')
        for order,trial in result.get('trials',{}).items():
            expand=' open' if order==result['requested'] and trial['state']!='clear' else ''
            details.append(f'<details{expand}><summary><code>{order}</code>　{badge(trial["state"])}</summary>{steps(trial["steps"])}</details>')
        if 'tail' in result:
            details.append(f'<details><summary>后续装配　{badge(result["tail"]["state"])}</summary>{steps(result["tail"]["steps"])}</details>')
        if service:
            details.append('<details><summary>卸下旋钮帽和 M7 螺母并开盖后的检修路径</summary>')
            for hole,entry in service.items():
                details.append(f'<div>{escape(hole)}　{badge(entry["state"])}</div>')
                if entry.get('removal'):
                    details.append(steps([entry['unplug'],entry['removal'],*entry['retry']]))
            details.append('</details>')
        details.append(f'<a href="../stage0/cases/{name}.json">输入</a>　<a href="{name}.json">结果与文件摘要</a>　<a href="#top">返回总表</a></section>')
    delta=''
    if 'diff' in record and record['checks'].get('C2 仅修改支架，消除工具约束'):
        diff=record['diff']
        delta=f"""<section><h2>C → C2　开孔后还要调整顺序</h2>
        <p>C 的定位舌会在滑入途中撞上主板，必须先装支架。支架又挡住 H3，要求先锁螺钉。加上主板必须先就位，三条约束形成闭环。</p>
        <p>仅更换支架，在 H3 正上方增加 Ø9 × 2 mm 通孔，减材 {diff['removed_mm3']:.3f} mm³。Ø6.4 mm 批杆单侧名义余量 1.3 mm。定位舌仍在，H3 的工具限制已解除。</p>
        <div class="grid"><div><b>01　S</b><br>从 +Y 滑入屏幕支架</div><div><b>02　P</b><br>从 +X 插入主板与隔套</div><div><b>03　T</b><br>从上方锁紧 H3 并退刀</div></div>
        <p class="meta">再锁 H1、H2、H4、H5，垂直插入彩屏，合盖后装 M7 垫片、螺母和旋钮帽。天线及手部空间待验证。</p></section>"""
    labels=''.join(f'<li>{"通过" if ok else "未通过"}　{escape(label)}</li>' for label,ok in record['checks'].items())
    file.write_text(f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>AssemblyPilot · P0 数字装配验证</title><style>{STYLE}</style><main id="top">
    <header><small>ASSEMBLYPILOT　/　R0.3　/　P0</small><h1>智能家居面板 · 数字装配验证</h1>
    <p>回归检查 {passed} / {total}　·　名义尺寸　·　未放行打样</p>
    <a href="../stage0/review.html">查看样机与设计对照</a>　<a href="verification.json">复验数据</a>　<a href="../实物验证.md">收板记录表</a></header>
    {engineering(file,results['C2'])}
    <section><h2>六组对照</h2><p>P 主板就位　 S 支架滑入　 T 锁紧 H3。点击案例查看每步结果。</p>
    <div class="scroll"><table><thead><tr><th>案例</th><th>结论</th><th>原顺序</th><th>可行顺序</th><th>开盖检修 H3</th><th>证据</th></tr></thead>
    <tbody>{''.join(rows)}</tbody></table></div><p class="meta">先装主板才能锁 H3。已排除 TPS、TSP、STP。检修栏的“通过”表示开盖后可直接进退工具和抽出螺钉。</p></section>
    {delta}<section><h2>判定范围</h2><p>阶段 1 核对 EDA、位号、安装孔及配准。阶段 2 检查整段直线运动与工具空间。阶段 3 枚举工艺允许顺序。阶段 4 对比改版、补锁与检修路径。</p>
    <p>坐标采用 mm，原点取名义板框左下角在底座顶面的投影。阻挡范围为首个命中截层的交集边界，途中项取整段扫掠范围。遇阻停止该顺序，螺钉和工具单独记录。</p>
    <p class="note">原生 STEP 只有裸板。器件和工具使用简化包络，装配工艺、线束、扭矩、供电与 HA 联调仍待实测。样例中的故障被正确识别也计入回归通过。</p>
    <details><summary>查看 {total} 项验收记录</summary>{escape(record.get('error',''))}<ol>{labels}</ol></details></section>
    {''.join(details)}</main></html>""",encoding='utf8')
