"""06-pythagorean-grader-scl: Pure SCL Math Modules + IEEE754 WinCC HMI Templates."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, checker  # noqa: E402

DIST = HERE / "dist"

PLC_TAGS = [
    ("直角边A", "Real", "%MD100", "输入或输出直角边A"),
    ("直角边B", "Real", "%MD104", "输入或输出直角边B"),
    ("斜边C", "Real", "%MD108", "输入或输出斜边C"),
    ("周长L", "Real", "%MD112", "直角三角形周长L"),
    ("面积S", "Real", "%MD116", "直角三角形面积S"),
]

SCL_FILES = {
    "score1_ab_to_c.scl": """ORGANIZATION_BLOCK "Main"
{ S7_Optimized_Access := 'TRUE' }
VERSION : 0.1
BEGIN
  "斜边C" := SQRT("直角边A" * "直角边A" + "直角边B" * "直角边B");
END_ORGANIZATION_BLOCK
""",
    "score2_ac_to_b.scl": """ORGANIZATION_BLOCK "Main"
{ S7_Optimized_Access := 'TRUE' }
VERSION : 0.1
BEGIN
  IF "斜边C" > "直角边A" THEN
    "直角边B" := SQRT("斜边C" * "斜边C" - "直角边A" * "直角边A");
  ELSE
    "直角边B" := 0.0;
  END_IF;
END_ORGANIZATION_BLOCK
""",
    "score3_ab_to_ls.scl": """ORGANIZATION_BLOCK "Main"
{ S7_Optimized_Access := 'TRUE' }
VERSION : 0.1
BEGIN
  "斜边C" := SQRT("直角边A" * "直角边A" + "直角边B" * "直角边B");
  "周长L" := "直角边A" + "直角边B" + "斜边C";
  "面积S" := ("直角边A" * "直角边B") / 2.0;
END_ORGANIZATION_BLOCK
""",
}


def build_tier_screen(title: str, num: int, fields: list[tuple[str, str]]) -> str:
    items = [hmi.text("Title", title, 32, 20, 560, 36, size=18)]
    for idx, (tag, mode) in enumerate(fields):
        y = 90 + idx * 60
        role = "参数输入" if mode == "InOutput" else "实时计算输出"
        items.append(hmi.text(f"Lbl{idx}", f"{tag}（{role}）", 48, y, 250, 32, size=14))
        items.append(hmi.io(f"IO{idx}", tag, 320, y, 160, 34, mode=mode, fmt="999.99", size=15))
    return hmi.build_screen(items, name=f"勾股计算画面_{num}", number=num)


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    for fname, code in SCL_FILES.items():
        (DIST / fname).write_text(code, encoding="utf-8", newline="\n")
    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(PLC_TAGS), encoding="utf-8-sig", newline="\n")

    screens = {
        "hmi_screen_score1.xml": build_tier_screen("模块1：已知直角边 A、B 求斜边 C (SCL)", 1, [("直角边A", "InOutput"), ("直角边B", "InOutput"), ("斜边C", "Output")]),
        "hmi_screen_score2.xml": build_tier_screen("模块2：已知直角边 A、斜边 C 求 B (SCL)", 2, [("直角边A", "InOutput"), ("斜边C", "InOutput"), ("直角边B", "Output")]),
        "hmi_screen_score3.xml": build_tier_screen("模块3：已知直角边 A、B 求周长 L 与面积 S (SCL)", 3, [("直角边A", "InOutput"), ("直角边B", "InOutput"), ("周长L", "Output"), ("面积S", "Output")]),
    }
    for fname, sxml in screens.items():
        (DIST / fname).write_text(sxml, encoding="utf-8-sig", newline="\n")

    print("06-pythagorean-grader-scl build OK:", checker.audit_template_dist(DIST))


if __name__ == "__main__":
    build()
