"""02-traffic-light-4way: 4-Phase Crossroads Traffic Light Control (28-Net Pure LAD + HMI + SFC)."""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, sfc, checker  # noqa: E402

DIST = HERE / "dist"
HEADER_SUBTITLE = "四相位自适应倒计时 · 绿灯5s闪烁 · 夜间黄闪 · 紧急全红20s中断"

PLC_TAGS = [
    ("启动按钮", "Bool", "%M0.0", "按下从相位1(东西绿、南北红)按设定时间循环运行"),
    ("停止按钮", "Bool", "%M0.1", "急停/停止按钮：立即清空所有输出并熄灭指示灯"),
    ("夜间模式", "Bool", "%M0.2", "夜间/白天模式开关：1=夜间黄闪循环，0=白天循环"),
    ("紧急放行", "Bool", "%M0.3", "紧急放行按钮：中断当前相位，四向全红正计时20s后恢复"),
    ("开机初始化", "Bool", "%M0.4", "清空所有输出并恢复默认定时(25s/3s/28s)"),
    ("绿灯设定时间", "Int", "%MW10", "绿灯点亮时长(含闪烁5s)，默认25s，范围5~99s"),
    ("东西向绿灯", "Bool", "%Q0.0", "东西向绿灯：相位1点亮，最后5s闪烁"),
    ("东西向黄灯", "Bool", "%Q0.1", "东西向黄灯：相位2常亮3s；夜间模式1s闪烁"),
    ("东西向红灯", "Bool", "%Q0.2", "东西向红灯：相位3、相位4及紧急放行期间常亮"),
    ("南北向绿灯", "Bool", "%Q0.3", "南北向绿灯：相位3点亮，最后5s闪烁"),
    ("南北向黄灯", "Bool", "%Q0.4", "南北向黄灯：相位4常亮3s；夜间模式1s闪烁"),
    ("南北向红灯", "Bool", "%Q0.5", "南北向红灯：相位1、相位2及紧急放行期间常亮"),
    ("黄闪输出", "Bool", "%Q0.6", "夜间模式黄闪同步输出(1s ON / 1s OFF)"),
    ("系统运行", "Bool", "%M1.0", "白天自动循环运行总标志"),
    ("紧急放行中", "Bool", "%M1.1", "紧急放行中断激活标志(20s全红)"),
    ("设置错误", "Bool", "%M1.2", "时间设置错误报警(绿灯<5s或>99s)"),
    ("初始化完成", "Bool", "%M1.3", "首次上电默认参数装载完成标志"),
    ("秒脉冲", "Bool", "%M1.4", "1s基准定时脉冲信号"),
    ("闪烁节拍_1s", "Bool", "%M1.5", "1s ON / 1s OFF闪烁节拍位"),
    ("换相脉冲", "Bool", "%M1.6", "当前相位剩余1s到时的换相触发脉冲"),
    ("紧急20秒到", "Bool", "%M1.7", "紧急放行20s定时完成标志"),
    ("相位1_东西绿", "Bool", "%M2.0", "相位1激活标志：东西绿、南北红"),
    ("相位2_东西黄", "Bool", "%M2.1", "相位2激活标志：东西黄3s、南北红"),
    ("相位3_南北绿", "Bool", "%M2.2", "相位3激活标志：东西红、南北绿"),
    ("相位4_南北黄", "Bool", "%M2.3", "相位4激活标志：东西红、南北黄3s"),
    ("绿灯闪烁区", "Bool", "%M2.4", "绿灯最后5s闪烁区间标志"),
    ("绿灯有效时间", "Int", "%MW12", "当前生效绿灯定时时长(s)"),
    ("黄灯固定时间", "Int", "%MW14", "黄灯常亮过渡固定时长(3s)"),
    ("红灯计算时间", "Int", "%MW16", "自动计算红灯时长=绿灯有效时间+3s"),
    ("当前相位", "Int", "%MW18", "当前运行相位号(0停机,1~4对应四相位)"),
    ("相位剩余时间", "Int", "%MW20", "当前相位剩余倒计时秒数(s)"),
    ("东西倒计时", "Int", "%MW22", "东西向绿/黄灯倒计时显示(s)"),
    ("南北倒计时", "Int", "%MW24", "南北向绿/黄灯倒计时显示(s)"),
    ("紧急正计时", "Int", "%MW26", "紧急放行正计时显示(0~20s)"),
]

