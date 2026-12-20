# 05 - 直角三角形几何计算与多画面导航系统 (`05-right-triangle-solver`)

提炼自 DeepSeek 工作区的浮点算术与模块化 `FC` 子程序标准模板，同时提供 **100% 纯 LAD 梯形图（9 个程序块）** 与 **等效 SCL 结构化控制语言对照源码**，并演示 WinCC 多画面 `ActivateScreen` 切换导航及 `Real`（`IEEE754`）变量绑定。

## 程序块架构（共 9 个块）

| 程序块 | 类型 | 功能说明 |
|---|---|---|
| `FC_ADD` / `FC_SUB` / `FC_MUL` / `FC_DIV` / `FC_SQRT` | 基础算术 `FC` | 封装 V15 `Real` 浮点加、减、乘、除、开方（严格区分 `Add`/`Mul` 带 `Card=2` 与 `Sub`/`Div`/`Sqrt` 禁带 `Card`） |
| `FC_Hypotenuse` | 业务 `FC` | 输入两直角边 `A, B`，调用 `FC_MUL` / `FC_ADD` / `FC_SQRT` 求斜边 $C = \sqrt{A^2 + B^2}$ |
| `FC_Leg` | 业务 `FC` | 输入直角边 `A` 与斜边 `C`，求另一直角边 $B = \sqrt{C^2 - A^2}$ |
| `FC_PerimeterArea` | 业务 `FC` | 输入 `A, B, C`，求周长 $L = A + B + C$ 与面积 $S = \frac{A \times B}{2}$ |
| `Main [OB1]` | 主循环 `OB` | 调用上述 `FC` 完成三组评分任务，并对 `C <= A` 非法输入做安全归零保护 |

## HMI 多画面结构（4 画面互跳）

- `hmi_screen_overview.xml`：总览画面（同屏展示三组输入/输出与子画面导航按钮）
- `hmi_screen_1.xml` ~ `hmi_screen_3.xml`：三个独立放大交互子画面（带返回总览按钮）

## 一键生成与离线校验

```powershell
python .\build.py
```
