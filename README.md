# AI 生成 PLC 梯形图与 HMI 工作流

> **复制给你的 Agent（豆包、DeepSeek Harness、WorkBuddy 等）即可获取 PLC 生成工作流：自动生成西门子博图 TIA Portal 梯形图、HMI 画面、变量表与标准工程模板。**

[![Validate SimaticML & HMI Templates](https://github.com/WM6116/tia-simaticml-plc-templates/actions/workflows/validate.yml/badge.svg)](https://github.com/WM6116/tia-simaticml-plc-templates/actions/workflows/validate.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](./pyproject.toml)
[![TIA Portal V15+](https://img.shields.io/badge/TIA_Portal-V15%2B_Openness-009999)](./openness-cli/README.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)

---

## 直接复制给 AI 助手（豆包 / DeepSeek Harness / WorkBuddy 等）

把下面整段提示词复制给你的 AI 编程助手（选能读写本地文件、能执行命令的 Agent 模式），再把“我的需求”改成你要做的设备或流程。如果助手还没有仓库，先让它打开或克隆 `https://github.com/WM6116/tia-simaticml-plc-templates`。

```text
请使用仓库 https://github.com/WM6116/tia-simaticml-plc-templates 帮我生成一套 PLC 梯形图和 HMI 程序。

开始前先克隆或打开这个仓库，并读取根目录的 AGENTS.md、docs/ai-automation.md 和 docs/ai-developer-guide.md，严格按里面的工作流执行。请用大白话中文告诉我每一步在做什么，不要让我手动改代码或手写 XML。

我的需求：
（在这里用大白话写：设备或场景、输入、输出、流程步骤、定时器/计数器、停止/急停/互锁/报警、HMI 要显示什么、目标工程路径（如有）、电脑上是否装有 TIA Portal。）

执行要求：
1. 先用大白话复述需求，并列出输入/输出点位、流程步骤、定时器/计数器、互锁报警和 HMI 画面清单。缺少的关键信息先问我；可合理默认的先标注假设。
2. 在 templates/ 下新建独立模板目录并编写 build.py，只使用仓库的 plc_toolkit（lad / hmi / sfc / checker）生成梯形图、HMI 画面、变量表等产物；不要手写或手改 XML，不要修改已有模板。
3. 运行新模板的 build.py 和全仓 python -m unittest discover -s tests -v；必须通过离线审计（status = PASS）且测试全部通过，不通过就修复重跑。
4. 如果本机有 TIA Portal V15+、Openness 和 .NET Framework csc.exe：先备份目标 .ap15 所在整个工程目录并导出基线，再编译 openness-cli，生成 UTF-8 无 BOM 的 job.txt（实例 DB 先于主程序块，再导入变量表、HMI 变量表和 HMI 画面，最后 compileall 和 save），运行 tia.exe batchfile job.txt。只有顶层 failed = 0 且 compileall 结果中每个设备 ok = true、errors = 0 才能说“TIA 编译通过”。不通过就修复重试，最多 5 轮；仍失败就停下来把原始错误和已有产物交给我。
5. 如果本机没有 TIA 环境，就交付离线生成文件，并在报告里明确写“未在 TIA Portal 中编译验证”。
6. 最后用大白话告诉我：生成了哪些文件、放在哪里、离线测试结果、TIA 编译结果（errors 数量）、还需要我人工做什么。
不要自动下载到真实 PLC 或真实硬件；不要使用或提交密码、Token、虚拟机配置或本机私有路径；除非我明确要求，不要 git commit 或 git push。

我的需求：
（在这里用大白话写你的设备/流程/按钮/指示灯/定时器/HMI 画面要求。）
```

需要更详细的需求清单可以参考 [需求单模板](./ai/requirement-template.md)；同一段提示词的单独版本在 [ai/prompts/plc-full-project.md](./ai/prompts/plc-full-project.md)。

---

## 从这里开始

想自己改模板、写生成脚本，或者了解底层原理，从这里开始：

| 你想做什么 | 从哪里开始 |
|---|---|
| 先让 AI 助手按仓库规则工作 | [AGENTS.md](./AGENTS.md) |
| 自己安装环境、运行命令、看 API 示例 | [docs/ai-developer-guide.md](./docs/ai-developer-guide.md) |
| 总览两条路线与自动化边界 | [docs/ai-automation.md](./docs/ai-automation.md) |
| 了解 SimaticML 梯形图 V15 规则 | [docs/simaticml-v15-rules.md](./docs/simaticml-v15-rules.md) |
| 绑定 HMI 变量与画面 XML | [docs/hmi-xml-binding-guide.md](./docs/hmi-xml-binding-guide.md) |
| 查看 Openness 批处理指令与验收 JSON | [docs/openness-batch-protocol.md](./docs/openness-batch-protocol.md) |
| 编译 `tia.exe` 与批处理示例 | [openness-cli/README.md](./openness-cli/README.md) |
| 直接使用 7 套标准 PLC 工程模板 | [templates/](./templates/) |

---

## 这个仓库能做什么

无需在开发机或云端 CI 安装庞大的 TIA Portal，即可通过纯 Python 代码生成符合西门子 Openness 规范的 **SimaticML `FlgNet/v2` 梯形图（`OB` / `FC` / 系统实例 `DB`）**、**SCL 结构化算法块**、**WinCC 触摸屏变量表与监控画面 XML** 及 **高分辨率 SFC 顺序功能图**，并在导入博图前对地址冲突与 XML 结构规则进行离线校验（已覆盖规则见下文校验器说明，最终以 TIA Portal 实际编译结果为准）。

---

## 1. 架构概览

```mermaid
flowchart LR
    A["Python 模板定义 (build.py)"] --> B["plc_toolkit.lad / hmi / sfc"]
    B --> C["离线校验器 (plc_toolkit.checker)"]
    C --> D["标准产物 dist/ (*.csv, *.xml, *.scl, sfc.png)"]
    D --> E["openness-cli (Tia.cs -> tia.exe)"]
    E --> F["TIA Portal V15+ 工程一键导入与编译校验"]
```

- **离线生成层 (`src/plc_toolkit/`)**：
  - `lad.py`：SimaticML `FlgNet/v2` 梯形图 DSL 构建器（内置 `TON`/`CTU`/`Move`/`Cmp`/`Add`/`Sub`/`Mul`/`Div`/`Sqrt`/`FC Call` 及 V15 严格规则离线断言）。
  - `hmi.py`：WinCC Classic（精智/精简面板）绝对地址变量表（含 `Real` `IEEE754` 自动编码）与全局十六进制重编号画面生成器。
  - `sfc.py`：IEC 61131-3 风格顺序功能图（SFC）自动排版渲染器。
  - `checker.py`：跨文件离线一致性审计器（位级 `%I/%Q/%M` 地址重叠检测 + LAD 未声明符号拦截 + HMI 悬空变量绑定检测）。
- **Openness 导入层 (`openness-cli/`)**：单文件零第三方依赖的 C# Openness 批处理桥接器，支持自动附着已打开的博图进程秒级导入编译。

---

## 2. 标准工程模板目录 (`templates/`)

| 编号 | 模板目录 | 编程语言 | 核心工业控制特性与亮点 | 配套 HMI & SFC |
|---|---|---|---|---|
| `00` | [`00-blank-starter`](./templates/00-blank-starter) | 纯 LAD | **新项目空白脚手架**：起保停自锁回路 + 1s 心跳定时器，复制即用 | 1 画面 |
| `01` | [`01-timer-chaser-lights`](./templates/01-timer-chaser-lights) | 纯 LAD | **定时器流水灯控制**：1s `TON` 节拍推进、四路正序/逆序一键切换 | 1 画面 + SFC |
| `02` | [`02-traffic-light-4way`](./templates/02-traffic-light-4way) | 纯 LAD (28段) | **十字路口交通灯**：绿灯时长可调、红灯自适应计算、最后5s绿闪、夜间黄闪、紧急全红20s中断恢复、绿绿/绿黄互锁 | 四向路口画面 + SFC |
| `03` | [`03-industrial-washer`](./templates/03-industrial-washer) | 纯 LAD (25段) | **工业洗衣机控制**：高低水位联动、3 `TON` + 4 `CTU` 双层循环计数、高速脱水、过载急停保护 | 1 画面 + SFC |
| `04` | [`04-industrial-batch-mixer`](./templates/04-industrial-batch-mixer) | 纯 LAD (32段) | **工业搅拌机多配方系统**：3档浮点质量自动换算配方时长、快速/精细/自定模式窗口锁存、中途手动排料与急停保护 | 现代暗色工业画面 + SFC |
| `05` | [`05-right-triangle-solver`](./templates/05-right-triangle-solver) | 纯 LAD (9块) + SCL | **直角三角形几何计算**：模块化算术/业务 `FC` 嵌套调用、`IEEE754 Real` 运算、非法边长保护，附等效 SCL 对照 | 4 画面导航互跳 |
| `06` | [`06-pythagorean-grader-scl`](./templates/06-pythagorean-grader-scl) | 纯 SCL (3模块) | **勾股定理计算模板**：演示精简 `SCL` 公式块外部源导入与浮点 HMI I/O 域绑定 | 3 独立画面 |

---

## 3. 快速开始（如何使用本模板新建项目）

### 方式 A：在 GitHub 上直接作为模板使用（推荐）
1. 作为 GitHub 仓库使用时，进入仓库 **Settings → General**，勾选 **`Template repository`**。
2. 此后新建任何 PLC 项目，只需点击仓库右上角绿色的 **`Use this template` → `Create a new repository`**。
3. 复制 `templates/00-blank-starter` 为你的新课题目录，编辑 `PLC_TAGS` 与梯形图网络，运行 `python build.py` 即可产出全套可导入 XML。

### 方式 B：一键离线构建与测试（无需安装博图）

```powershell
# 1. 安装依赖（仅 SFC 绘图依赖 Pillow，核心 XML 生成与校验零第三方依赖）
pip install -e .

# 2. 单独构建并校验任意模板
python .\templates\04-industrial-batch-mixer\build.py

# 3. 运行全仓自动化测试（重构建全部 7 套模板并执行跨文件一致性审计）
python -m unittest discover -s tests -v
```

---

## 4. 导入西门子 TIA Portal 真实工程

当需要在安装了 TIA Portal V15+ 的 Windows 机器上将 `dist/` 产物导入 `.ap15` 工程时，详见 [`openness-cli/README.md`](./openness-cli/README.md)：

```powershell
# 1. 使用系统自带 .NET Framework csc.exe 一键编译 Openness CLI
powershell -ExecutionPolicy Bypass -File .\openness-cli\build.ps1

# 2. 批处理导入变量表、程序块、HMI 画面并执行全编译校验
.\openness-cli\bin\tia.exe batchfile .\job.txt
```

## 5. 核心技术避坑文档 (`docs/`)

- [SimaticML `FlgNet/v2` 梯形图生成与 V15 严格校验规范](./docs/simaticml-v15-rules.md)
- [WinCC Classic (Comfort/Basic) 绝对地址变量绑定与画面生成指南](./docs/hmi-xml-binding-guide.md)
- [Openness CLI 批处理指令协议速查](./docs/openness-batch-protocol.md)
- [AI 全自动出图工作流总览](./docs/ai-automation.md)
- [开发者指南：用代码生成 PLC 梯形图与 HMI](./docs/ai-developer-guide.md)
- [复制给 AI 助手的提示词](./ai/prompts/plc-full-project.md) · [需求单模板](./ai/requirement-template.md)

---

> 商标说明：Siemens、SIMATIC、TIA Portal、WinCC 为 Siemens AG 的商标。本项目为独立开源工具，与 Siemens AG 无关联，也不包含其任何商业软件或授权文件。
