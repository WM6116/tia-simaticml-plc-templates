# AGENTS.md — 给 AI 编程助手的入口说明

本仓库用于生成西门子 TIA Portal V15+ 的 SimaticML 梯形图、HMI 画面、SCL 块与离线校验报告，并通过 Openness CLI 导入真实工程进行编译验证。

任何 AI 编程助手在动手前，必须先阅读这些文件：

- [AI 自动化总览](docs/ai-automation.md)
- [开发者指南](docs/ai-developer-guide.md)
- [SimaticML V15 严格规则](docs/simaticml-v15-rules.md)
- [HMI XML 绑定指南](docs/hmi-xml-binding-guide.md)
- [Openness 批处理协议](docs/openness-batch-protocol.md)

## 两种使用方式

1. **直接把提示词交给你的用户（豆包、DeepSeek Harness、WorkBuddy 等 Agent）**：用大白话中文说明“文件在哪、下一步做什么、需要我确认什么”，不要要求用户自己改代码或手写 XML。
2. **想自己动手改代码、扩展模板的开发者**：给出明确的文件路径、命令、接口和验收依据。

## 强制工作流程

1. **先整理需求**：列出输入/输出点位、工艺步骤、定时器/计数器、互锁与报警、HMI 画面、目标工程路径和是否具备 TIA Portal 环境。缺失且会影响正确性的内容先用大白话询问；可合理默认的先标注假设。
2. **只通过生成器生成**：在 `templates/<编号>-<英文短名>/build.py` 中使用 `plc_toolkit.lad` / `hmi` / `sfc` 生成产物；新增模板放在新目录，不改既有模板。
3. **离线验证**：运行新增模板的 `build.py` 和 `checker.audit_template_dist(DIST)`，并运行全仓 `python -m unittest discover -s tests -v`；测试必须全部通过。
4. **TIA Portal 导入与编译（仅当本机具备环境时）**：先备份 `.ap15` 所在整个工程目录并导出基线，再使用 `openness-cli` 导入、`compileall`、`save`。只有顶层 `failed=0` 且 `compileall` 的每个设备结果 `ok=true`、`errors=0` 才能说“编译通过”。
5. **交付与说明**：给出产物路径、需求映射、测试/编译证据、未完成项和人工步骤；没有实际执行过 TIA 编译时必须写明“未在 TIA Portal 中编译验证”。

## 硬性约束

- 不得手写或手改 SimaticML XML、HMI XML、CSV 或 `dist/` 产物充当最终成品；最终产物必须能由 `build.py` 重现。
- 不得使用 `plc_toolkit` 尚未支持的指令或 XML 结构来碰运气；超出能力范围时先停下说明，并给出扩展方案和测试。
- 覆盖导入前必须备份整个 `.ap15` 工程目录并保留导出基线；`Override` 会整块替换旧内容。
- 不得伪造测试结果或编译结果；未执行就明确说未执行。
- 不得自动下载到真实 PLC 或真实硬件；PLCSIM 下载和 HMI 运行仿真按当前环境限制作为人工确认步骤，且安全相关逻辑（急停、互锁、过载等）必须由人复核。
- 不得把密码、Token、虚拟机配置、本机用户路径、诊断日志写入仓库或提交历史。
- 除非用户明确要求，不要执行 `git commit`、`git push`、打 tag 或创建 Release。

## 验收口令（必须同时满足）

- 离线：`build.py` 退出码 0，`audit_template_dist` 返回 `status = PASS`，全仓测试 OK。
- TIA：批处理 JSON 顶层 `failed = 0`，`compileall.results` 中每个设备 `ok = true` 且 `errors = 0`。
- 以上任一未执行或未通过，交付说明中必须明确写出真实状态。
