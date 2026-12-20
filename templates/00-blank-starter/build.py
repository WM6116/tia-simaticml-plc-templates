"""00-blank-starter: Minimal Start-Stop-Seal + Heartbeat Timer PLC & HMI Starter Template."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, checker  # noqa: E402

DIST = HERE / "dist"

PLC_TAGS = [
    ("启动", "Bool", "%M0.0", "启动按钮(瞬动)"),
    ("停止", "Bool", "%M0.1", "停止按钮(瞬动)"),
    ("运行指示", "Bool", "%Q0.0", "主运行输出线圈"),
    ("秒脉冲", "Bool", "%M0.2", "运行期间1s周期脉冲"),
]


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    (DIST / "心跳定时_DB.xml").write_text(lad.build_iec_timer_db("心跳定时_DB", 1), encoding="utf-8", newline="\n")

    nets = [
        (
            lad.net(("and", ("or", "启动", "运行指示"), "/停止"), [("coil", "运行指示")]),
            "01 起保停自锁控制",
            "按下启动自锁得电，按下停止立即失电复位",
        ),
        (
            lad.net(("and", "运行指示", "/秒脉冲"), [("ton", "心跳定时_DB", "T#1s")], chain=(None, ("coil", "秒脉冲"))),
            "02 运行1秒心跳脉冲",
            "运行期间每1秒输出一个扫描周期脉冲",
        ),
    ]
    (DIST / "Main_OB1.xml").write_text(
        lad.build_ob(nets, name="Main", number=1, comment="空白脚手架示例：起保停与1s心跳"),
        encoding="utf-8",
        newline="\n",
    )

    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(PLC_TAGS), encoding="utf-8-sig", newline="\n")
    scr = hmi.build_screen(
        [
            hmi.text("Hdr", "PLC + HMI 标准起保停脚手架", 20, 16, 460, 34, size=18),
            hmi.button("BtnStart", "启动", 30, 80, 110, 40, [("Press", "SetBit", "启动"), ("Release", "ResetBit", "启动")], bg="18, 130, 92"),
            hmi.button("BtnStop", "停止", 160, 80, 110, 40, [("Press", "SetBit", "停止"), ("Release", "ResetBit", "停止")], bg="185, 48, 56"),
            hmi.circle("LampRun", "运行指示", 310, 84, 32),
            hmi.text("LblRun", "运行状态", 352, 86, 100, 28, size=14),
        ],
        name="主监控画面",
        number=1,
    )
    (DIST / "hmi_screen.xml").write_text(scr, encoding="utf-8-sig", newline="\n")
    report = checker.audit_template_dist(DIST)
    print("00-blank-starter build OK:", report)


if __name__ == "__main__":
    build()
