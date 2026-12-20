# 复制给 AI 助手的提示词：PLC 梯形图 + HMI 全自动生成

把下面这段提示词整段复制给你的 AI 编程助手（豆包、DeepSeek Harness、WorkBuddy 等，需具备读写本地文件和执行命令的 Agent 模式），再把最后“我的需求”改成你的大白话需求。填写更多细节时可参考 [需求单模板](../requirement-template.md)。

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
