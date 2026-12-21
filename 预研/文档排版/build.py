from pathlib import Path
from docx import Document
from docx.shared import Pt,Inches,RGBColor
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
import re,sys
out=Path(sys.argv[1])
d=Document()
s=d.sections[0]
s.page_width=Inches(8.5);s.page_height=Inches(11)
s.left_margin=s.right_margin=s.top_margin=s.bottom_margin=Inches(1)
s.header_distance=s.footer_distance=Inches(.5)
d.core_properties.title='AssemblyPilot 整机装配验证与打样助手'
d.core_properties.subject='嘉立创 EDA 工具生态赛道项目说明'
d.core_properties.author='AssemblyPilot'
def tag(t,**attrs):
 e=OxmlElement('w:'+t)
 for k,v in attrs.items():e.set(qn('w:'+k),str(v))
 return e
def font(x,sz=12,bold=False,color='202C36'):
 x.font.name='Times New Roman';x.font.size=Pt(sz);x.font.bold=bold;x.font.color.rgb=RGBColor.from_string(color)
 f=x.element.get_or_add_rPr().rFonts
 for k in list(f.attrib):
  if 'theme' in k.lower():del f.attrib[k]
 f.set(qn('w:eastAsia'),'微软雅黑')
for k,z in [('Normal',12),('Title',18),('Heading 1',16),('Heading 2',13),('Header',9),('Footer',9)]:
 st=d.styles[k];font(st,z,k.startswith('Heading') or k=='Title','000000' if k not in ['Normal','Header','Footer'] else '202C36')
 f=st.paragraph_format;f.space_before=Pt(11 if k=='Heading 2' else 0);f.space_after=Pt(6);f.line_spacing=1.1
 for e in st.element.xpath('./w:pPr/w:pBdr'):e.getparent().remove(e)
def fmt(p,before=0,after=6,lines=1.1):
 f=p.paragraph_format;f.space_before=Pt(before);f.space_after=Pt(after);f.line_spacing=lines
 p._p.get_or_add_pPr().append(tag('snapToGrid',val='0'))
 return p
def inline(p,txt,sz=12,b=False,color='202C36'):
 for part in re.split(r'(\[[^\]]+\]\(https?://[^\)]+\))',txt):
  if not part: continue
  if part.startswith('[') and '](http' in part:
   label,href=part[1:-1].split('](');a=tag('hyperlink');a.set(qn('r:id'),p.part.relate_to(href,RT.HYPERLINK,is_external=True))
   r=p.add_run(label);font(r,sz,b,'11616E');r.underline=True;a.append(r._r);p._p.append(a)
  else:font(p.add_run(part),sz,b,color)
def para(t,small=False):
 p=fmt(d.add_paragraph(),0,6,Pt(17 if small else 20));inline(p,t,10.5 if small else 12,False,'435B68' if small else '202C36')
def heading(t): 
 p=fmt(d.add_paragraph(style='Heading 2'),10,5);inline(p,t,13,True,'000000')
def section(i,t,first=False):
 p=fmt(d.add_paragraph(),0,6);p.paragraph_format.page_break_before=not first;p.paragraph_format.keep_with_next=True
 inline(p,i,10,True,'096877')
 p=fmt(d.add_paragraph(style='Title' if first else 'Heading 1'),0,10);inline(p,t,17.5 if first else 16,True,'000000')
