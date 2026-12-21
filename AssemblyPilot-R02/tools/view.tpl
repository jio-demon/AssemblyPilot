<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>AssemblyPilot · 房间面板 R0.2</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f3;color:#183638;font:15px/1.6 "Microsoft YaHei",sans-serif}main{max-width:1210px;margin:auto;padding:24px 4%}header,nav,.flex{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}header{font:600 13px/2.4 Consolas;letter-spacing:2px;border-bottom:1px solid #cdd7d4}header b{color:#915325;letter-spacing:0}h1{font-size:clamp(24px,3.2vw,38px);margin:21px 0 4px;letter-spacing:-1px}p{margin:5px 0 16px;color:#4c6869}nav{justify-content:start;padding:6px 0 15px;gap:6px}button{cursor:pointer;padding:9px 15px;font:inherit;font-weight:600;border:1px solid #ccd9d6;border-radius:7px;background:#fff;color:#284d4d}button[aria-pressed=true]{background:#155b53;color:#fff;border-color:#155b53}button:hover{border-color:#276e61}.grid{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(260px,1fr);gap:15px}article,aside{background:white;border-radius:14px;padding:18px;border:1px solid #d8e1df}article{background:#e8efec}svg{width:100%;display:block}svg text{text-anchor:middle;dominant-baseline:middle;font-family:Consolas,monospace;fill:#16433e;font-size:2.55px}svg .label{font:bold 2.1px Consolas;fill:white}small{color:#526866}aside h2{line-height:1.35;margin:6px 0 14px;font-size:23px}aside strong{font:700 12px/2 Consolas;letter-spacing:2px;color:#157468}aside output{display:block;font-size:18px;font-weight:600;color:#095f57;background:#ecf5f1;padding:9px 12px;border-radius:6px;margin:8px 0 16px}aside a,footer a{color:#115f57;text-decoration:underline;text-underline-offset:3px}hr{border:0;border-top:1px solid #dde5e2;margin:16px 0}label{font-size:13px;cursor:pointer}input{accent-color:#14645e}footer{margin-top:16px;font-size:13px;color:#567271}.copper{opacity:.89}.hide{display:none}.red{color:#9c411f!important;background:#fff0e4!important}@media(max-width:800px){.grid{grid-template-columns:1fr}main{padding:14px}article{padding:9px}button{padding:6px 10px}}
</style>
<main><header><span>ASSEMBLYPILOT　/　ROOM PANEL</span><b>阶段 0　·　R0.2　·　尚未放行打样</b></header>
<h1>智能家居面板 · 支架与布线复核</h1>
<p>切换案例查看 H3 工具通道。隐藏屏幕可查看插座与线束出口，隐藏整套支架可检查主板。尺寸单位为 mm。</p>
<nav id="tabs"><button data-k="A">A　正常</button><button data-k="B">B　换序</button><button data-k="C">C　冲突</button><button data-k="C2">C2　开孔复验</button><button data-k="D1">D1　缺模型</button><button data-k="D2">D2　错基准</button></nav>
<div class="grid"><article><div class="flex"><small>01　俯视 · 上盖已移除</small><small>PCB　110 × 66　/　外壳　136 × 90</small></div>
<svg viewBox="-18 -3 146 107" aria-label="主板、安装孔和屏幕支架的俯视图"><g transform="translate(0,81) scale(1,-1)">
<rect x="-13" y="-12" width="136" height="90" rx="7" fill="#bccdc8" stroke="#657e7a" stroke-width=".3"/>
<path d="M-6 -5H116M-6 71H116" stroke="#93aba6" stroke-width=".22" stroke-dasharray="1 1"/>
<rect x="-10" y="12" width="7.4" height="49" rx=".7" fill="#54706d"/>
@BOARD@
<g id="mount"><path id="carrier" fill="#efae53" fill-opacity=".9" fill-rule="evenodd" stroke="#a35d0b" stroke-width=".25"/>
<path id="tongue" fill="#dd7924" stroke="#92451c" stroke-width=".35" d="M19 14V-5H25V14Z"/>
<g stroke="#874419" fill="#304743" stroke-width=".25"><rect x="15.8" y="21.9" width="10.8" height="22.2" rx=".9"/><rect x="37.1" y="27" width="5.4" height="12.4" rx=".9"/></g>
<path d="M21 33H29V52.5" fill="none" stroke="#a34b20" stroke-width="3"/>
<rect x="16.8" y="22.9" width="8.8" height="20.2" rx=".5" fill="#486870"/>
<text transform="translate(21.2 33) scale(1 -1)" style="fill:white">PH8</text>
<text transform="translate(52 33) scale(1 -1)" style="font-size:2.2px">背面器件</text>
<text transform="translate(43 50.7) scale(1 -1)" style="font-size:2.2px">← 出线槽</text>
<g id="panel"><rect x="11.73" y="15.98" width="56.54" height="34.04" rx=".8" fill="#223b44"/>
<rect x="22.48" y="18.985" width="35.04" height="28.03" rx="1" fill="#102733"/>
<g transform="translate(40 33) scale(1 -1)"><text style="fill:#8ccfc6;font-size:2px" y="-8.2">ROOM　 /　 HA</text><text style="fill:#fafcf6;font-size:5.2px;font-weight:bold" y="-1">23.6°C</text><text style="fill:#e1efed;font-size:2.6px" y="6.5">48%　·　60%</text></g></g>
<g fill="#e3e9e7" stroke="#547477" stroke-width=".3"><circle cx="14.25" cy="18.5" r="2.4"/><path d="M12.95 18.5h2.6m-1.3 -1.3v2.6"/><circle cx="14.25" cy="47.5" r="2.4"/><path d="M12.95 47.5h2.6m-1.3 -1.3v2.6"/><circle cx="65.75" cy="18.5" r="2.4"/><path d="M64.45 18.5h2.6m-1.3 -1.3v2.6"/><circle cx="65.75" cy="47.5" r="2.4"/><path d="M64.45 47.5h2.6m-1.3 -1.3v2.6"/></g>
<rect x="-10" y="12" width="7.4" height="49" fill="#587471"/>
<path d="M-6.3 56V23m-1.8 3 1.8 -3 1.8 3" stroke="#fff" stroke-width=".48" fill="none"/>
</g>
<g id="probe"><circle id="tool" cx="5" cy="33" r="3.2" stroke-width=".5"/><path d="M3 33h4m-2 -2v4" stroke="#fff" stroke-width=".55"/><text transform="translate(5 40) scale(1 -1)" style="font-weight:bold;fill:white;stroke:#183836;stroke-width:.8;paint-order:stroke">H3</text></g>
<g id="fault"><circle cx="52" cy="55" r="11" fill="none" stroke="#ff6547" stroke-width=".8" stroke-dasharray="2 1"/></g>
<g id="error"><circle cx="106" cy="61" r="3.2" stroke="#ff6547" stroke-width=".7" fill="none"/><text transform="translate(100 55) scale(1 -1)" style="fill:white;font-weight:bold">+1 mm</text></g>
</g><text x="55" y="99" style="font-size:2.2px">X + →　　 Y + ↑　　 /　　 USB-C ↑</text></svg>
<div class="flex"><label><input id="br" checked type="checkbox"> 整套支架</label><label><input id="screen" type="checkbox" checked> 屏幕</label><label><input id="cu" type="checkbox"> GND 覆铜</label><label><input id="top" checked type="checkbox"> 顶层 · 橙</label><label><input id="bt" checked type="checkbox"> 底层 · 蓝</label><label><input id="body" checked type="checkbox"> 器件包络</label></div></article>
<aside><strong id="ref"></strong><h2 id="title"></h2><p id="ex"></p><small>关键动作的预期顺序</small><output id="order"></output><small id="witness"></small><hr><p style="font-size:13px">交叠体积来自 CAD 对照。H3 采用标称 Ø6.4 工具杆，进场对照位取支架沿 Y 轴偏移 +36。屏幕背面窗口与出线方向为示意。走线来自工程数据，覆铜轮廓来自 CAM。</p><a id="json">查看案例条件 ↗</a>　<a id="step">STEP ↗</a></aside></div>
<footer><a href="PanelR02/PanelR02.eprj3">EDA 工程</a>　屏幕数值仅为示意。D1 和 D2 在 A 的副本上注入异常。图中给出设计预期。实测尚未进行。　<a href="../reports/index.html">四阶段实跑结果</a>　<a href="../checks/recheck.json">厂家 STEP 与 CAM 复核</a>　<a href="pinout.csv">引脚表</a>　<a href="STEP/PanelR02_C2.step">C2 总装</a>　<a href="../checks/geometry.json">几何记录</a></footer>
</main>
<script>
const values=@DATA@, $=id=>document.getElementById(id), cases={
A:['正常装配','支架为 H3 留出直径 12 的开口。主板就位后，先锁螺钉或先装支架都可作为对照。','主板 → 锁 H3 → 支架'],
B:['先锁 H3，再滑入支架','支架遮住工具通道。先锁 H3 后，支架可以从上侧滑入。检修 H3 时仍须先移除支架。','主板 → 锁 H3 → 支架'],
C:['两种先后关系互相冲突','先装支架会挡住 H3。先装主板，支架下方的定位舌又会撞板。最终位置没有穿透，途中仍会相撞。','指定条件内无解'],
C2:['C → C2　增加 Ø9 工具孔','屏幕旋转 180°，PH8 插座朝左。采用四组 M2.5 紧固件，保留定位舌。支架先装好，主板从右侧推入，再从新增的通孔锁紧 H3。','支架 → 主板 → 锁 H3'],
D1:['缺少连接器模型','原理图中仍有 J1。副本的 PCBA 缺少 J1 包络和高度。恢复这两项后，应重新验证 A。','待复核 · J1'],
D2:['校核点偏移 1 mm','H1、H2、H4 用于对齐。H5 独立检查的 X 坐标从 105 改成 106，超过此案例的 0.1 容差。','待复核 · H5']};
function layers(){[['br','#mount'],['cu','.plane'],['screen','#panel'],['top','.L0'],['bt','.L1'],['body','.body']].forEach(([id,q])=>document.querySelectorAll(q).forEach(n=>n.classList.toggle('hide',!$(id).checked)))}
function select(k){let t=k[0]=='D'?'A':k,r=t=='A'?6:t=='C2'?4.5:0,b=t=='C'||t=='B',d=k[0]=='D';
document.querySelectorAll('button').forEach(el=>el.setAttribute('aria-pressed',String(el.dataset.k==k)));
$('ref').textContent='CASE　'+k+'　 /　 REFERENCE';['title','ex','order'].forEach((id,i)=>$(id).textContent=cases[k][i]);$('order').classList.toggle('red',d||k=='C');
$('tool').setAttribute('fill',b?'#be4028':'#088476');$('tool').setAttribute('stroke',b?'#7e2208':'#bcead6');
$('carrier').setAttribute('d','M-8.25 13H70.25V53H33V49Q33 48 32 48H26Q25 48 25 49V53H-8.25Z'+(r?' M'+(5-r)+' 33 a'+r+' '+r+' 0 1 0 '+2*r+' 0 a'+r+' '+r+' 0 1 0 '+(-2*r)+' 0':''));
$('tongue').classList.toggle('hide',!t.startsWith('C'));$('fault').classList.toggle('hide',k!='D1');$('error').classList.toggle('hide',k!='D2');$('probe').classList.toggle('hide',d);
$('br').checked=!d;layers();$('witness').textContent=d?'异常输入应停止放行。':('工具与支架交叠 '+values[t+' tool vs carrier'].toFixed(2)+' mm³，途中定位舌与板体交叠 '+values[t+' intermediate +36Y vs PCB'].toFixed(2)+' mm³。');
$('json').href='cases/'+k+'.json';$('step').href='STEP/'+(k=='D1'?'D1_missing_J1':'06_carrier_'+t)+'.step'}
document.querySelectorAll('button').forEach(el=>el.onclick=()=>select(el.dataset.k));document.querySelectorAll('input').forEach(el=>el.onchange=layers);select('C2')
</script></html>