ALL_OUTPUTS = ["东西向绿灯", "东西向黄灯", "东西向红灯", "南北向绿灯", "南北向黄灯", "南北向红灯", "黄闪输出"]
HMI_TAGS = [r for r in PLC_TAGS if r[0] not in {"初始化完成", "秒脉冲", "换相脉冲", "紧急20秒到"}]


def build_ob1() -> str:
    n = []
    add = lambda expr, outs, title, cmt, chain=None: n.append((lad.net(expr, outs, chain=chain), title, cmt))
    rst_vals = [
        ("move", ("const", "Int", 0), "当前相位"),
        ("move", ("const", "Int", 0), "相位剩余时间"),
        ("move", ("const", "Int", 0), "东西倒计时"),
        ("move", ("const", "Int", 0), "南北倒计时"),
        ("move", ("const", "Int", 0), "紧急正计时"),
        ("rcoil", "系统运行"), ("rcoil", "夜间模式"), ("rcoil", "紧急放行中"),
    ] + [("rcoil", q) for q in ALL_OUTPUTS]

    add(("or", "/初始化完成", "开机初始化"),
        [("move", ("const", "Int", 25), "绿灯设定时间"), ("move", ("const", "Int", 25), "绿灯有效时间"),
         ("move", ("const", "Int", 3), "黄灯固定时间"), ("move", ("const", "Int", 28), "红灯计算时间")]
        + rst_vals + [("scoil", "初始化完成"), ("rcoil", "开机初始化")],
        "01 开机初始化与默认参数装载", "首次上电或按开机初始化时清空输出并装载25s/3s/28s")
    add("停止按钮", rst_vals + [("rcoil", "停止按钮")],
        "02 急停与停止清空所有输出", "按下停止立即退出所有模式并熄灭全部信号灯")
    add(("and", "/秒脉冲", "/启动按钮", "/开机初始化"), [("ton", "秒脉冲定时_DB", "T#1s")],
        "03 1秒基准定时脉冲", "自复位TON产生1s周期脉冲", chain=(None, ("coil", "秒脉冲")))
    add(("or", ("and", "秒脉冲", "/闪烁节拍_1s"), ("and", "/秒脉冲", "闪烁节拍_1s")), [("coil", "闪烁节拍_1s")],
        "04 1Hz闪烁节拍生成", "每1s翻转一次供绿闪与夜间黄闪使用")
    add(("or", ("cmp", "Lt", "Int", "绿灯设定时间", ("const", "Int", 5)), ("cmp", "Gt", "Int", "绿灯设定时间", ("const", "Int", 99))),
        [("coil", "设置错误")], "05 绿灯时间范围校验", "绿灯设定须在5~99s之间，越界禁止启动")
    add(("and", "/系统运行", "/设置错误"),
        [("move", "绿灯设定时间", "绿灯有效时间"), ("move", ("const", "Int", 3), "黄灯固定时间"),
         ("math", "Add", "Int", "绿灯设定时间", "黄灯固定时间", "红灯计算时间")],
        "06 待机参数更新与红灯时长计算", "红灯时间自动等于绿灯时间+3s")
    add("夜间模式", [("rcoil", "系统运行"), ("rcoil", "紧急放行中"),
                 ("move", ("const", "Int", 0), "当前相位"), ("move", ("const", "Int", 0), "相位剩余时间"), ("move", ("const", "Int", 0), "紧急正计时")],
        "07 夜间黄闪模式切换", "开启夜间模式时中断白天四相位循环")
    add(("and", "启动按钮", "/系统运行", "/夜间模式", "/设置错误", "/停止按钮"),
        [("scoil", "系统运行"), ("rcoil", "紧急放行中"), ("move", ("const", "Int", 1), "当前相位"),
         ("move", "绿灯有效时间", "相位剩余时间"), ("move", ("const", "Int", 0), "紧急正计时"), ("rcoil", "启动按钮")],
        "08 启动进入相位1自动循环", "从相位1(东西绿、南北红)启动循环")
    add(("and", "紧急放行", "系统运行", "/夜间模式", "/紧急放行中"),
        [("scoil", "紧急放行中"), ("move", ("const", "Int", 0), "紧急正计时"), ("rcoil", "紧急放行")],
        "09 紧急放行中断触发", "冻结当前相位与剩余秒数并进入20s全红")
    add(("and", "紧急放行中", "秒脉冲", ("cmp", "Lt", "Int", "紧急正计时", ("const", "Int", 20))),
        [("math", "Add", "Int", "紧急正计时", ("const", "Int", 1), "紧急正计时")],
        "10 紧急放行0~20s正计时", "紧急期间每秒递增正计时")
    add("紧急放行中", [("ton", "紧急20秒_DB", "T#20s")],
        "11 紧急放行20秒定时器", "精确计时20s清空路口", chain=(None, ("coil", "紧急20秒到")))
    add("紧急20秒到", [("rcoil", "紧急放行中"), ("move", ("const", "Int", 0), "紧急正计时")],
        "12 紧急结束恢复原相位", "满20s自动恢复中断前相位与剩余秒数")
    return n


