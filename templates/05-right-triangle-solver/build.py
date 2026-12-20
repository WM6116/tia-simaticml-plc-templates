"""05-right-triangle-solver: Modular FC Real Math (9 Pure-LAD Blocks + SCL Reference + 4-Screen HMI)."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, checker  # noqa: E402

DIST = HERE / "dist"

PLC_TAGS = [
    ("直角边A1", "Real", "%MD100", "模块1输入：直角边A1"),
    ("直角边B1", "Real", "%MD104", "模块1输入：直角边B1"),
    ("斜边C1", "Real", "%MD108", "模块1输出：斜边C1=SQRT(A1^2+B1^2)"),
    ("直角边A2", "Real", "%MD112", "模块2输入：直角边A2"),
    ("斜边C2", "Real", "%MD116", "模块2输入：斜边C2(须大于A2)"),
    ("直角边B2", "Real", "%MD120", "模块2输出：直角边B2=SQRT(C2^2-A2^2)"),
    ("直角边A3", "Real", "%MD124", "模块3输入：直角边A3"),
    ("直角边B3", "Real", "%MD128", "模块3输入：直角边B3"),
    ("斜边C3", "Real", "%MD132", "模块3中间量：斜边C3"),
    ("周长L3", "Real", "%MD136", "模块3输出：周长L3=A3+B3+C3"),
    ("面积S3", "Real", "%MD140", "模块3输出：面积S3=A3*B3/2"),
]

L = lambda nm: ("local", nm)


def call_fc(fc_name: str, *bindings) -> tuple:
    return ("call", fc_name, list(bindings))


def build_lad_blocks() -> dict[str, str]:
    blocks: dict[str, str] = {}
    for idx, (op, nm) in enumerate([("Add", "FC_ADD"), ("Sub", "FC_SUB"), ("Mul", "FC_MUL"), ("Div", "FC_DIV")], 1):
        u = lad.net(None, [("math", op, "Real", L("In1"), L("In2"), L("Out"))])
        blocks[f"{nm}.xml"] = lad.build_fc(
            [(u, f"01 {op} Real运算", "")], nm, idx,
            inputs=[("In1", "Real"), ("In2", "Real")], outputs=[("Out", "Real")],
        )
    u_sq = lad.net(None, [("math", "Sqrt", "Real", L("In"), None, L("Out"))])
    blocks["FC_SQRT.xml"] = lad.build_fc(
        [(u_sq, "01 Sqrt Real开方", "")], "FC_SQRT", 5,
        inputs=[("In", "Real")], outputs=[("Out", "Real")],
    )

    blocks["FC_Hypotenuse.xml"] = lad.build_fc(
        [
            (lad.net(None, [call_fc("FC_MUL", ("In1", "Input", "Real", L("A")), ("In2", "Input", "Real", L("A")), ("Out", "Output", "Real", L("A2")))]), "01 计算A^2", ""),
            (lad.net(None, [call_fc("FC_MUL", ("In1", "Input", "Real", L("B")), ("In2", "Input", "Real", L("B")), ("Out", "Output", "Real", L("B2")))]), "02 计算B^2", ""),
            (lad.net(None, [call_fc("FC_ADD", ("In1", "Input", "Real", L("A2")), ("In2", "Input", "Real", L("B2")), ("Out", "Output", "Real", L("Sum")))]), "03 计算A^2+B^2", ""),
            (lad.net(None, [call_fc("FC_SQRT", ("In", "Input", "Real", L("Sum")), ("Out", "Output", "Real", L("C")))]), "04 开方求斜边C", ""),
        ],
        "FC_Hypotenuse", 10,
        inputs=[("A", "Real"), ("B", "Real")], outputs=[("C", "Real")],
        temps=[("A2", "Real"), ("B2", "Real"), ("Sum", "Real")],
    )

    blocks["FC_Leg.xml"] = lad.build_fc(
        [
            (lad.net(None, [call_fc("FC_MUL", ("In1", "Input", "Real", L("C")), ("In2", "Input", "Real", L("C")), ("Out", "Output", "Real", L("C2")))]), "01 计算C^2", ""),
            (lad.net(None, [call_fc("FC_MUL", ("In1", "Input", "Real", L("A")), ("In2", "Input", "Real", L("A")), ("Out", "Output", "Real", L("A2")))]), "02 计算A^2", ""),
            (lad.net(None, [call_fc("FC_SUB", ("In1", "Input", "Real", L("C2")), ("In2", "Input", "Real", L("A2")), ("Out", "Output", "Real", L("Diff")))]), "03 计算C^2-A^2", ""),
            (lad.net(None, [call_fc("FC_SQRT", ("In", "Input", "Real", L("Diff")), ("Out", "Output", "Real", L("B")))]), "04 开方求直角边B", ""),
        ],
        "FC_Leg", 11,
        inputs=[("A", "Real"), ("C", "Real")], outputs=[("B", "Real")],
        temps=[("A2", "Real"), ("C2", "Real"), ("Diff", "Real")],
    )

    blocks["FC_PerimeterArea.xml"] = lad.build_fc(
        [
            (lad.net(None, [call_fc("FC_ADD", ("In1", "Input", "Real", L("A")), ("In2", "Input", "Real", L("B")), ("Out", "Output", "Real", L("SumAB")))]), "01 计算A+B", ""),
            (lad.net(None, [call_fc("FC_ADD", ("In1", "Input", "Real", L("SumAB")), ("In2", "Input", "Real", L("C")), ("Out", "Output", "Real", L("L")))]), "02 求周长L=A+B+C", ""),
            (lad.net(None, [call_fc("FC_MUL", ("In1", "Input", "Real", L("A")), ("In2", "Input", "Real", L("B")), ("Out", "Output", "Real", L("Prod")))]), "03 计算A*B", ""),
            (lad.net(None, [call_fc("FC_DIV", ("In1", "Input", "Real", L("Prod")), ("In2", "Input", "Real", ("const", "Real", "2.0")), ("Out", "Output", "Real", L("S")))]), "04 求面积S=A*B/2", ""),
        ],
        "FC_PerimeterArea", 12,
        inputs=[("A", "Real"), ("B", "Real"), ("C", "Real")], outputs=[("L", "Real"), ("S", "Real")],
        temps=[("SumAB", "Real"), ("Prod", "Real")],
    )

    blocks["Main_OB1.xml"] = lad.build_ob(
        [
            (lad.net(None, [call_fc("FC_Hypotenuse", ("A", "Input", "Real", "直角边A1"), ("B", "Input", "Real", "直角边B1"), ("C", "Output", "Real", "斜边C1"))]),
             "01 模块1：已知两直角边求斜边", ""),
            (lad.net(("cmp", "Gt", "Real", "斜边C2", "直角边A2"),
                     [call_fc("FC_Leg", ("A", "Input", "Real", "直角边A2"), ("C", "Input", "Real", "斜边C2"), ("B", "Output", "Real", "直角边B2"))]),
             "02 模块2：C2>A2合法时求另一直角边B2", ""),
            (lad.net(("cmp", "Le", "Real", "斜边C2", "直角边A2"), [("move", ("const", "Real", "0.0"), "直角边B2")]),
             "03 模块2：C2<=A2非法输入安全归零", ""),
            (lad.net(None, [call_fc("FC_Hypotenuse", ("A", "Input", "Real", "直角边A3"), ("B", "Input", "Real", "直角边B3"), ("C", "Output", "Real", "斜边C3"))]),
             "04 模块3：先求斜边C3", ""),
            (lad.net(None, [call_fc("FC_PerimeterArea", ("A", "Input", "Real", "直角边A3"), ("B", "Input", "Real", "直角边B3"), ("C", "Input", "Real", "斜边C3"), ("L", "Output", "Real", "周长L3"), ("S", "Output", "Real", "面积S3"))]),
             "05 模块3：求周长L3与面积S3", ""),
        ],
        name="Main", number=1, comment="直角三角形几何计算主程序(模块化纯LAD)",
    )
    return blocks


SCL_REFERENCE = """// 等效 SCL 对照实现（供 SCL 编程学习对比）
FUNCTION "FC_Hypotenuse" : Void
{ S7_Optimized_Access := 'TRUE' }
VAR_INPUT A : Real; B : Real; END_VAR
VAR_OUTPUT C : Real; END_VAR
BEGIN
  #C := SQRT(#A * #A + #B * #B);
