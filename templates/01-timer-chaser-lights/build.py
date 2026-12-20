"""01-timer-chaser-lights: 4-Channel Timer Chaser Lights (Forward/Reverse) LAD + HMI + SFC."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, sfc, checker  # noqa: E402

DIST = HERE / "dist"

PLC_TAGS = [
    ("启动", "Bool", "%M0.0", "启动流水灯运行"),
    ("停止", "Bool", "%M0.1", "停止并熄灭所有流水灯"),
    ("逆序模式", "Bool", "%M0.2", "0=正序L1->L4，1=逆序L4->L1"),
    ("系统运行", "Bool", "%M0.3", "流水灯运行总标志"),
    ("秒脉冲", "Bool", "%M0.4", "1秒TON自复位步进脉冲"),
    ("流水灯1", "Bool", "%Q0.0", "第1路流水灯输出"),
    ("流水灯2", "Bool", "%Q0.1", "第2路流水灯输出"),
    ("流水灯3", "Bool", "%Q0.2", "第3路流水灯输出"),
    ("流水灯4", "Bool", "%Q0.3", "第4路流水灯输出"),
    ("当前拍号", "Int", "%MW10", "当前流水节拍编号(0..3)"),
]


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    (DIST / "节拍定时_DB.xml").write_text(lad.build_iec_timer_db("节拍定时_DB", 1), encoding="utf-8", newline="\n")

    eq = lambda v: ("cmp", "Eq", "Int", "当前拍号", ("const", "Int", v))
    ge4 = ("cmp", "Ge", "Int", "当前拍号", ("const", "Int", 4))

    nets = [
        (lad.net(("and", ("or", "启动", "系统运行"), "/停止"), [("coil", "系统运行")]),
         "01 启停自锁回路", "启动进入流水循环，停止立即切断系统运行"),
        (lad.net("/系统运行", [("move", ("const", "Int", 0), "当前拍号")]),
         "02 停机拍号归零", "未运行时保持拍号为0"),
        (lad.net(("and", "系统运行", "/秒脉冲"), [("ton", "节拍定时_DB", "T#1s")], chain=(None, ("coil", "秒脉冲"))),
         "03 1秒流水节拍定时器", "运行中每1秒产生一次换拍脉冲"),
        (lad.net(("and", "系统运行", "秒脉冲"), [("math", "Add", "Int", "当前拍号", ("const", "Int", 1), "当前拍号")]),
         "04 节拍递增", "每满1秒当前拍号加1"),
        (lad.net(("and", "系统运行", ge4), [("move", ("const", "Int", 0), "当前拍号")]),
         "05 四拍循环归零", "拍号满4立即回卷至0，形成0->1->2->3循环"),
    ]
    for idx, (fwd_step, rev_step) in enumerate([(0, 3), (1, 2), (2, 1), (3, 0)], 1):
        cond = ("and", "系统运行", ("or", ("and", "/逆序模式", eq(fwd_step)), ("and", "逆序模式", eq(rev_step))))
        nets.append((lad.net(cond, [("coil", f"流水灯{idx}")]), f"0{idx+5} 流水灯{idx}输出驱动", f"正序拍{fwd_step}或逆序拍{rev_step}点亮流水灯{idx}"))

    nets.append((lad.net(None, [("rcoil", "启动"), ("rcoil", "停止")]), "10 瞬动按键复位", "复位HMI瞬动按键位"))

    (DIST / "Main_OB1.xml").write_text(
        lad.build_ob(nets, name="Main", number=1, comment="定时器指令实现4路正逆序流水灯控制"),
        encoding="utf-8",
        newline="\n",
    )

    hmi_tags = [t for t in PLC_TAGS if t[0] != "秒脉冲"]
    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(hmi_tags), encoding="utf-8-sig", newline="\n")
    items = [
        hmi.text("Title", "定时器指令流水灯控制系统", 24, 14, 460, 34, size=18),
        hmi.text("StepLbl", "当前节拍(0-3):", 520, 18, 140, 28, size=13),
        hmi.io("StepVal", "当前拍号", 665, 16, 70, 30, mode="Output", fmt="9"),
    ]
    for i in range(1, 5):
        x = 65 + (i - 1) * 175
        items.append(hmi.circle(f"Lamp{i}", f"流水灯{i}", x, 110, 64, on_color="52, 211, 153"))
        items.append(hmi.text(f"LampTxt{i}", f"流水灯 {i} (Q0.{i-1})", x - 20, 186, 120, 26, size=12, align="Center"))
    items.extend([
        hmi.button("BtnStart", "启动流水", 65, 275, 140, 44, [("Press", "SetBit", "启动"), ("Release", "ResetBit", "启动")], bg="16, 137, 98"),
        hmi.button("BtnRev", "正/逆序切换", 235, 275, 160, 44, [("Click", "InvertBit", "逆序模式")], bg="37, 99, 168"),
        hmi.button("BtnStop", "停止熄灭", 425, 275, 140, 44, [("Press", "SetBit", "停止"), ("Release", "ResetBit", "停止")], bg="185, 48, 56"),
    ])
    (DIST / "hmi_screen.xml").write_text(hmi.build_screen(items, name="流水灯监控画面", number=1), encoding="utf-8-sig", newline="\n")

    sfc.render_sfc(
        "定时器流水灯顺序功能图",
        "MW10 当前拍号  /  1s TON 定时循环",
        [
            ("待机停机", "Q0.0~Q0.3 全灭，当前拍号清零", "按下启动按钮且无停止信号"),
            ("第 1 拍 (0s~1s)", "正序点亮 Q0.0 (逆序点亮 Q0.3)", "TON 定时满 1 s"),
            ("第 2 拍 (1s~2s)", "正序点亮 Q0.1 (逆序点亮 Q0.2)", "TON 定时满 1 s"),
            ("第 3 拍 (2s~3s)", "正序点亮 Q0.2 (逆序点亮 Q0.1)", "TON 定时满 1 s"),
            ("第 4 拍 (3s~4s)", "正序点亮 Q0.3 (逆序点亮 Q0.0)", "满 1 s 回第 1 拍；按停止回 S0"),
        ],
        DIST / "sfc.png",
    )
    report = checker.audit_template_dist(DIST)
    print("01-timer-chaser-lights build OK:", report)


if __name__ == "__main__":
    build()
