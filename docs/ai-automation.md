# AI 全自动出图工作流（总览）

本仓库提供两种上手方式：直接把提示词复制给你的 Agent（豆包、DeepSeek Harness、WorkBuddy 等）；或者自己动手改模板、看 API 和底层规则。

## 方式 A：复制给你的 Agent（豆包 / DeepSeek Harness / WorkBuddy 等）

不需要先打开指南：复制提示词，写上你的需求即可。首页 [README](../README.md) 顶部已经直接放了可复制的提示词；单独版本在 [ai/prompts/plc-full-project.md](../ai/prompts/plc-full-project.md)。

1. 准备一个能读写本地文件、能执行命令的 AI 编程助手，并把本仓库交给它（克隆到本地，或下载 ZIP 后打开该目录）。
2. 复制提示词整段内容，把最后“我的需求”改成你的大白话需求；不确定的内容可以参考 [需求单模板](../ai/requirement-template.md)。
3. 把整段内容发给 AI 助手，让它按仓库规则完成生成、离线校验、必要的 TIA Portal 导入编译和报告。

提示词已经内置了：先读仓库规则、只使用生成器、必须通过离线检查和测试、TIA 编译必须满足 `errors=0`、失败要如实报告等约束。

## 方式 B：从这里开始

想自己改模板、写生成脚本或了解底层原理，从这里开始：

- 环境安装、生成器 API、完整命令、Openness 导入流程：[开发者指南](ai-developer-guide.md)
- AI 助手入口规则与验收门槛：[AGENTS.md](../AGENTS.md)
- SimaticML / HMI / Openness 规则：[docs 文档目录](.)
- Openness CLI 编译与批处理示例：[openness-cli/README.md](../openness-cli/README.md)
- 7 套标准模板：[templates/](../templates/)

## 自动化流程

```mermaid
flowchart LR
    A["大白话需求 / 需求单"] --> B["AI 整理出 I/O、流程、HMI 清单"]
    B --> C["在 templates/ 新目录编写 build.py"]
    C --> D["生成 dist 产物"]
    D --> E["离线审计 + 全仓测试"]
    E -->|失败| C
    E -->|PASS| F["备份工程 + Openness 导入编译（如环境具备）"]
    F -->|errors > 0| C
    F -->|errors = 0| G["交付产物、报告与人工步骤"]
```

## “全自动”的边界

- **可以自动完成**：需求整理、模板生成、离线一致性校验、单元测试、Openness 批处理导入、TIA 软件编译、错误迭代修复、生成报告。
- **需要 TIA 环境**：导入和编译只能在装有 TIA Portal V15+ 与 Openness 的 Windows 机器上执行；仓库自带的 CI 只运行离线测试。
- **必须人工确认**：下载到真实的 PLC 或硬件、PLCSIM 运行验证、HMI 运行仿真、急停/互锁等安全逻辑复核。当前 PLCSIM 基础版的 Openness 自动下载存在已知限制，不把它当作全自动步骤。

AI 助手的入口规则见仓库根目录的 [AGENTS.md](../AGENTS.md)。
