# AssemblyPilot Desktop 内置技能第三方声明

内置技能版本 1.0.0。AssemblyPilot 对以下规则进行了中文改写、拆分和补充，分别用于用户选择的任务。原作者未参与本应用的验证。改编范围限于文本规则，未引入上游脚本、运行时、工程、器件库、模型或图片。用户另行导入的技能按各自的许可处理。

## easyeda/easyeda-eprj3-skill

作者为 easyeda-eprj3-skill contributors。上游版本 2.2.13，提交 [93c2598e19ca433f833a32ad727aaaf3543c37ac](https://github.com/easyeda/easyeda-eprj3-skill/tree/93c2598e19ca433f833a32ad727aaaf3543c37ac)。[原许可](https://github.com/easyeda/easyeda-eprj3-skill/blob/93c2598e19ca433f833a32ad727aaaf3543c37ac/LICENSE)及随包副本 `skills/LICENSE-easyeda.txt`。

- `analyze` 与 `pcb` 改编自 `SKILL.md`、`docs/workflow.md` 和 `docs/checks.md`。保留约束确认、局部修改保护、网表和 DRC 分项核验，加入工程快照、变更确认和副本复验要求。
- `parts` 与 `board` 改编自 `docs/checks.md` 的焊盘与三维核验规则，参考 `scripts/audit3d.js` 中的缺模、导出与映射状态。增加模型可信范围、位姿和实例管理。
- 移除客户端操作、脚本执行、自动布线和发布流程，改由模型提出结构化建议，宿主在本地验证。

```text
MIT License

Copyright (c) 2026 easyeda-eprj3-skill contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## misko/prompt2device

作者为 misko。上游 `pcb-enclosure` 以提交 [26e5b4f7c123d59d2ad2094c0ee4e6de357d7651](https://github.com/misko/prompt2device/tree/26e5b4f7c123d59d2ad2094c0ee4e6de357d7651/skills/pcb-enclosure) 标识版本。[原许可](https://github.com/misko/prompt2device/blob/26e5b4f7c123d59d2ad2094c0ee4e6de357d7651/LICENSE)及随包副本 `skills/LICENSE-misko.txt`。

改编自 `skills/pcb-enclosure/SKILL.md` 和该包 `references/` 下的文档。取消特定项目路径、KiCad、打印及发布工具依赖，改为当前项目坐标、宿主参数和本地证据。

- `shell` 根据 `connector-access.md` 改写接口归类和插头空间，增加分型面、开孔及支承复核。
- `assembly` 根据 `assembly-and-motion.md` 改写装配状态和连续运动约束，增加工具进退与预接线步骤。
- `verify` 根据 `verification-and-release.md` 区分几何、运动、实物和过期证据。
- `optimize` 根据 `first-article-iteration.md` 改写首件追因及承载路径检查，增加候选比较和复验范围。

```text
MIT License

Copyright (c) 2026 misko

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
