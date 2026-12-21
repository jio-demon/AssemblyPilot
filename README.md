# AssemblyPilot

屏幕支架装好后，螺丝刀还能伸到主板安装孔吗？如果先锁主板，支架又能不能沿导轨滑入？AssemblyPilot 结合嘉立创 EDA 工程、STEP 模型和指定工序，检查零件移动路径与工具空间，搜索可行顺序并对比改版结果。

**[下载 Windows 工作台和示例工程](https://github.com/jio-demon/AssemblyPilot/releases/tag/v0.3.0)** · [使用说明](AssemblyPilot-Desktop/README.md) · [操作视频](AssemblyPilot-Desktop/samples/AssemblyPilot-0.3-使用讲解.mp4) · [开发记录](https://github.com/jio-demon/AssemblyPilot/issues/1)

## 第一次复验

1. 在 Windows x64 上安装 `AssemblyPilot-0.3-Setup-x64.exe`。这是未签名的试用构建，依赖 .NET Framework 4.8 和 WebView2 Runtime。
2. 解压 `AssemblyPilot-R03.zip`，在工作台中选择 `AssemblyPilot-R03` 目录。已克隆仓库时可直接选择同名目录。保留工程内的 `stage0`、`reports` 和 `checks`。
3. 先选 C，定位 H3，观察支架对批杆的遮挡。再切到 C2，查看增加 Ø9 mm 工具孔后的复验结果。推荐顺序是先装空支架，再插主板、锁 H3，之后插屏。
4. 把批杆直径从 6.4 mm 改为 10 mm 再复验，预期 C2 再次受阻。改回 6.4 mm 后可播放装配过程。

当前结果限于名义尺寸、给定工具和刚体直线运动。面板暂缓投板，实物装配、供电和联调仍待验证。

## 源码与资料

| 目录 | 内容 |
| --- | --- |
| [Windows 工作台](AssemblyPilot-Desktop/) | C# 宿主、React 和 Three.js 界面、Python 引擎、构建脚本、验证脚本及[评审样例](AssemblyPilot-Desktop/samples/) |
| [R0.1](AssemblyPilot/) | 初版面板、六个装配案例、投板前复核 |
| [R0.2](AssemblyPilot-R02/) | 带屏支架方案、EDA 工程、STEP 模型和回归报告，另见[首板核对单](R02-首板核对单.html) |
| [R0.3](AssemblyPilot-R03/) | 分步插屏方案、[物料表](AssemblyPilot-R03/BOM/)、[装配案例](AssemblyPilot-R03/stage0/cases/)和[复验记录](AssemblyPilot-R03/reports/verification.json) |
| [KeyMini](KeyMini/) | 小型按键板导入测试工程、物料表及 STEP |
| [立项材料](立项材料/) · [预研](预研/) · [采购与复核资料](outputs/) | 项目目标、工具验证、装配调研和采购核对表 |

各面板目录的 `p0` 保存对应版本的求解代码，`tools` 保存工程生成与核对工具。构建工作台需保留这些目录的相对位置。Python 环境可参考[依赖版本](预研/装配调研/wrench-deps.txt)重建，构建和验证命令见[开发与核验](AssemblyPilot-Desktop/README.md#开发与核验)。本地打开工程中的 HTML 报告时，请先下载或克隆完整目录。

## 版本记录

2026-12-21 首次归档建仓前的开发成果。[安装包和工程包校验值](SHA256SUMS.txt)对应发布附件。历史安装包和阶段压缩包保留各自生成时的内容。

#嘉立创EDA AI生态热身赛
