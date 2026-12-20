# 00 - PLC + HMI 新项目空白脚手架 (`00-blank-starter`)

新建任何西门子 TIA Portal (S7-1200 / S7-1500 + WinCC Comfort / Basic) 自动化课题或工程时的**最小起保停脚手架**。复制本目录并重命名，修改 `PLC_TAGS`、梯形图网络与画面控件列表即可一键生成可导入 XML。

## 功能演示（默认示例）

- **起保停自锁回路**：按下 `启动` 置位并自锁 `运行指示`，按下 `停止` 立即断开。
- **1s 心跳定时器 (`TON`)**：运行时 `心跳定时_DB` 循环产生 1s 脉冲。
- **HMI 基础面板**：包含标题栏、瞬动启动/停止按钮與运行状态指示灯。

## 一键生成与离线校验

```powershell
python .\build.py
```
生成产物位于 `dist/`（`plc_tags.csv`、`心跳定时_DB.xml`、`Main_OB1.xml`、`hmi_tags.xml`、`hmi_screen.xml`）。