def build_ob1_full() -> str:
    n = build_ob1()
    add = lambda expr, outs, title, cmt: n.append((lad.net(expr, outs), title, cmt))
    eq_ph = lambda p: ("cmp", "Eq", "Int", "当前相位", ("const", "Int", p))
    le1 = ("cmp", "Le", "Int", "相位剩余时间", ("const", "Int", 1))

    add(("and", "系统运行", "/夜间模式", "/紧急放行中", "秒脉冲", le1), [("coil", "换相脉冲")],
        "13 换相触发检测", "当前相位剩余<=1s且秒脉冲到达时产生换相脉冲")
    add(("and", "系统运行", "/夜间模式", "/紧急放行中", "秒脉冲", "/换相脉冲"),
        [("math", "Sub", "Int", "相位剩余时间", ("const", "Int", 1), "相位剩余时间")],
        "14 相位剩余倒计时递减", "未换相时每秒将相位剩余时间减1")
    for idx, (cur_p, nxt_p, dur_tag, desc) in enumerate([
        (1, 2, "黄灯固定时间", "相位1转相位2(东西黄3s)"),
        (2, 3, "绿灯有效时间", "相位2转相位3(南北绿)"),
        (3, 4, "黄灯固定时间", "相位3转相位4(南北黄3s)"),
        (4, 1, "绿灯有效时间", "相位4循环回相位1(东西绿)"),
    ], 15):
        add(("and", "换相脉冲", eq_ph(cur_p), le1),
            [("move", ("const", "Int", nxt_p), "当前相位"), ("move", dur_tag, "相位剩余时间")],
            f"{idx} {desc}", desc)

    add(("and", "系统运行", "/夜间模式", "/紧急放行中"),
        [("branch", eq_ph(1), [("coil", "相位1_东西绿")]), ("branch", eq_ph(2), [("coil", "相位2_东西黄")]),
         ("branch", eq_ph(3), [("coil", "相位3_南北绿")]), ("branch", eq_ph(4), [("coil", "相位4_南北黄")])],
        "19 四相位状态解码", "根据当前相位号1~4解码对应相位标志位")
    add(("and", ("or", "相位1_东西绿", "相位3_南北绿"), ("cmp", "Le", "Int", "相位剩余时间", ("const", "Int", 5))),
        [("coil", "绿灯闪烁区")], "20 绿灯最后5秒闪烁判断", "绿灯相位且剩余<=5s置位绿灯闪烁区")
    add(None,
        [("branch", ("or", "相位1_东西绿", "相位2_东西黄"), [("move", "相位剩余时间", "东西倒计时")]),
         ("branch", ("and", "/相位1_东西绿", "/相位2_东西黄"), [("move", ("const", "Int", 0), "东西倒计时")]),
         ("branch", ("or", "相位3_南北绿", "相位4_南北黄"), [("move", "相位剩余时间", "南北倒计时")]),
         ("branch", ("and", "/相位3_南北绿", "/相位4_南北黄"), [("move", ("const", "Int", 0), "南北倒计时")])],
        "21 东西与南北倒计时分向输出", "仅在对应方向绿灯/黄灯相位显示倒计时")

    add(("and", "相位1_东西绿", ("or", "/绿灯闪烁区", "闪烁节拍_1s"), "/夜间模式", "/紧急放行中", "/南北向绿灯", "/东西向黄灯"),
        [("coil", "东西向绿灯")], "22 东西向绿灯安全互锁输出", "绿绿互锁+绿黄互锁")
    add(("and", ("or", ("and", "相位2_东西黄", "/夜间模式", "/紧急放行中"), ("and", "夜间模式", "闪烁节拍_1s")), "/东西向绿灯"),
        [("coil", "东西向黄灯")], "23 东西向黄灯安全互锁输出", "相位2常亮3s或夜间黄闪")
    add(("and", ("or", "相位3_南北绿", "相位4_南北黄", "紧急放行中"), "/夜间模式", "/东西向绿灯", "/东西向黄灯"),
        [("coil", "东西向红灯")], "24 东西向红灯输出", "相位3~4或紧急放行全红")
    add(("and", "相位3_南北绿", ("or", "/绿灯闪烁区", "闪烁节拍_1s"), "/夜间模式", "/紧急放行中", "/东西向绿灯", "/南北向黄灯"),
        [("coil", "南北向绿灯")], "25 南北向绿灯安全互锁输出", "绿绿互锁+绿黄互锁")
    add(("and", ("or", ("and", "相位4_南北黄", "/夜间模式", "/紧急放行中"), ("and", "夜间模式", "闪烁节拍_1s")), "/南北向绿灯"),
        [("coil", "南北向黄灯")], "26 南北向黄灯安全互锁输出", "相位4常亮3s或夜间黄闪")
    add(("and", ("or", "相位1_东西绿", "相位2_东西黄", "紧急放行中"), "/夜间模式", "/南北向绿灯", "/南北向黄灯"),
        [("coil", "南北向红灯")], "27 南北向红灯输出", "相位1~2或紧急放行全红")
    add(("and", "夜间模式", "闪烁节拍_1s", "/东西向绿灯", "/南北向绿灯"),
        [("coil", "黄闪输出")], "28 夜间黄闪同步输出", "夜间模式下1Hz黄闪")
    return lad.build_ob(n, name="Main", number=1, comment="十字路口交通信号灯自动控制系统(28段纯LAD)")


