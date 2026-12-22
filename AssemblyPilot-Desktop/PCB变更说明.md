# PCB 副本变更

入口在 `engine/pcb_change.py`。源码从相邻的 `AssemblyPilot-R03/p0` 加载 `eda.py`，打包后优先使用引擎同目录文件。只从应用目录加载代码。

## 调用约定

```python
from pathlib import Path
from engine.pcb_change import preview, apply_copy

project = Path("D:/samples/KeyMini/KeyMini.eprj3")
changes = [
    {"kind": "component", "ref": "J1", "dx": 1, "dy": 0},
    {"kind": "outline", "width": 54, "height": 32},
]
proposal = preview(project, changes)
```

`preview(project, changes)` 只读检查布局，不写文件，不启动客户端。移动安装孔使用 `{"kind":"hole","id":"b0cdda462b8ce7e7","dx":0.25,"dy":-0.5}`，其中 `id` 应从当前 `read_design(project)["holes"]` 取得。所有数值均为 mm。平移沿 EDA 原始坐标正负方向，板框固定原最小 X、最小 Y 角，保留折线方向。每个目标每次只能出现一次。

调用方展示 `summary`、`issues` 和 `warnings`，在用户确认后调用 `apply_copy(project, changes, mode, destination, executable=None)`。`destination` 是原工程目录外尚不存在的新目录，父目录须已存在。不同候选使用不同目录。接口无预览令牌，应用前由调用方核对 `proposal["source"]` 与当前 `eda.source_files(project)`，如有变化须重新预览及确认。后端会按当前文件重新计算，并在复制和发布前复查 EDA 源文件摘要。

| 字段 | 含义 |
| --- | --- |
| `summary`、`issues` | 摘要及阻断原因列表。空列表只代表本次操作成功 |
| `path` | `apply_copy` 成功时为新副本内 `.eprj3` 的绝对路径，失败为空字符串 |
| `warnings` | 成功时列出保留旧走线、关联资料过期或焊盘校验不足等风险 |
| `source`、`copySource` | 成功时的输入摘要和保存后副本摘要，预览只返回前者 |
| `size`、`components`、`holes` | 拟修改后的板框尺寸、位号与安装孔，沿用 `read_design` 坐标，保存时有 mil 舍入 |
| `reconnected` | 本次改写的直线端点数，预览与纯布局为 0 |
| `diffs`、`affectedNets` | 各目标前后坐标或尺寸，以及移动器件涉及的引脚网络 |
| `disconnected` | 可解析的移动焊盘中没有接触同网直线的网络，无法覆盖铜区或完整连通图 |
| `newViolations` | 存在同版原始回读时，与其 DRC 详细条目的差集。原始回读缺失时不显示对比 |
| `drc`、`details` | 未执行或回读失败时为 `null`。完成客户端检查后返回布尔值和明细 |
| `release` | 始终为 `false`，结果仅供评审 |

## 数据边界

- 支持独立目录内的单板矩形折线 `.eprj3`。`R` 类型板框仅支持建模，预览和改板都会被拒绝。拒绝链接、特殊文件、重复目标、锁定图元、非有限值及越界修改。对副本完整复制工程文件夹，在目标 PCB 文档末尾追加更高票号的图元记录，保留旧记录、其他文档及未知字段。重新解析并核对对象、尺寸、层叠和图元后才将暂存目录改名为目标目录。
- `layout` 移动器件及有坐标的从属属性、非金属化圆孔或板框。原走线保持原位，可能断网。独立丝印、孔标记、铺铜、坐标表、外壳、PCBA STEP、旧回读和制造文件不会自动更新。保留的历史文件须重新核对，不能直接沿用。工程目录外的装配案例和报告不会随副本复制。
- `route` 在布局上尝试把原有同网络、同层或通孔焊盘中心的 `LINE` 端点同步移位，保留线宽、网络和其他端点。只动孔或板框时不移动走线。移动器件时要求内嵌顶层零旋转封装、普通圆焊盘、无引脚交换。无法识别连接、存在过孔或铜区、已锁线端、断开原有分支或检测到异网相交时拒绝保存。仅预览布局成功仍可能重连失败。
- 本地检查覆盖器件中心、安装孔、可解析的圆焊盘和顶底层直线的部分几何冲突。未验证完整封装外形、全部连通性、线距规则、阻抗和可制造性。不会自动寻路、移动其他器件或生成过孔。
- `executable=None` 时仅做本地校验。传入可信的 `lceda-pro.exe` 时，按板卡 UUID 和索引名称在独立临时目录重开。要求客户端空闲并处于本地或半离线模式。重建铺铜、检查 DRC 并导出 STEP，核对回读版本、网络、器件位置、层、角度和圆孔。失败不发布目标目录，成功把 `capture.json` 和 `eda.step` 放入新副本的 `reports`。原板同名 PCBA 模型在副本内添加 `原版待复核-` 前缀以免误关联。工作台另用副本与当前结构参数做装配复验，需复查缺模和装配风险。

## 离线回归

在 `AssemblyPilot-Desktop` 目录使用 PowerShell 执行 `& '../../预研/装配调研/.wrench/Scripts/python.exe' -B -X utf8 check-pcb-change.py`。每项测试均使用 KeyMini 临时副本，逐字节比较变更前后的源目录。客户端检查由模拟回读覆盖，不启动 EDA 或渲染。