def table(data,widths):
 t=d.add_table(rows=0,cols=len(widths)); t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
 for j,w in enumerate(widths):t.columns[j].width=Inches(w)
 props=t._tbl.tblPr;br=tag('tblBorders')
 for side in ['top','left','bottom','right','insideH','insideV']:br.append(tag(side,val='single',sz=4,color='D6DFE3'))
 props.append(br)
 mar=tag('tblCellMar')
 for k,a in [('left',102),('right',102),('top',78),('bottom',78)]:mar.append(tag(k,w=a,type='dxa'))
 props.append(mar)
 for i,line in enumerate(data):
  row=t.add_row();rp=row._tr.get_or_add_trPr();rp.append(tag('cantSplit'))
  if i==0:rp.append(tag('tblHeader'))
  for j,v in enumerate(line):
   c=row.cells[j]; c.width=Inches(widths[j]);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   c._tc.get_or_add_tcPr().append(tag('shd',fill='23485E' if not i else ('EFF5F7' if i%2==0 else 'FFFFFF')))
   p=fmt(c.paragraphs[0],0,0,Pt(16))
   p.paragraph_format.keep_with_next=i==0
   inline(p,v,10.5,i==0 or j==0,'FFFFFF' if not i else ('184059' if j==0 else '182F3B'))
def hdr(p,x,y,num=False):
 p.style='Normal';fmt(p,0,0);p.paragraph_format.tab_stops.clear_all()
 from docx.enum.text import WD_TAB_ALIGNMENT
 p.paragraph_format.tab_stops.add_tab_stop(Inches(6.5),WD_TAB_ALIGNMENT.RIGHT)
 inline(p,x,9,True,'345E71');inline(p,'\t'+y,9,False,'516878')
 if num:
  p._p.append(tag('fldSimple',instr='PAGE'));inline(p,'  页',9,False,'516878')