def build_screen() -> str:
    items = [
        hmi.text("HdrBg", "", 4, 3, 792, 43, 10, bg="14, 52, 82", fill="Solid", border=2, border_color="55, 148, 185"),
        hmi.text("HdrTitle", "十字路口交通信号灯监控系统", 12, 5, 320, 20, 13, fg="255, 230, 85"),
        hmi.text("HdrSub", HEADER_SUBTITLE, 12, 25, 485, 18, 10, fg="210, 238, 250"),
        hmi.text("RoadPanel", "", 6, 50, 528, 364, 10, bg="34, 58, 74", fill="Solid", border=2, border_color="55, 135, 168"),
        hmi.text("RoadNS", "", 196, 54, 148, 356, 8, bg="58, 64, 74", fill="Solid"),
        hmi.text("RoadEW", "", 10, 164, 520, 136, 8, bg="58, 64, 74", fill="Solid"),
        hmi.text("RightPanel", "", 540, 50, 254, 364, 10, bg="18, 46, 66", fill="Solid", border=2, border_color="55, 145, 175"),
    ]
    for idx, (lbl, tag, col, lx) in enumerate([("运行", "系统运行", "45, 230, 110", 506), ("绿闪", "绿灯闪烁区", "50, 245, 135", 578),
                                                ("夜间", "夜间模式", "255, 205, 35", 650), ("紧急", "紧急放行中", "255, 50, 55", 722)]):
        items.extend([hmi.text(f"TopL{idx}", lbl, lx, 15, 38, 18, 10, fg="220, 240, 255"), hmi.circle(f"TopC{idx}", tag, lx + 40, 15, 18, on_color=col)])

    for pfx, r_t, y_t, g_t, cnt_t, x, y in [
        ("EW_W", "东西向红灯", "东西向黄灯", "东西向绿灯", "东西倒计时", 20, 64),
        ("NS_N", "南北向红灯", "南北向黄灯", "南北向绿灯", "南北倒计时", 356, 64),
        ("NS_S", "南北向红灯", "南北向黄灯", "南北向绿灯", "南北倒计时", 20, 344),
        ("EW_E", "东西向红灯", "东西向黄灯", "东西向绿灯", "东西倒计时", 356, 344),
    ]:
        items.extend([
            hmi.text(f"Box_{pfx}", "", x, y, 92, 34, 9, bg="24, 28, 36", fill="Solid", border=2),
            hmi.circle(f"R_{pfx}", r_t, x + 6, y + 6, 22, on_color="250, 45, 45", off_color="72, 48, 48"),
            hmi.circle(f"Y_{pfx}", y_t, x + 35, y + 6, 22, on_color="255, 205, 30", off_color="75, 68, 42"),
            hmi.circle(f"G_{pfx}", g_t, x + 64, y + 6, 22, on_color="40, 235, 95", off_color="44, 72, 52"),
            hmi.io(f"Cnt_{pfx}", cnt_t, x + 100, y, 58, 34, mode="Output", fmt="99", size=16),
        ])

    for i, (lbl, tag, mode, yy) in enumerate([
        ("绿灯输入(5-99s)", "绿灯设定时间", "InOutput", 174), ("生效绿灯(s)", "绿灯有效时间", "Output", 204),
        ("黄灯固定(s)", "黄灯固定时间", "Output", 232), ("计算红灯(s)", "红灯计算时间", "Output", 260),
        ("当前相位", "当前相位", "Output", 288), ("相位剩余(s)", "相位剩余时间", "Output", 316), ("紧急正计(s)", "紧急正计时", "Output", 344),
    ]):
        items.extend([hmi.text(f"RL{i}", lbl, 550, yy, 130, 22, 10, fg="220, 245, 255"),
                      hmi.io(f"RIO{i}", tag, 686, yy - 2, 96, 24, mode=mode, fmt="99", size=12)])

    items.extend([
        hmi.circle("LampErr", "设置错误", 554, 145, 18, on_color="250, 40, 50"),
        hmi.text("TxtErr", "设置错误", 578, 145, 76, 18, 10, fg="255, 185, 185"),
        hmi.circle("LampYF", "黄闪输出", 672, 145, 18, on_color="255, 205, 30"),
        hmi.text("TxtYF", "黄闪输出", 696, 145, 76, 18, 10, fg="255, 235, 165"),
        hmi.button("BtnInit", "开机初始化", 550, 62, 114, 32, [("Press", "SetBit", "开机初始化"), ("Release", "ResetBit", "开机初始化")], bg="35, 145, 95"),
        hmi.button("BtnStart", "启动运行", 670, 62, 114, 32, [("Press", "SetBit", "启动按钮"), ("Release", "ResetBit", "启动按钮")], bg="30, 125, 195"),
        hmi.button("BtnStop", "急停/停止", 550, 100, 234, 34, [("Press", "SetBit", "停止按钮"), ("Release", "ResetBit", "停止按钮")], bg="205, 42, 48"),
        hmi.button("BtnNight", "夜间黄闪", 550, 374, 114, 32, [("Click", "InvertBit", "夜间模式")], bg="185, 125, 20"),
        hmi.button("BtnEmg", "紧急全红20s", 670, 374, 114, 32, [("Press", "SetBit", "紧急放行"), ("Release", "ResetBit", "紧急放行")], bg="195, 78, 28"),
    ])
    return hmi.build_screen(items, name="红绿灯监控画面", number=1, height=420, back_color="12, 32, 46")


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    (DIST / "秒脉冲定时_DB.xml").write_text(lad.build_iec_timer_db("秒脉冲定时_DB", 1), encoding="utf-8", newline="\n")
    (DIST / "紧急20秒_DB.xml").write_text(lad.build_iec_timer_db("紧急20秒_DB", 2), encoding="utf-8", newline="\n")
    (DIST / "Main_OB1.xml").write_text(build_ob1_full(), encoding="utf-8", newline="\n")
    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(HMI_TAGS), encoding="utf-8-sig", newline="\n")
    (DIST / "hmi_screen.xml").write_text(build_screen(), encoding="utf-8-sig", newline="\n")
    sfc.render_sfc(
        "十字路口交通信号灯顺序功能图",
        "MW18 当前相位  /  支持夜间黄闪与紧急全红20s中断",
        [
            ("待机停机", "全灯熄灭，可设置绿灯时长 G (红灯 R = G + 3s)", "按下启动按钮且 5 <= G <= 99s"),
            ("相位 1 (东西绿)", "东西绿灯亮 (最后5s闪烁)，南北红灯常亮", "东西绿灯倒计时满 G 秒"),
            ("相位 2 (东西黄)", "东西黄灯常亮 3s，南北红灯保持常亮", "东西黄灯倒计时满 3 s"),
            ("相位 3 (南北绿)", "东西红灯常亮，南北绿灯亮 (最后5s闪烁)", "南北绿灯倒计时满 G 秒"),
            ("相位 4 (南北黄)", "东西红灯保持常亮，南北黄灯常亮 3s", "满 3 s 循环回相位 1；按停止回 S0"),
        ],
        DIST / "sfc.png",
        notes=[
            ("夜间黄闪", "开启夜间模式中断白天四相位循环，四向黄灯以 1s ON / 1s OFF 持续闪烁。"),
            ("紧急放行", "运行中按紧急放行冻结当前相位与剩余秒数，四向全红正计时 20s 后恢复原相位。"),
        ],
    )
    print("02-traffic-light-4way build OK:", checker.audit_template_dist(DIST))


if __name__ == "__main__":
    build()
