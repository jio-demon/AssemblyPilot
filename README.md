<p align="center">
  <img src="docs/images/assemblypilot.svg" width="100%" alt="AssemblyPilot · 装配路径验证、结构估算与制造资料核对">
</p>

<p align="center">
  <strong><a href="examples/WhaleStrum-R2/README.md">鲸拨 R2 实战</a></strong>　·　
  <a href="AssemblyPilot-Desktop/Contour.md">异形装配手册</a>　·　
  <a href="https://github.com/jio-demon/AssemblyPilot/releases/tag/v0.6.2">下载 Windows 版 0.6.2</a>　·　
  <a href="docs/releases/v0.6.2.md">更新说明</a>　·　
  <a href="AssemblyPilot-Desktop/批量试装.md">批量试装手册</a>　·　
  <a href="AssemblyPilot-Desktop/AI工作台.md">AI 工作台手册</a>　·　
  <a href="#快速上手">快速上手</a>　·　
  <a href="#已实现功能">已实现功能</a>　·　
  <a href="#开发计划">开发计划</a>
</p>

**隔柱能对上四个安装孔吗？键帽会不会碰到外壳？** AssemblyPilot 在 Windows 上读取嘉立创 EDA 专业版工程，把主板和机械件放进同一套坐标系，检查最终位置与装入路径。你可以在本地完成试装、回放和 STEP 导出，也可以接入 AI 辅助识别和优化。

> **0.7 预览 · 异形装配与鲸拨 R2**：[中文实战视频 · 5 分 09 秒](examples/WhaleStrum-R2/AssemblyPilot-WhaleStrum.mp4) · [可编辑便携工程](examples/WhaleStrum-R2/WhaleStrum-R2.apilot) · [操作与构建](AssemblyPilot-Desktop/Contour.md) · [验收记录](examples/WhaleStrum-R2/README.md)。从真实 EDA 板框读取直线和圆弧，沿轮廓生成上下基础壳；也可切换到定制分件，定位干涉、替换零件、复验，并另存可编辑工程。这是 Windows 源码预览，尚未提供 0.7 签名安装包。

> **0.6.3 源码 · 混合装配**：[闭盖示例与操作步骤](AssemblyPilot-Desktop/混合装配.md) · [实录演示 · 中文字幕](AssemblyPilot-Desktop/samples/AssemblyPilot-0.6.3-中文演示.mp4) · [更新说明](docs/releases/v0.6.3.md)。试装后可保留导入件，按参数补空位，或确认 AI 建议后生成零件。位置清单、路径干涉、公差和人工复核分别报告。

![AssemblyPilot 0.7 预览版中的鲸拨 R2：奶油色和弦键、珊瑚橙尾键与墨蓝底壳，右侧是定制分件列表和实体复验区。](docs/images/whalestrum-07.png)

*鲸拨 R2 · 0.7 预览版的真实工作台截图。示例由异形 EDA 板框、23 组简化器件包络和「潮汐」定制壳组成，属于静态设计评审，不是可投产整机。*

## 快速上手

**体验最新的异形装配流程：** [观看鲸拨实战](examples/WhaleStrum-R2/AssemblyPilot-WhaleStrum.mp4) · [取得便携示例](examples/WhaleStrum-R2/WhaleStrum-R2.apilot) · [阅读 0.7 预览手册](AssemblyPilot-Desktop/Contour.md)。0.7 当前需从源码构建 Windows 预览版，运行时与依赖不随仓库分发。

**安装 0.6.2 稳定发布附件：**

