# 零代码用户提示词：PLC 梯形图 + HMI 全自动生成

把下面这段提示词整段复制给你的 AI 编程助手，并把最后“我的需求”改成你自己的大白话需求。填写更多细节时可参考 [需求单模板](../requirement-template.md)。

```text
请使用仓库 https://github.com/WM6116/tia-simaticml-plc-templates 帮我完成一套 PLC 梯形图和 HMI 的生成、校验以及（如果有环境）TIA Portal 导入编译。

我没有代码基础，请用大白话中文告诉我每一步在做什么。需要我确认时只问业务问题，不要让我自己改代码、写 XML 或看程序。

## 第一步：先读规则
开始前必须先读取仓库根目录的 AGENTS.md，以及 docs/ai-automation.md、docs/ai-developer-guide.md、docs/simaticml-v15-rules.md、docs/hmi-xml-binding-guide.md。严格按仓库里的规则执行。

## 第二步：整理需求
先用大白话复述我的需求，列成清单：
- 输入/输出点位（名称、类型、地址）
- 工作流程步骤
- 定时器、计数器
- 停止、急停、互锁、报警
- HMI 画面要显示什么、有哪些按钮和指示灯
- 目标工程路径（如果有）以及本机是否有 TIA Portal 环境
如果信息不全，先给出合理默认值并标注假设；会影响安全或正确性的缺失项再问我。

## 第三步：生成程序和 HMI
在仓库的 templates/ 下新建一个独立模板目录，编写 build.py，只使用仓库已有的 plc_toolkit（lad / hmi / sfc / checker）生成产物。不要手写或手改 XML，不要修改已有模板。产物放到该模板的 dist/ 目录。

## 第四步：离线检查
运行新模板的 build.py，确认 checker.audit_template_dist 返回 status = PASS；再运行 python -m unittest discover -s tests -v，确认全部测试通过。不通过就修复并重跑，直到通过。

## 第五步：TIA Portal 导入和编译（仅当本机具备 TIA Portal V15+、Openness 和 .NET Framework csc.exe 时）
先备份目标 .ap15 所在整个工程目录并导出基线；然后编译 openness-cli；按仓库规则生成 UTF-8 无 BOM 的 job.txt（实例 DB 先于主程序块，再导入变量表、HMI 变量表和 HMI 画面，最后 compileall 和 save）；运行 tia.exe batchfile job.txt。
只有批处理 JSON 顶层 failed = 0，并且 compileall 结果中每个设备 ok = true、errors = 0，才能说“TIA 编译通过”。不通过就按错误修，最多尝试 5 轮；仍然失败就停下来，把原始错误和已有产物交给我，不要假装成功。
如果本机没有 TIA 环境，就在报告里明确写“仅完成离线生成与校验，未在 TIA Portal 中编译验证”。

## 第六步：交付
最后给我一份大白话总结，包括：
- 生成了哪些文件、放在哪个文件夹
- 输入/输出点和流程如何对应我的需求
- 离线测试结果
- 是否已在 TIA Portal 中编译成功（附 errors 数量）
- 还需要我人工做什么（例如在 TIA 里下载到 PLCSIM、启动 HMI 仿真、检查急停/互锁）
请不要自动下载到真实 PLC 或真实硬件；不要使用或提交密码、Token、虚拟机配置或本机私有路径；除非我明确要求，不要 git commit 或 git push。

## 我的需求
（在这里用大白话写：设备/场景、输入、输出、流程步骤、定时器/计数器、停止/急停/互锁/报警、HMI 要显示什么、目标工程路径（如有）、是否已有 TIA Portal 环境。）
```
