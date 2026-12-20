# WinCC Classic (Comfort / Basic) HMI 变量绑定与画面生成指南

针对 TIA Portal V15 中的精智面板（如 TP700 Comfort）与精简面板（如 KTP700 Basic），`plc_toolkit.hmi` 采用**绝对地址映射 + 全树重编号 XML 导入**方案，无需手工在博图 GUI 中逐行敲表。

## 1. HMI 变量表最优实践（`AddressAccessMode = Absolute`）

- **痛点规避**：TIA V15 Openness 导入 HMI 变量表 XML 时，不支持通过 `<ControllerTag>` 自动解析符号绑定，也不支持运行期 `SetAttribute("Address")`。
- **标准解法**：
  1. 在 PLC 变量表（`.csv`）中为需交互的变量分配无重叠的 `%M` / `%MW` / `%MD` / `%Q` 地址（使用 `checker.check_plc_tags_csv()` 自动校验位宽冲突）。
  2. 在 HMI 变量表中使用 `<AddressAccessMode>Absolute</AddressAccessMode>`，关联网关连接名（默认 `HMI_连接_1`）。
- **数据类型长度与浮点编码铁律**：
  - `Bool` → `<Length>1</Length>`
  - `Int` / `UInt` / `Word` → `<Length>2</Length>`
  - `DInt` / `DWord` → `<Length>4</Length>`
  - **`Real`（32 位浮点）** → **必须同时声明 `<Coding>IEEE754</Coding>` 与 `<Length>4</Length>`**，缺一不可。
- **清理旧表**：Openness 的 `Override` 导入不会删除旧表里同名以外的废弃变量；重导前建议先执行 `htdel` 清空旧无效条目再 `htim`。

## 2. 画面 XML 程序化构建要点

- **全局唯一十六进制 `ID`**：整棵 `<Document>` XML 树中所有带 `ID="..."` 的节点必须具备全局唯一十六进制编号，`hmi.build_screen()` 内部通过 `_renumber_ids()` 自动重排。
- **文件编码**：HMI 标签与画面导出/导入建议统一使用 **UTF-8（兼容 BOM）**。
- **常用控件速查**：
  - `hmi.text(...)`：静态文本标签，默认 `zh-CN` + `宋体`，支持背景填充与边框。
  - `hmi.io(..., mode="InOutput"|"Output", fmt="999.9")`：数值输入/显示框，绑定 `ProcessValue` 动态属性。
  - `hmi.button(..., events=[...])`：
    - 瞬动按钮：`[("Press", "SetBit", "启动"), ("Release", "ResetBit", "启动")]`
    - 切换按钮：`[("Click", "InvertBit", "夜间模式")]`
    - 画面跳转：`[("Click", "ActivateScreen", "评分1画面")]`（参数名自动切换为 `ScreenName`）
  - `hmi.circle(...)`：状态指示灯，基于 `RangeAppearanceAnimation` 实现 0/1 或多状态变色。
- **离线防呆**：生成画面后调用 `hmi.validate_screen(xml, defined_tags=...)`，可在导入前拦截拼写错误导致的未定义变量引用。