[下载安装包](https://github.com/jio-demon/AssemblyPilot/releases/download/v0.6.2/AssemblyPilot-0.6.2-Setup-x64.exe) · [下载 KeyMini 工程与六件试装样例](https://github.com/jio-demon/AssemblyPilot/releases/download/v0.6.2/AssemblyPilot-0.6.2-KeyMini.zip) · [核对 SHA-256](SHA256SUMS.txt)

0.6.2 为未签名的 Windows x64 预发布版，需 .NET Framework 4.8 和 Edge WebView2 Runtime。退出正在使用的 0.6 系列版本后安装。解压示例并保留相邻文件夹，点击 **打开 EDA 工程**，选择 `KeyMini/KeyMini.eprj3`，核对左下角的四个安装孔和右侧的主板 STEP 状态。

### 已有外壳或结构件

1. 点击 **导入零件**，选中 `Parts` 里的六个 STEP。每个文件按一个刚体移动，主板已关联，无需再次导入。
2. 在 **AI 识别** 核对角色。离线可点 **使用现有角色 → 设置配合**。展开零件，检查底壳、四个隔柱和键帽。可指定孔号或顶面位号。
3. 到 **试组装** 点 **单轮试装**。打开 **干涉与公差**，点击三维区下方的 **回放**。样例有七个动作，检查隔柱是否分别落在 H1 到 H4，键帽是否对准 SW1。
4. 如有干涉，点问题定位零件，修改目标、转角或偏移后 **应用并验证**，也可去 **自动优化** 比较候选。到 **确认导出** 核对版本号，接受方案并导出 STEP 评审包。

### 需要从主板生成外壳

在 **助手** 点击 **智能外壳与自动避让 · 本地**。到 **参数** 填写实测偏差，在 **验证** 检查内腔、开孔和最坏间隙。已有机械件试装与参数外壳分别生成候选，暂不自动合并。可直接用仓库里的 [KeyMini 主板工程](KeyMini/) 练习。

> [!NOTE]
> STEP / STP 使用实体，STL 只使用包围盒。没有轴孔数据时无法判断径向公差。回放可能带有风险提示。请在加工前复核尺寸、工具空间、紧固与实物配合。

### 可选的 AI 服务

在 **AI 服务** 填写 OpenAI 兼容地址、API Key 和模型名，先 **测试连接**，再 **保存设置**。可只识别零件，也可带着「M06 是 SW1 的键帽」等要求发起试装。连接测试可能计费。

打开工程和本地建模无需密钥。手动发起 AI 任务会向所选服务发送工程摘要。局域网私有 IP 可使用 HTTP，密钥和资料会明文传输，请仅在可信网络使用。[服务设置与数据范围](AssemblyPilot-Desktop/AI工作台.md#资料与权限) · [第三方技能来源及许可](AssemblyPilot-Desktop/THIRD_PARTY_NOTICES.md)

**复杂板实测**　四层徽章工程共 295 个位号。单列 1 个二维码后，294 个器件均匹配到客户端 STEP。0.4 生成 300 个可预览部件，0.5 智能改壳后增加 4 个支撑垫块。仍有一处微小相交和一项网表问题。[0.4 实测](AssemblyPilot-Desktop/复杂板实测.md) · [0.5 实测](AssemblyPilot-Desktop/0.5-验收记录.md)

<details>
<summary>原工作台教程 · R0.3 面板支架与工具路径</summary>

**屏幕支架装好了，螺丝刀还能伸到 H3 安装孔吗？** 如果先把主板锁好，支架又能沿导轨滑进去吗？用下面的 R0.3 示例比较两版支架。[观看原工作台演示 · 1 分 53 秒](AssemblyPilot-Desktop/samples/AssemblyPilot-0.3-使用讲解.mp4)

![R0.3 工作台在三维模型中标出 H3，右侧显示 C2 方案仅有一条可行顺序](docs/images/workbench.png)

*智能家居面板 R0.3 · 左侧可隐藏零件，中间可旋转和分解模型，右侧可定位阻挡点、查看依据和建议顺序。*

### 1. 打开示例工程

下载并解压 [R0.3 示例工程](https://github.com/jio-demon/AssemblyPilot/releases/download/v0.3.0/AssemblyPilot-R03.zip)，保留完整目录。已克隆仓库可直接使用 [AssemblyPilot-R03](AssemblyPilot-R03/)。下文的 R0.3 指面板设计版本，请在原工作台中复验。

启动工作台，点 **选择文件夹**，选中包含 `stage0`、`checks` 和 `reports` 的 `AssemblyPilot-R03` 目录。也可以点 **打开 EDA 工程**，选择 `stage0/PanelR03/PanelR03.eprj3`。普通复验无需启动嘉立创 EDA 客户端。

### 2. 比较两版支架，再换一把螺丝刀

在顶部切换方案，等待复验完成。进入 **检查 → 定位 H3**，展开 **检查依据与批杆尺寸**。按下表依次操作，观察同一安装孔的结论如何变化。

| 试一次 | 预期结果 | 原因 |
| --- | --- | --- |
| 选 [C](AssemblyPilot-R03/reports/C.json)，批杆 Ø6.4 mm | 装配受阻 | 先装支架会挡住批杆，先装主板又会挡住支架的定位舌。 |
| 切到 [C2](AssemblyPilot-R03/reports/C2.json)，保持 Ø6.4 mm | 仅一条顺序可行 | 支架增开 Ø9 mm 工具孔，批杆能通过。主板仍会挡住支架，所以要先装空支架。 |
| 保持 C2，把批杆外径改为 `10`，点 **更新复验** | 再次受阻 | 批杆比工具孔更粗。换序也无法消除这处遮挡。 |

把外径改回 `6.4` 并再次点 **更新复验**。此时同轴孔的单侧名义余量为 **(9 − 6.4) ÷ 2 = 1.3 mm**。在 **对比** 中可以回看改版前后的差异。

### 3. 回放安装过程

<table>
  <tr>
    <td width="50%"><img src="docs/images/h3-clearance.png" alt="定位 H3 后，蓝色批杆穿过工具孔，右侧可编辑批杆外径"></td>
    <td width="50%"><img src="docs/images/playback.png" alt="第 13 个动作，主板已锁紧，屏幕 CN1 即将垂直插入 J1"></td>
  </tr>
  <tr>
    <td valign="top"><b>看工具能否进退</b><br>蓝色区域表示批杆经过的空间。选中 H3 可查看孔心、孔径和单侧余量。</td>
    <td valign="top"><b>看屏幕何时插入</b><br>拖到第 13 步，主板已经锁紧，此时才把屏幕的 CN1 垂直插入 J1。</td>
  </tr>
</table>

C2 复验通过后，点右上角 **演示 → 播放安装流程**。17 个动作约 30 秒，可逐步查看、拖动时间轴或以 0.5–2 倍速回放。按 `Esc` 返回工作台。

**空支架滑入 → 主板与隔套插入 → 锁 H3 → 补锁其余四颗螺钉 → 插屏 → 合盖 → 用 M7 深套筒锁紧螺母 → 压入旋钮帽**

播放按钮不可用时，先回到 **检查** 确认路径完整、没有阻挡，并等待最新复验完成。

### 4. 导出评审资料

点 **导出评审包**，解压 ZIP 后打开 `仅供评审.html`，查看问题、建议步骤和待确认事项。同包 JSON 记录复验结果和文件索引。

[下载 C 与 C2 对比样例](AssemblyPilot-Desktop/samples/PanelR03-C-C2-仅供评审.zip) · [结构参考样例](AssemblyPilot-Desktop/samples/PanelR03-C2-结构参考-仅供评审.zip) · [五类评审清单样例](AssemblyPilot-Desktop/samples/PanelR03-C2-五类清单-仅供评审.zip)

</details>

## 已实现功能

<table>
  <tr>
    <td width="50%"><img src="docs/images/structure.png" alt="结构面板以蓝框标出估算内腔，金色标出支撑位置"></td>
    <td width="50%"><img src="docs/images/manufacturing.png" alt="制造面板逐项展示电路板、贴装、电子料、标准件和结构件的核对状态"></td>
  </tr>
  <tr>
    <td valign="top"><b>结构 · 外壳需要留多大空间？</b><br>蓝框标出估算内腔，金色标出支撑位置。调整间隙、壁厚、螺钉或隔套后可重算，导出 DXF、简化 STEP、CSV 和 JSON。</td>
    <td valign="top"><b>制造 · 打样前还缺什么？</b><br>逐项检查 PCB、SMT、立创商城电子料、嘉立创 FA 标准件和 3D 打印 / CNC 结构件的现有文件，汇总缺项与核对依据。</td>
  </tr>
</table>

| 工作台 0.6.2 | 现在可以做什么 |
| --- | --- |
| **批量试装** | 导入、替换、复制和管理最多 24 件机械件，按孔数补齐隔柱或螺钉。检查孔轴配合、装入路径和已知轴孔的径向余量。 |
| **候选评审** | 对比前后位姿，隐藏、单显、透明或剖切零件，按版本记录人工确认，导出整机、分组 STEP 和评审记录。 |
| **主板与壳体** | 优先匹配工程 STEP，缺件生成可编辑的待确认包络。按参数生成底壳、上盖、隔柱、紧固件、按键帽等部件。 |
| **AI 与 Skill** | 8 项内置技能支持分析、补模、规划、验证和优化。自动优化最多 3 轮，可中止，候选由用户选择。 |
| **PCB 变更** | 预览位号、孔位、板框及受影响网络。确认后仅写新副本，支持有限的局部重连。[适用条件](AssemblyPilot-Desktop/PCB变更说明.md) |
| **工程与物料** | 读取板框、安装孔和位号，关联 STEP 和 CSV / XLSX 物料表。点击位号定位器件，追查模型或高度缺失。 |
| **路径与工具** | 在给定工序中搜索装配顺序，定位零件干涉，检查螺钉、批杆和套筒的操作空间，查看后续检修步骤。 |
| **改版复验** | 监测输入变化，区分历史报告、缓存和本次结果。仅修改 BOM 时保留有效几何结果，关联文件变更后重新核对受影响的确认项。 |
| **选型与清单** | 核对立创商城 C 编码和用量，从本地 FA 候选表匹配螺钉、隔套或铜柱。库存与下单仍需人工确认。 |

**导入自己的板子**　AI 工作台支持单板、轴对齐的矩形折线和未旋转的 `R` 类型矩形或圆角矩形。`R` 类型暂不支持 PCB 变更。通用装配按指定直线路径检查。原工作台的 R0.2、R0.3 专用工序求解仍需配套的[案例配置](AssemblyPilot-R03/stage0/cases/)。详见[工作台手册](AssemblyPilot-Desktop/README.md)。

> [!IMPORTANT]
> R0.2 和 R0.3 均暂缓投板。数字验证采用名义尺寸、刚体和指定直线路径，尚未完成实物装配、通电及联调。内腔估算还需复核线束、公差等实际空间，评审包和简化 STEP 仅供设计核对。

## 验证案例

示例工程包含六个对照案例。可以用 A 和 B 观察换序的作用，用 C 和 C2 判断是否需要改结构，再用 D1 和 D2 检查异常能否被拦截。

| R0.3 案例 | 预期行为 |
| --- | --- |
| [A](AssemblyPilot-R03/reports/A.json) · 正常装配 | 三种允许的关键工序顺序均可行。 |
| [B](AssemblyPilot-R03/reports/B.json) · 需要换序 | 先插主板、锁 H3，再装支架。 |
| [C](AssemblyPilot-R03/reports/C.json) · 相互阻挡 | 三种顺序均受阻，需修改结构。 |
| [C2](AssemblyPilot-R03/reports/C2.json) · 工具孔改版 | 先装支架、再插主板、最后锁 H3，之后完成插屏等工序。 |
| [D1](AssemblyPilot-R03/reports/D1.json) · 数据缺失 | 指出 J1 实体或高度缺失，要求补充资料。 |
| [D2](AssemblyPilot-R03/reports/D2.json) · 孔位偏差 | 指出 H5 孔位超差，要求复核。 |

仓库已归档的数字回归记录中，[R0.2 通过 29/29 项](AssemblyPilot-R02/reports/verification.json)，[R0.3 通过 34/34 项](AssemblyPilot-R03/reports/verification.json)。其中包含对受阻和异常案例的拦截检查。

## 开发计划

**从一份嘉立创 EDA 工程出发，找出哪里装不上、怎么改、先装什么、需要哪些标准件，最后把同一版本的整机打样资料备齐。**

![目标流程图。解析 PCB、BOM 和 3D 模型后，并行检查结构干涉、规划装配顺序和匹配标准件。修改后自动复验，核对放行后生成 PCB、SMT、立创商城、嘉立创 FA 和 3D 打印或 CNC 五类资料。](docs/images/roadmap.svg)

### P0 · 整机装配验证与制造清单

以 [R0.3 智能家居面板](AssemblyPilot-R03/) 为首个完整案例。每次修改支架、板卡或紧固件后，都要能复验装配路径，并指出哪些制造资料需要更新。

| 功能 | 0.6.2 已有能力 | 下一步目标 |
| --- | --- | --- |
| **真实嘉立创 EDA 工程接入** | 读取 `.eprj3` 板框、位号、封装、焊盘与网络，关联 BOM 和 STEP，支持客户端大文件回读和同会话主板复用。 | 缩短大型 STEP 首次读取和整机导出时间。 |
| **自动装配顺序求解** | 导入件按角色规划顺序并检查直线装入路径。R0.2、R0.3 可在指定工序下区分换序可解与相互阻挡。 | 支持自定义零件组、安装方向和先后约束，并解释多步阻挡关系。 |
| **装配碰撞、螺丝工具检查** | 检查零件移动路径和批杆、套筒的进退空间，可调整批杆尺寸复验。 | 根据干涉位置给出改孔、避让或换工具建议，用实测工具尺寸验证修改效果。 |
| **板壳一致性检查** | 按器件包络和公差预算调整板壳间隙，尝试布置 USB 开孔、LED 顶窗与无孔板支撑。 | 对照实际壳体模型检查板框、固定柱、屏幕窗口、接口开孔和旋钮轴线，标出偏差与关联位号。 |
| **FA 标准件智能选型** | 从本地候选表匹配螺钉、隔套和铜柱，核对长度及可用牙深。 | 按板厚、支撑高度、螺纹和工具空间筛选嘉立创 FA 候选，列出订货号、数量、推荐依据与替代方案。 |
| **整机制造清单** | 核对五类资料并导出评审清单，关联输入变更后撤销过期确认。 | 改版复验后列出受影响的文件和物料，在真实工程上验证从分项确认到同版整机制造资料包的完整流程。 |

**P0 验收示例**　用 C 复现支架与主板相互阻挡，换成 C2 后自动复验，确认 Ø6.4 mm 批杆可通过、Ø10 mm 批杆受阻。再用实物核对屏幕、编码器、工具和五处安装孔，检查对应的五类清单是否与改版一致。

整机制造包要求五类资料全部确认，且装配报告明确放行（`release=true`）。当前示例仍处于评审阶段。实测进度见[开发记录](https://github.com/jio-demon/AssemblyPilot/issues/1)和 [R0.3 首件记录表](AssemblyPilot-R03/实物验证.md)。

### P1 · 装配说明、智能助手与下单联动

| 功能 | 计划交付 |
| --- | --- |
| **三维分步装配说明书** | 在现有工作台回放基础上，导出可在浏览器中独立查看的三维说明书，每步标注零件、方向、工具和注意事项。 |
| **MCP 接口** | 让 AI 助手调用 AssemblyPilot 打开工程、运行检查、查询阻挡原因、对比改版结果并导出评审清单。 |
| **下单页面联动** | 从五类清单跳转至对应下单页面，按平台支持范围带入文件、物料编码、规格和数量，提交前由用户确认。 |

### P2 · 报价与结构自动化

| 功能 | 探索方向 |
| --- | --- |
| **实时自动报价** | 在可用报价接口支持下，按打样数量和工艺汇总五类成本，显示报价时间与未计价项。 |
| **全自动结构修改** | 根据干涉位置和设计约束，在工程副本中自动调整工具孔、开槽或局部避让，复验并展示修改前后的差异。 |
| **外壳自动设计** | 在现有参数化壳体基础上，自动推断接口朝向、显示窗口、无孔固定方式和装配公差，复核插拔与检修路径。 |

## 源码与资料

[构建与核验](AssemblyPilot-Desktop/README.md#开发与核验) · [完整使用说明](AssemblyPilot-Desktop/README.md) · [原工作台视频字幕](AssemblyPilot-Desktop/samples/AssemblyPilot-0.3-使用讲解.srt) · [发布附件校验值](SHA256SUMS.txt)

版本记录　[0.6.2 工作流](docs/releases/v0.6.2.md) · [0.6.1 配合修复](docs/releases/v0.6.1.md) · [0.6 批量试装](docs/releases/v0.6.0.md) · [0.5 智能外壳](docs/releases/v0.5.0.md) · [0.4 AI 工作台](docs/releases/v0.4.0.md)

<details>
<summary>展开仓库目录与版本记录</summary>

| 目录 | 内容 |
| --- | --- |
| [Windows 工作台](AssemblyPilot-Desktop/) | C# 宿主、React 和 Three.js 界面、Python 引擎、构建脚本、验证脚本及[评审样例](AssemblyPilot-Desktop/samples/) |
| [R0.1](AssemblyPilot/) | 初版面板、六个装配案例、投板前复核 |
| [R0.2](AssemblyPilot-R02/) | 带屏支架方案、EDA 工程、STEP 模型、回归报告及[首板核对单](R02-首板核对单.html) |
| [R0.3](AssemblyPilot-R03/) | 分步插屏方案、[物料表](AssemblyPilot-R03/BOM/)、[装配案例](AssemblyPilot-R03/stage0/cases/)和[四阶段报告](AssemblyPilot-R03/reports/index.html) |
| [KeyMini](KeyMini/) | 小型按键板导入测试工程、物料表及 STEP |
| [立项材料](立项材料/) · [采购与复核资料](outputs/) | 项目目标和采购核对表 |

各面板目录的 `p0` 保存对应版本的求解代码，`tools` 保存工程生成与核对工具。构建工作台需保留这些目录的相对位置。请按[构建说明](AssemblyPilot-Desktop/README.md#开发与核验)设置本地几何环境。本地打开工程中的 HTML 报告时，请先下载或克隆完整目录。

2026-12-21 首次归档建仓前的开发成果。历史安装包和阶段压缩包保留各自生成时的内容。

</details>

#嘉立创EDA AI生态热身赛