hdr(s.header.paragraphs[0],'AssemblyPilot','嘉立创 EDA 工具生态赛道')
hdr(s.footer.paragraphs[0],'立项说明稿     2026 年 12 月 17 日','第  ',True)
section('01    项目概览','AssemblyPilot 整机装配验证与打样助手',True)
para('一块主板和一个屏幕支架，在三维模型里互不重叠。装配时，支架却挡住了螺丝刀。如果把主板先固定好，支架还能沿导轨滑进去吗？')
para('AssemblyPilot 计划在打样前回答这个问题。用户给出允许的安装方向和工具尺寸，软件逐步检查零件与工具的通路，找到可行顺序，或指出必须修改的结构。')
heading('谁会在什么环节使用')
table([['使用者','遇到的问题','需要拿到的结果'],['硬件工程师','元件换型或板厚调整后，原有支架可能挡住安装孔。','受影响的位号、孔位、阻挡件和复验结果。'],['小批量装配人员','装到最后才发现批头进不去，拆掉支架才能返工。','逐步安装顺序、每步工具及检修时需先拆的零件。'],['开源项目复刻者','外壳、板子与紧固件清单来自不同版本，容易买错。','同一版本的板厚、结构文件、螺钉与铜柱规格和数量。']],[1.35,2.54,2.61])
heading('一次检查如何改变打样决定')
para('拟用带屏桌面控制器作为验证样机。用户导入主板和外壳，选定安装孔 H3，声明屏幕支架的进场方向。工具先检查用户给出的顺序，再尝试允许的替代顺序。')
para('若主板先装就能完成，报告给出新顺序，提醒检修 H3 前要拆支架。若支架必须先装且又遮住 H3，则标出两处阻挡。用户修改支架并重新导入后，可直接对照前后结果。')
heading('首版范围')
para('首版面向 3–6 个刚性装配组，支持指定方向的直线安装和一种实测尺寸的直柄工具。核心功能在本地运行，可由人或 AI 助手调用，无需模型密钥。')
para('本文描述拟开发的参赛工具。样机、整机清单与自动搜索功能均待立项后实现。第 5 页单独列出已完成的预研验证。',True)
section('02    技术方案','从嘉立创工程定位到具体装配动作')
heading('读取与对齐')
para('通过[专业版 CLI](https://prodocs.lceda.cn/cn/api/guide/cli.html)打开本地 .eprj3 工程，选择目标 PCB。读取板框、[叠层与板厚](https://prodocs.lceda.cn/cn/api/reference/pro-api.ipcb_stackup.html)、元件位号与坐标，按装配体方式导出已贴装电路板（PCBA）的 [STEP 模型](https://prodocs.lceda.cn/cn/pcb/export-3d-file/)。原工程默认只读。')
para('用户导入底壳、支架和上盖，指定至少三个不共线的基准点，用额外的校核点检验偏差。统一毫米单位，检查板面方向。安装孔可能用焊盘或圆形挖槽表示，允许人工确认孔中心及紧固方向。')
heading('从几何计算得到可执行的顺序')
table([['步骤','处理方式','可检查的证据'],['建立动作','整块 PCBA 一起移动，保留器件位号。分别记录主板就位、锁紧 H3、装入支架等动作。','起点、终点、运动方向、先决条件和所用工具。'],['检查通路','先排除相距较远的对象，再检查整个平移路径。分别验证螺钉、批头和夹头的空间。','移动件、阻挡件、冲突区域及对应的 PCB 孔位。'],['搜索顺序','固定方向时按先后约束排序。存在多个方向时，逐个尝试并记录已经检查的状态。','可行步骤，或导致每条候选路径失败的约束。'],['改版复验','保留原始条件，换入新版本后重新核对孔位、模型和受影响的动作。','前后差异、已消除问题、仍未确认的条件。']],[1.06,3.29,2.15])
heading('如何解释冲突')
para('如果支架要早于主板装入，主板又必须先于 H3 锁紧，而锁紧 H3 必须早于支架装入，就形成了循环。报告将这三条约束分别关联到导轨、安装孔和批头通路，便于设计者决定改哪里。')
para('只有数据完整、给定候选动作已全部检查时，才报告“指定条件内无解”。模型缺失、对齐失败、计算超时或尺寸接近误差边界时均返回“待复核”。')
section('03    打样与采购','让结构件、标准件与 PCB 使用同一版本')
para('每次检查都记录 PCB 版本、结构文件标识和输入条件。换板、换壳或换工具后，软件会提示复验，避免把旧报告用于新一批打样。')
heading('标准件如何筛选')
para('用户确认孔型、板厚、螺纹规格、可用深度和支撑高度。工具从小型螺钉和铜柱规格库中筛选候选件，逐项检查头部空间、工具通道和装配路径。')
para('对通过检查的候选，列出规格、数量、筛选理由及已核实的[嘉立创 FA](https://www.jlcfa.com/) 商品链接。缺少必要尺寸、规格来源无法核实或无匹配项时，列出待补条件，不猜测货号或替代关系。')
heading('整机打样清单包含什么')
table([['清单分组','记录内容','用户据此做出的决定'],['PCB 与贴片','工程版本、目标板、板厚、相关电子 BOM 与坐标文件的版本或路径。','核对送厂资料是否与验证时的 PCB 一致。'],['外壳与支架','零件名称、版本、数量、STEP 文件和复验状态。','确认用于打印或加工的是修改后的结构件。'],['螺钉与铜柱','对应孔位、规格、数量、候选链接、选型依据和待确认项。','对照图纸确认实际采购规格及缺件。'],['安装与检修','每步先装的零件、所需工具，以及成品检修前需先移开的部件。','安排装配工序，判断是否要增加检修孔。']],[1.36,2.88,2.26])
heading('如何衡量对嘉立创用户的价值')
para('请试用者分别用原有方法和本工具完成同一任务，比较定位耗时、漏项与错版数量。让复刻者仅凭清单和报告独立准备物料，记录仍需向作者确认的问题。')
para('首版不自动报价或下单。用户仍需核实库存、紧固强度和适用扭矩。',True)
section('04    验收设计','用同一台设备验证四种不同结果')
para('拟制作一套带屏桌面控制器的真实嘉立创工程，配套底壳、主板、可更换屏幕支架和上盖。每个案例各自提供工程或版本引用、结构文件、工具尺寸、安装方向、运行命令及预期输出。')
heading('可独立运行的案例')
table([['案例','输入变化','通过标准'],['A  正常装配','底壳固定，支架留有通路，指定主板、螺钉和支架的合理顺序。','输出能逐步执行的顺序。孔位、工具与清单中的紧固件一致。'],['B  换序解决','让支架遮住 H3 上方，支架允许在主板固定后装入。','识别原顺序失败。改成先锁 H3 后装支架，验证支架全程可进入。报告检修前须先拆支架。'],['C  结构冲突','限制支架只能沿导轨进入，主板会挡住导轨。换入带工具通孔的新支架复验。','原版输出相互阻挡的三条约束。改版后找到可行顺序，并能指出解除的是哪一处限制。'],['D  信息缺失','删除关键连接器的模型和高度信息，或故意提供错误校核点。','标记待复核，指出缺失的位号或校核偏差。补齐后重新计算，不沿用旧结论。']],[1.32,2.42,2.76])
heading('如何独立确认结果')
para('顺序方面，列出小样本的全部允许顺序，逐一核对程序返回的可行解。几何方面，准备起点和终点均无碰撞、途中有薄挡片的样例，另用有足够间隙的通孔做对照。')
para('选型方面，准备一套尺寸合适、一套明显过长的紧固件和一条深度缺失的记录。预期分别为列入候选、排除并说明依据、提示补充数据。清单数量应与实际使用孔位一致。')
heading('提交时保留哪些证据')
para('每个目标对应输入版本、预期结果、实际输出和视频位置。计划用一套实物做对照，记录测量方法与装配过程。如实物未到位，将软件验证和未完成的实物验证分开列示。')
section('05    可行性与交付','已有验证、原创工作与计划进度')
heading('预研已验证的部分')
table([['验证对象','本机观察','尚未证实的部分'],['[官方四层徽章](https://github.com/easyeda/using-easyeda-cli-to-design-pcb-with-ai)','295 条记录中，294 个实际器件的位号能匹配 STEP 装配引用。U6 为二维码。','未逐个核对几何精度，不能据此认定整机可装配。'],['[wrenchroom](https://github.com/kmoneil/wrenchroom)','使用上游支架样例，先装挡板时 5 件中有 3 件通过，后装时全部通过。','样例采用给定顺序，尚未验证挡板进场及小型 PCB 螺钉。'],['[tscircuit](https://github.com/tscircuit/cad-collision-checking)','所选 12 项上游测试通过，涵盖薄壁、孔洞及 M3 螺栓盲孔等场景。','尚未完成真实板壳的整套集成和速度测试。']],[1.38,2.92,2.20])
heading('本项目拟独立完成的工作')
para('复用开源几何和工具检查能力，自行实现嘉立创工程对象与结构件的对应、装配和锁付动作的联合搜索、冲突原因追溯、标准件筛选及改版清单。发布时列出上游版本、许可和样例来源，使用可公开的自制工程验收。')
heading('计划进度（以立项获批为起点）')
table([['计划时段','里程碑与验收证据'],['获批至 12 月底','确认样机与结构件。完成工程读取、基准对齐和缺失模型检查。'],['1 月 1–16 日','完成安装路径和工具检查，复现换序可解与限定条件下无解两类案例。'],['1 月 17–30 日','完善标准件清单、分步报告和改版复验，组织独立试用。'],['1 月 31 日至 2 月 5 日','复查案例与开源授权，录制演示，整理文档并预留提交修正时间。']],[1.94,4.56])
heading('开源交付')
para('依照[赛事要求](https://oshwhub.com/activities/ai-hardware-tool-ecosystem)和[报名 FAQ](https://oshwhub.com/article/article_lmhssouw)，保留连续的开发记录，交付 GitHub 公开源码、中文 README、目标验收表、可运行案例及演示视频。README 与视频简介保留 #嘉立创EDA AI生态热身赛。',True)
d.save(out/'AssemblyPilot 项目说明.docx')

