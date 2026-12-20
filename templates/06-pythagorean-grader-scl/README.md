# 06 - 勾股定理三档评分系统 SCL 模板 (`06-pythagorean-grader-scl`)

提炼自 DeepSeek 工作区的 **纯 SCL（Structured Control Language）外部源工程模板**，演示如何通过 `openness-cli` 的 `scl` 指令导入结构化公式块，并与 IEEE754 `Real` WinCC 画面无缝对接。

## 三档独立评分模块

| 模块文件 | 输入变量 (`InOutput`) | 输出变量 (`Output`) | 核心算法与保护 |
|---|---|---|---|
| `score1_ab_to_c.scl` | `A` (`%MD100`), `B` (`%MD104`) | `C` (`%MD108`) | `C := SQRT(A*A + B*B)` |
| `score2_ac_to_b.scl` | `A` (`%MD100`), `C` (`%MD108`) | `B` (`%MD104`) | `IF C > A THEN B := SQRT(C*C - A*A) ELSE B := 0.0` |
| `score3_ab_to_ls.scl` | `A` (`%MD100`), `B` (`%MD104`) | `L` (`%MD112`), `S` (`%MD116`) | `C := SQRT(A*A + B*B); L := A+B+C; S := A*B/2.0` |

## 一键生成与离线校验

```powershell
python .\build.py
```
