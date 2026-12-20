# TIA Portal Openness Batch CLI (`openness-cli`)

轻量级单文件 C# 5 命令行桥接工具（无需安装大型 `.NET SDK`，使用 Windows 自带 `.NET Framework 4.x csc.exe` 即可一键编译），用于将本仓库离线生成的 SimaticML `.xml`、`.scl` 与变量表 `.csv` 批量导入真实西门子博图（TIA Portal V15+）工程并执行编译校验。

## 1. 环境准备

1. 安装有 **TIA Portal V15（或更高版本）** 及 **TIA Portal Openness** 组件的 Windows 环境。
2. 当前 Windows 登录用户已加入本地 **`Siemens TIA Openness`** 用户组（添加后需注销重登生效）。
3. 若博图安装在非默认目录，设置环境变量：
   ```powershell
   $env:TIA_PORTAL_ROOT = "C:\Program Files\Siemens\Automation\Portal V15"
   ```

## 2. 编译 CLI

```powershell
powershell -ExecutionPolicy Bypass -File .\openness-cli\build.ps1
```
编译产物默认输出至 `openness-cli/bin/tia.exe`。

## 3. 批处理调用示例 (`job.txt`)

将多条指令写入 UTF-8（**无 BOM**）的 `job.txt`，通过一次进程附着完成全部导入、编译与保存（若博图界面已打开目标工程，自动 `Attach` 耗时仅 5~8 秒）：

```text
attach|C:\Projects\Demo\Demo.ap15|
tag|C:\Projects\Demo\Demo.ap15|PLC_1|默认变量表;C:\Projects\dist\plc_tags.csv
bimp|C:\Projects\Demo\Demo.ap15|PLC_1|C:\Projects\dist\TON_1s_DB.xml
bimp|C:\Projects\Demo\Demo.ap15|PLC_1|C:\Projects\dist\Main_OB1.xml
htdel|C:\Projects\Demo\Demo.ap15|HMI_1|
htim|C:\Projects\Demo\Demo.ap15|HMI_1|C:\Projects\dist\hmi_tags.xml
himp|C:\Projects\Demo\Demo.ap15|HMI_1|C:\Projects\dist\hmi_screen.xml
compileall|C:\Projects\Demo\Demo.ap15||
save|C:\Projects\Demo\Demo.ap15|
```

执行批处理并读取结构化 JSON 结果：
```powershell
.\openness-cli\bin\tia.exe batchfile .\job.txt
```
当输出 JSON 中 `"failed": 0` 且 `compileall.results` 内各设备的 `"errors": 0` 时，代表本次 compileall 结果中 PLC 与 HMI 均无错误（最终仍以 TIA 实际编译输出为准）。
