# 开发者指南：用代码生成 PLC 梯形图与 HMI

本指南面向有 Python / TIA Portal 基础的开发者，说明如何调用 `plc_toolkit` 生成产物，并通过 `openness-cli` 导入 TIA Portal 编译。

## 环境要求

- **离线生成与测试**：Python 3.10+；`pip install -e .` 会安装唯一第三方依赖 Pillow（仅 SFC 绘图使用）。
- **TIA Portal 导入与编译**：Windows + TIA Portal V15+ + TIA Portal Openness 组件；当前 Windows 用户需在本地 `Siemens TIA Openness` 用户组中；系统自带 .NET Framework 4.x 的 `csc.exe`。
- 非默认安装目录时设置：

```powershell
$env:TIA_PORTAL_ROOT = "C:\Program Files\Siemens\Automation\Portal V15"
```

## 仓库结构

| 路径 | 作用 |
|---|---|
| `src/plc_toolkit/lad.py` | SimaticML `FlgNet/v2` 梯形图 DSL、OB/FC/实例 DB 生成 |
| `src/plc_toolkit/hmi.py` | WinCC Classic 变量表与画面 XML 生成、离线校验 |
| `src/plc_toolkit/sfc.py` | SFC 顺序功能图 PNG 渲染 |
| `src/plc_toolkit/checker.py` | 变量地址重叠、LAD 未声明符号、HMI 绑定等跨文件审计 |
| `templates/` | 7 套标准模板；每套包含 `build.py` 和 `dist/` |
| `openness-cli/Tia.cs` | Openness 批处理桥接器源码 |
| `openness-cli/build.ps1` | 编译 CLI 为 `openness-cli/bin/tia.exe` |
| `tests/` | 离线构建、审计与敏感信息检查 |
| `docs/` | SimaticML、HMI、Openness 规则与本指南 |

## 快速验证

在仓库根目录执行：

```powershell
python -m pip install -e .
python .\templates\00-blank-starter\build.py
python -m unittest discover -s tests -v
```

第一条安装依赖；第二条生成空白模板产物并打印审计结果；第三条重构建全部模板并执行跨文件审计，3 个测试应全部 OK。

## 最小生成示例

在 `templates/99-demo/build.py` 写入下面的可运行示例，然后运行 `python .\templates\99-demo\build.py`：

```python
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plc_toolkit import lad, hmi, checker  # noqa: E402

DIST = HERE / "dist"
DIST.mkdir(parents=True, exist_ok=True)

TAGS = [
    ("启动", "Bool", "%M0.0", "启动按钮"),
    ("停止", "Bool", "%M0.1", "停止按钮"),
    ("运行", "Bool", "%Q0.0", "运行输出"),
]
(DIST / "plc_tags.csv").write_text(lad.build_tag_csv(TAGS), encoding="utf-8")

nets = [
    (
        lad.net(("and", ("or", "启动", "运行"), "/停止"), [("coil", "运行")]),
        "01 起保停",
        "按下启动自锁，按下停止复位",
    ),
]
(DIST / "Main_OB1.xml").write_text(
    lad.build_ob(nets, name="Main", number=1), encoding="utf-8"
)

(DIST / "hmi_tags.xml").write_text(hmi.build_tags(TAGS), encoding="utf-8-sig")
screen = hmi.build_screen(
    [
        hmi.text("Title", "起保停监控", 20, 16, 280, 32, size=18),
        hmi.button("BtnStart", "启动", 30, 80, 110, 40,
                   [("Press", "SetBit", "启动"), ("Release", "ResetBit", "启动")]),
        hmi.circle("LampRun", "运行", 190, 84, 32),
    ],
    name="主监控画面",
    number=1,
)
(DIST / "hmi_screen.xml").write_text(screen, encoding="utf-8-sig")

print(checker.audit_template_dist(DIST))
```

示例覆盖：变量表 CSV、起保停梯形图 OB1、HMI 变量表、HMI 画面，以及最后的离线审计。预期 `audit_template_dist` 返回 `status: PASS`。

### 生成器要点

- `lad.net(expr, outs, chain=None)`：`expr` 支持 `"Tag"`（常开）、`"/Tag"`（常闭）、`("and", ...)`、`("or", ...)`、`("cmp", op, type, a, b)`。`outs` 支持 `coil`/`scoil`/`rcoil`、`ton`、`ctu`、`branch`、`move`、`math`、`call`。
- `lad.build_ob` / `lad.build_fc`：生成完整 OB/FC XML；`lad.build_iec_timer_db` / `lad.build_iec_counter_db`：生成系统实例 DB，必须在主程序块之前导入。
- `hmi.build_tags`、`hmi.text`、`hmi.io`、`hmi.circle`、`hmi.button`、`hmi.build_screen`：生成 HMI 变量表与画面。`Real` 变量自动带 `<Coding>IEEE754</Coding>`。
- `checker.audit_template_dist(dist_dir)`：检查地址重叠、LAD 未声明符号、HMI 悬空绑定；不通过会抛出异常或返回非 PASS。
- 详细约束见 [SimaticML V15 严格规则](simaticml-v15-rules.md) 和 [HMI XML 绑定指南](hmi-xml-binding-guide.md)。