END_FUNCTION

FUNCTION "FC_Leg" : Void
{ S7_Optimized_Access := 'TRUE' }
VAR_INPUT A : Real; C : Real; END_VAR
VAR_OUTPUT B : Real; END_VAR
BEGIN
  IF #C > #A THEN #B := SQRT(#C * #C - #A * #A); ELSE #B := 0.0; END_IF;
END_FUNCTION

FUNCTION "FC_PerimeterArea" : Void
{ S7_Optimized_Access := 'TRUE' }
VAR_INPUT A : Real; B : Real; C : Real; END_VAR
VAR_OUTPUT L : Real; S : Real; END_VAR
BEGIN
  #L := #A + #B + #C;
  #S := (#A * #B) / 2.0;
END_FUNCTION
"""


def build_hmi_screens() -> dict[str, str]:
    screens: dict[str, str] = {}
    ov = [
        hmi.text("Hdr", "直角三角形几何计算总览 (IEEE754 Real)", 20, 10, 520, 32, size=17),
        hmi.button("Go1", "进入子画面1 (AB求C)", 30, 355, 220, 38, [("Click", "ActivateScreen", "子画面1_已知两直角边求斜边")], bg="35, 110, 175"),
        hmi.button("Go2", "进入子画面2 (AC求B)", 280, 355, 220, 38, [("Click", "ActivateScreen", "子画面2_已知斜边求直角边")], bg="35, 110, 175"),
        hmi.button("Go3", "进入子画面3 (求周长面积)", 530, 355, 230, 38, [("Click", "ActivateScreen", "子画面3_求周长与面积")], bg="35, 110, 175"),
    ]
    rows = [
        ("1. 已知两直角边求斜边", [("直角边A1", "InOutput"), ("直角边B1", "InOutput"), ("斜边C1", "Output")], 65),
        ("2. 已知直角边与斜边求另一直角边", [("直角边A2", "InOutput"), ("斜边C2", "InOutput"), ("直角边B2", "Output")], 155),
        ("3. 已知两直角边求周长与面积", [("直角边A3", "InOutput"), ("直角边B3", "InOutput"), ("周长L3", "Output"), ("面积S3", "Output")], 245),
    ]
    for gi, (gtitle, fields, yy) in enumerate(rows):
        ov.append(hmi.text(f"GT{gi}", gtitle, 24, yy, 740, 24, size=13))
        for fi, (tag, mode) in enumerate(fields):
            x = 28 + fi * 185
            ov.append(hmi.text(f"FL_{gi}_{fi}", tag, x, yy + 28, 86, 26, size=11))
            ov.append(hmi.io(f"FIO_{gi}_{fi}", tag, x + 88, yy + 26, 86, 28, mode=mode, fmt="999.99", size=12))
    screens["hmi_screen_overview.xml"] = hmi.build_screen(ov, name="直角三角形总览画面", number=1)

    sub_specs = [
        ("hmi_screen_1.xml", "子画面1_已知两直角边求斜边", 2, [("直角边A1", "InOutput"), ("直角边B1", "InOutput"), ("斜边C1", "Output")]),
        ("hmi_screen_2.xml", "子画面2_已知斜边求直角边", 3, [("直角边A2", "InOutput"), ("斜边C2", "InOutput"), ("直角边B2", "Output")]),
        ("hmi_screen_3.xml", "子画面3_求周长与面积", 4, [("直角边A3", "InOutput"), ("直角边B3", "InOutput"), ("周长L3", "Output"), ("面积S3", "Output")]),
    ]
    for fname, sname, snum, fields in sub_specs:
        items = [
            hmi.text("Title", sname, 28, 18, 520, 34, size=17),
            hmi.button("Back", "返回总览画面", 600, 18, 160, 36, [("Click", "ActivateScreen", "直角三角形总览画面")], bg="75, 95, 115"),
        ]
        for idx, (tag, mode) in enumerate(fields):
            y = 95 + idx * 58
            items.append(hmi.text(f"L{idx}", f"{tag} ({'输入' if mode == 'InOutput' else '计算结果'})", 60, y, 260, 32, size=14))
            items.append(hmi.io(f"IO{idx}", tag, 340, y, 160, 34, mode=mode, fmt="999.99", size=15))
        screens[fname] = hmi.build_screen(items, name=sname, number=snum)
    return screens


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    for fname, xml_str in build_lad_blocks().items():
        (DIST / fname).write_text(xml_str, encoding="utf-8", newline="\n")
    (DIST / "triangle_reference.scl").write_text(SCL_REFERENCE, encoding="utf-8", newline="\n")
    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(PLC_TAGS), encoding="utf-8-sig", newline="\n")
    for fname, sxml in build_hmi_screens().items():
        (DIST / fname).write_text(sxml, encoding="utf-8-sig", newline="\n")
    print("05-right-triangle-solver build OK:", checker.audit_template_dist(DIST))


if __name__ == "__main__":
    build()
