# SimaticML `FlgNet/v2` 梯形图生成与校验规范（TIA V15 实测）

本规范总结了向 TIA Portal V15 导入 SimaticML 梯形图（`SW.Blocks.OB` / `SW.Blocks.FC` / 系统实例 `DB`）时必须遵守的底层 XML 约束。本仓库的 `plc_toolkit.lad` 与 `plc_toolkit.checker` 已将以下规则全部固化为离线校验断言。

## 1. 标识符（ID / UId）二元规则

- **块外层节点**（`SW.Blocks.CompileUnit`、`MultilingualText`、`MultilingualTextItem`）：`ID` 属性使用**全局递增十六进制字符串**（如 `"1"` .. `"1F"`）。
- **程序段内部节点**（`<FlgNet>` 下的 `Part`、`Access`、`Instance`、`Wire`、`OpenCon`）：`UId` 属性**必须是十进制正整数**且在同一程序段内严格唯一，出现十六进制字母会直接触发 Openness 导入异常。

## 2. 电源轨与并联结构

- **单电源轨约束**：每个 `<FlgNet>` 最多只能包含 **1 条** `<Powerrail />`。多条支路从左母线引出时，应挂在同一条以 `<Powerrail />` 起头的 `<Wire>` 下的多个 `<NameCon ... Name="in" />`。
- **单引脚单连线**：每个 `Access` 节点及每个输入引脚只能连接一次。
- **并联汇合**：使用 `<Part Name="O">` 配合 `<TemplateValue Name="Card" Type="Cardinality">N</TemplateValue>` 表达 N 路或逻辑，不使用悬空 `OpenCon`。
- **常闭触点**：在 `<Part Name="Contact">` 内嵌套 `<Negated Name="operand" />`。

## 3. 定时器 (`TON`) 与计数器 (`CTU`) 严格格式

1. **`TON` 定时器**：
   - `<Part Name="TON" Version="1.0" UId="...">` 必须同时包含 `<Instance Scope="GlobalVariable" ...>` 与 `<TemplateValue Name="time_type" Type="Type">Time</TemplateValue>`。
   - `PT` 引脚连接 `Scope="TypedConstant"`，且 **`<Constant>` 内禁止写 `<ConstantType>`**（直接写 `<ConstantValue>T#5s</ConstantValue>`）。
   - 未使用的 `ET` 引脚**必须显式连接 `<OpenCon UId="..." />`**，否则报错 `ET is not connected`。
2. **`CTU` 加计数器**：
   - 包含 `<TemplateValue Name="value_type" Type="Type">Int</TemplateValue>`；`PV` 使用 `LiteralConstant`（`Int`）。
   - 未使用的 `R` 或 `CV` 引脚**必须连接 `<OpenCon />`**。
3. **系统库实例 DB（`IEC_TIMER` / `IEC_COUNTER`）**：
   - Openness 的常规 `CreateInstanceDB` 不支持直接实例化系统库类型；应使用 `lad.build_iec_timer_db(name, num)` 或 `lad.build_iec_counter_db(name, num)` 生成带 `<OfSystemLibElement>` 声明的标准 XML，并**先于主程序块导入**。

## 4. 算术、比较、传送与子程序调用

- **基数 (`Card`) 差异**：`Add` 与 `Mul` **必须带** `Card=2`；而 `Sub`、`Div`、`Sqrt` **绝对不能带 `Card`**（否则报 `invalid cardinality`）。
- **`Move` 指令**：需声明 `DisabledENO="true"` 与 `Card=1`，其输出引脚名称为 `out1`（而非 `out`）。
- **`FC` 块调用**：使用 `<Call><CallInfo Name="FC_xxx" BlockType="FC"><Parameter .../></CallInfo></Call>`，使能输入引脚为 `en`，`Output` 参数通过 `NameCon -> IdentCon` 绑定目标变量。