## 新增模板的步骤

1. 新建 `templates/<编号>-<英文短名>/build.py`，可参考 `templates/00-blank-starter/build.py` 的结构。
2. 在 `build.py` 中定义 `PLC_TAGS`，用 `lad` / `hmi` 生成 `dist/`，最后调用 `checker.audit_template_dist(DIST)`。
3. 运行该模板并运行全仓测试：`python .\templates\<目录>\build.py` 与 `python -m unittest discover -s tests -v`。
4. 若现有 DSL 不支持所需指令或 HMI 控件，先扩展 `src/plc_toolkit/` 并补测试，再在模板中使用；不要手写 XML 绕过检查。

## 自动生成端到端流程（给 AI Agent 的固定步骤）

1. **需求整理**：生成一份清单，包含 I/O 点位、类型、地址、工艺步骤、定时/计数、互锁报警、HMI 画面即可。
2. **生成代码**：新增 `templates/<编号>-<英文短名>/build.py`，只使用 `plc_toolkit` 中已验证的接口。
3. **离线验收**：
   ```powershell
   python .\templates\<目录>\build.py
   python -m unittest discover -s tests -v
   ```
   要求：脚本退出码 0，`audit_template_dist` 返回 `status: PASS`，测试全部 OK。
4. **备份 TIA 工程**：复制整个工程目录（目录名与工程名一致，包含 `.ap15`），不要只复制单个文件。
5. **编译 Openness CLI**：
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\openness-cli\build.ps1
   ```
6. **编写 `job.txt`（UTF-8 无 BOM）并执行**：先 `attach` / 导出基线，再按“实例 DB → 主 OB/FC → 变量表 → HMI 变量表 → HMI 画面”的顺序导入，最后 `compileall` 和 `save`：
   ```text
   attach|C:\Projects\Demo\Demo.ap15|
   exp1|C:\Projects\Demo\Demo.ap15|PLC_1|Main;C:\Projects\backup\Main_before.xml
   tag|C:\Projects\Demo\Demo.ap15|PLC_1|默认变量表;C:\Projects\dist\plc_tags.csv
   bimp|C:\Projects\Demo\Demo.ap15|PLC_1|C:\Projects\dist\心跳定时_DB.xml
   bimp|C:\Projects\Demo\Demo.ap15|PLC_1|C:\Projects\dist\Main_OB1.xml
   htim|C:\Projects\Demo\Demo.ap15|HMI_1|C:\Projects\dist\hmi_tags.xml
   himp|C:\Projects\Demo\Demo.ap15|HMI_1|C:\Projects\dist\hmi_screen.xml
   compileall|C:\Projects\Demo\Demo.ap15||
   save|C:\Projects\Demo\Demo.ap15|
   ```
   执行：`.\openness-cli\bin\tia.exe batchfile .\job.txt`
7. **判据**：顶层 `failed = 0`，并且 `compileall.results` 中每个设备 `ok = true`、`errors = 0`。否则读取错误信息并回到第 2 步修复，重新跑完整流程。
8. **交付**：列出产物路径、测试输出、编译 JSON 证据、未完成的人工步骤。没有实际编译就写“未在 TIA Portal 中编译验证”。

完整的批处理指令见 [Openness CLI 说明](../openness-cli/README.md) 和 [批处理协议速查](openness-batch-protocol.md)。

### 覆盖导入注意事项

- `bde` / `bimp` 的 Override 导入是整块替换；没有带入新文件的旧内容会被删除，必须先导出基线并保留备份。
- HMI 画面导入使用 `himp` 同样要确认画面名称和初始画面设置；必要时先 `hscreens` 查看现有画面。
- HMI 变量导入前是否需要 `htdel` 取决于现有变量表：它会清空默认变量表，只在备份工程上执行，或改为精确更新。
- 所有命令真实语法以 [openness-batch-protocol.md](openness-batch-protocol.md) 为准。

## 已知限制

- CI（GitHub Actions）只跑离线生成和离线审计，不连接 TIA Portal；真正导入/编译需要在本地 TIA 环境执行。
- 当前 PLCSIM 基础版的 Openness 自动下载有已知限制（连接无法建立）；下载与运行验证需要人工在 TIA GUI 中操作。
- HMI 运行仿真与真实硬件下载不属于本仓库的自动验收范围；急停、互锁、过载保护等安全逻辑必须由工程师复核。
- `plc_toolkit` 不支持任意 S7 指令或任意 WinCC 控件；需要扩展时先加代码和测试，再使用。
