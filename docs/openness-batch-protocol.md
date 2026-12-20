# Openness CLI 批处理指令协议速查

`openness-cli/Tia.cs` 编译出的 `tia.exe` 采用管道符（`|`）分隔的无状态/批处理文本协议，既可单条执行，也可通过 `tia.exe batchfile job.txt` 在单次博图会话附着中串行跑完所有步骤，输出标准单行 JSON。

## 常用指令一览

| 指令动词 | 语法格式 | 功能说明 |
|---|---|---|
| `doctor` | `doctor\|` | 列出当前正在运行的 TIA Portal 进程 PID、已打开工程路径与模式 |
| `attach` | `attach\|<ap15路径>\|` | 优先 `Attach` 已打开该工程的 GUI 进程；若未打开则后台启动并打开 |
| `blocks` | `blocks\|<ap15路径>\|PLC_1\|` | 列出指定 PLC 下所有程序块名称与类型 |
| `plctags` | `plctags\|<ap15路径>\|PLC_1\|` | 列出指定 PLC 的变量表及变量总数 |
| `tag` | `tag\|<ap15路径>\|PLC_1\|<表名>;<csv路径>` | 创建或覆盖写入分号分隔的 PLC 变量表（`名称;类型;地址;注释`） |
| `tagtabdel` | `tagtabdel\|<ap15路径>\|PLC_1\|<表名>` | 删除指定名称的旧 PLC 变量表（防止地址冲突） |
| `bimp` | `bimp\|<ap15路径>\|PLC_1\|<xml路径>` | 以 `Override` 模式导入 SimaticML 程序块（`OB` / `FC` / `FB` / `DB`） |
| `bdel` | `bdel\|<ap15路径>\|PLC_1\|<块名>` | 删除指定 PLC 程序块 |
| `exp1` | `exp1\|<ap15路径>\|PLC_1\|<块名>;<导出xml>` | 将指定 PLC 程序块导出为 SimaticML XML |
| `scl` | `scl\|<ap15路径>\|PLC_1\|<scl文件路径>` | 导入外部 `.scl` 源文件并自动生成对应块 |
| `srcdel` | `srcdel\|<ap15路径>\|PLC_1\|<源文件名>` | 清理已生成的外部源文件 |
| `htdel` | `htdel\|<ap15路径>\|HMI_1\|` | 清空 HMI 默认变量表中的既有变量 |
| `htim` | `htim\|<ap15路径>\|HMI_1\|<xml路径>` | 导入 HMI 变量表 XML |
| `htexp` | `htexp\|<ap15路径>\|HMI_1\|<导出xml>` | 导出 HMI 默认变量表 XML |
| `hscreens` | `hscreens\|<ap15路径>\|HMI_1\|` | 列出 HMI 所有画面名称 |
| `himp` | `himp\|<ap15路径>\|HMI_1\|<xml路径>` | 以 `Override` 模式导入 HMI 画面 XML |
| `hexp` | `hexp\|<ap15路径>\|HMI_1\|<导出目录>` | 批量导出 HMI 全部画面 XML |
| `sdel` | `sdel\|<ap15路径>\|HMI_1\|<画面名>` | 删除指定 HMI 画面 |
| `compileall`| `compileall\|<ap15路径>\|\|` | 对工程内所有 PLC 与 HMI 设备执行软件全编译并汇总错误/警告数 |
| `save` | `save\|<ap15路径>\|` | 保存工程更改 |

## 严格验收判据

批处理顶层 JSON 的 `"ok": true` 仅代表 CLI 自身未崩溃；自动化脚本**必须同时校验**：
1. 顶层 `"failed": 0`；
2. `compileall` 条目的 `results` 数组中，每一个设备的 `"ok": true` 且 `"errors": 0`。
