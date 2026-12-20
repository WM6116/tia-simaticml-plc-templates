"""04-industrial-batch-mixer: Multi-Recipe Industrial Batch Mixer (32-Net Pure LAD + HMI + SFC)."""
import pathlib
import sys
import xml.etree.ElementTree as ET

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from plc_toolkit import lad, hmi, sfc, checker  # noqa: E402

DIST = HERE / "dist"
HEADER_SUBTITLE = "多配方质量换算 · 快速/精细/自定搅拌 · 手动排料与急停保护"


def make_tags() -> list[tuple[str, str, str, str]]:
    tags: list[tuple[str, str, str, str]] = []
    def add_bits(area_ch: str, base_byte: int, items: list[tuple[str, str]]):
        for i, (nm, desc) in enumerate(items):
            tags.append((nm, "Bool", f"%{area_ch}{base_byte + i // 8}.{i % 8}", desc))

    add_bits("M", 100, [
        ("开机", "初始化进入待机，清工序输出"), ("启动", "待机且参数合格时启动进料"),
        ("手动排料", "中断生产并转入定时排料"), ("急停", "最高优先级，清除全部输出"),
        ("模式切换", "在快速5次和精细10次之间切换"), ("快速", "一键选择5次正反转"),
        ("精细", "一键选择10次正反转"), ("首次完成", "首次扫描装入默认配方"),
        ("低水位", "进水满5秒到达低水位"), ("中水位", "进水满10秒到达中水位"),
        ("高水位", "进水满15秒到达高水位"), ("物料错误", "物料不在(0,15]kg范围内"),
        ("循环错误", "流程批次数须为正整数"), ("秒脉冲", "定时器每秒输出一个扫描周期脉冲"),
        ("精细状态", "当前设定是否为精细10次"), ("搅拌暂停", "正反转间隔等待3秒标志"),
        ("低料位", "低档设定(0<W<5kg)"), ("中料位", "中档设定(5<=W<10kg)"),
        ("高料位", "高档设定(10<=W<=15kg)"), ("允许调整", "开机且未进入搅拌时允许改次数"),
        ("换步", "工序变化单拍标志"), ("手排请求", "进料至研磨期间接受手动排料"),
        ("结束到时", "完工报警满5秒自动停机标志"), ("启动许可", "待机且无故障接受启动"),
    ])
    add_bits("Q", 0, [
        ("运行灯", "待机至报警结束保持常亮"), ("进料阀", "按配方时长进料5/10/15秒"),
        ("进水阀", "按配方时长进水至目标水位"), ("搅拌正转", "搅拌电机正转10秒(与反转互锁)"),
        ("搅拌反转", "搅拌电机反转10秒(与正转互锁)"), ("研磨电机", "搅拌完成后研磨10秒"),
        ("排料阀", "按锁存配方时长定量排料"), ("报警灯", "全部批次完工后1Hz闪烁5秒"),
    ])
    tags.append(("物料设定", "Real", "%MD30", "物料设定质量(kg)，合法范围(0, 15]"))
    for i, (nm, desc) in enumerate([
        ("搅拌设定", "每批正反转组数(快速5/精细10/自定)"), ("流程设定", "整套工艺重复批数(>=1)"),
        ("工序", "0停机,1待机,2进料,3进水,4~7搅拌,8研磨,9排料,10报警"), ("阶段秒数", "当前工序已运行秒数"),
        ("配方秒数", "进料/进水/排料共用秒数(5/10/15)"), ("搅拌序号", "本批当前第几组正反转"),
        ("流程序号", "当前正在生产的批次号"), ("上步", "本扫描周期初始工序快照"),
        ("本批搅拌", "进入搅拌时锁定的组数"), ("本次批数", "启动时锁定的总批数"),
        ("进水秒数", "本批累计进水秒数"), ("当前模式", "0快速,1精细,2自定义"),
    ]):
        tags.append((nm, "Int", f"%MW{34 + 2 * i}", desc))
    tags.append(("锁定质量", "Real", "%MD60", "启动时锁存的物料质量(kg)"))
    return tags


PLC_TAGS = make_tags()
TYPES = {n: t for n, t, _, _ in PLC_TAGS}


def build_ob1() -> str:
    nets = []
    A = lambda *xs: ("and", *xs)
    O = lambda *xs: ("or", *xs)
    lit = lambda v, t="Int": v if isinstance(v, str) else ("const", t, str(float(v)) if t == "Real" else v)
    C = lambda n, op, v: ("cmp", op, TYPES[n], n, lit(v, TYPES[n]))
    E = lambda n, v: C(n, "Eq", v)
    st = lambda v: E("工序", v)
    was = lambda v: E("上步", v)
    ge = lambda n, x: C(n, "Ge", x)
    lt = lambda n, x: C(n, "Lt", x)
    M = lambda dst, v: ("move", lit(v, TYPES[dst]), dst)
    B = lambda cond, *acts: ("branch", cond, list(acts))
    coil = lambda nm: ("coil", nm)
    inc = lambda nm: ("math", "Add", "Int", nm, lit(1), nm)
    step = lambda i: M("工序", i)
    elapsed = lambda i: ge("阶段秒数", i)
    N = lambda title, cmt, expr, *out, chain=None: nets.append((lad.net(expr, out, chain=chain), title, cmt))

    N("01 上电初值", "首次扫描装入3kg、快速5次和1批", "/首次完成", M("物料设定", 3), M("搅拌设定", 5), M("流程设定", 1), step(0), ("scoil", "首次完成"))
    N("02 工序快照与物料检查", "记录本扫描初始工序并检查(0,15]kg范围", None, M("上步", "工序"), B(O(C("物料设定", "Le", 0), C("物料设定", "Gt", 15)), coil("物料错误")))
    N("03 开机与急停优先级", "开机入待机，急停或物料错误优先清零停机", None, B(A("开机", "/急停", "/物料错误"), step(1)), B(O("急停", "物料错误"), step(0)))
    N("04 配方锁存保护", "生产启动后防误改物料与批数", ge("工序", 2), M("物料设定", "锁定质量"), M("流程设定", "本次批数"))
    N("05 物料分档时间换算", "三档分别对应5s/10s/15s", None,
      B("物料错误", M("配方秒数", 0)), B(A("/物料错误", lt("物料设定", 5)), M("配方秒数", 5)),
      B(A(ge("物料设定", 5), lt("物料设定", 10)), M("配方秒数", 10)), B(A(ge("物料设定", 10), "/物料错误"), M("配方秒数", 15)))
    N("06 料位档位与批数检查", "输出低中高料位指示并校验流程设定>=1", None,
      *[B(E("配方秒数", s), coil(nm)) for s, nm in [(5, "低料位"), (10, "中料位"), (15, "高料位")]], B(lt("流程设定", 1), coil("循环错误")))
    N("07 搅拌次数调整窗口", "工序1~3允许改次数，工序>=4锁定", None, B(A(ge("工序", 1), lt("工序", 4)), coil("允许调整")), B(ge("工序", 4), M("搅拌设定", "本批搅拌")))
    N("08 快速与精细切换", "支持一键切换或直选5次/10次", "允许调整", B(O("快速", A("模式切换", "精细状态")), M("搅拌设定", 5)), B(O("精细", A("模式切换", "/精细状态")), M("搅拌设定", 10)))
    N("09 最小次数限幅", "正反转至少1次，等于10次标记精细状态", None, B(lt("搅拌设定", 1), M("搅拌设定", 1)), B(E("搅拌设定", 10), coil("精细状态")))
    N("10 模式码识别与锁存", "0快速/1精细/2自定义", None,
      B(E("搅拌设定", 5), M("当前模式", 0)), B("精细状态", M("当前模式", 1)), B(A(C("搅拌设定", "Ne", 5), "/精细状态"), M("当前模式", 2)), B(lt("工序", 4), M("本批搅拌", "搅拌设定")))
    N("11 待机启动许可", "待机且运行灯亮、无错误无急停时允许启动", A(st(1), "运行灯", "启动", "/开机", "/循环错误", "/物料错误", "/急停"), coil("启动许可"))
    N("12 启动首批进料", "锁存配方并转入工序2进料", "启动许可", M("锁定质量", "物料设定"), M("本次批数", "流程设定"), M("流程序号", 1), step(2))
    N("13 中途手动排料", "工序2~8按手动排料立即转工序9排料", A("运行灯", "手动排料", ge("工序", 2), lt("工序", 9), "/启动许可"), coil("手排请求"), step(9))
    N("14 阶段秒时基定时器", "同工序连续运行每1秒产生秒脉冲", A(ge("工序", 2), E("上步", "工序"), "/秒脉冲"), ("ton", "秒定时_DB", "T#1s"), chain=(None, coil("秒脉冲")))
    N("15 阶段与进水秒数累加", "进水阶段同步累加进水秒数", "秒脉冲", inc("阶段秒数"), B(was(3), inc("进水秒数")))
    N("16 水位传感器模拟", "进水5/10/15s依次触发低/中/高水位", A(ge("工序", 3), lt("工序", 10)), *[B(ge("进水秒数", s), coil(nm)) for s, nm in [(5, "低水位"), (10, "中水位"), (15, "高水位")]])
    N("17 进料完成转进水", "进料满配方秒数转工序3", A("秒脉冲", was(2), elapsed("配方秒数")), step(3))
    N("18 水位到位转正转搅拌", "达目标水位后进入第1组正转搅拌", A("秒脉冲", was(3), O(A("低料位", "低水位"), A("中料位", "中水位"), A("高料位", "高水位"))), M("搅拌序号", 1), step(4))
    N("19 正转10s与首停3s", "正转10s转暂停1，暂停3s转反转", "秒脉冲", B(A(was(4), elapsed(10)), step(5)), B(A(was(5), elapsed(3)), step(6)))
    N("20 反转10s转次停3s", "反转满10s转第二次暂停", A("秒脉冲", was(6), elapsed(10)), step(7))
    N("21 搅拌组数循环判断", "未满组数加1回正转，满组数转研磨", A("秒脉冲", was(7), elapsed(3)), B(ge("搅拌序号", "本批搅拌"), step(8)), B(lt("搅拌序号", "本批搅拌"), inc("搅拌序号"), step(4)))
    N("22 研磨10s转排料", "研磨满10s转工序9排料", A("秒脉冲", was(8), elapsed(10)), step(9))
    N("23 定量排料与批次循环", "未满批数加1回进料，满批数转完工报警", A("秒脉冲", was(9), elapsed("配方秒数")), B(ge("流程序号", "本次批数"), step(10)), B(lt("流程序号", "本次批数"), inc("流程序号"), step(2)))
    N("24 完工报警5s自动停机", "报警满5s返回工序0", A("秒脉冲", was(10), elapsed(5)), coil("结束到时"), step(0))
    N("25 待机序号清零", "停机/待机清批号与搅拌序号", None, B(lt("工序", 2), M("流程序号", 0)), B(lt("工序", 3), M("搅拌序号", 0)))
    N("26 换步检测与水位复位", "工序切换置位换步，排空后清进水秒数", None, B(C("工序", "Ne", "上步"), coil("换步")), B(O(lt("工序", 3), st(10)), M("进水秒数", 0)))
    N("27 阶段清零与运行总灯", "换步清阶段秒数，工序>=1点亮运行灯", None, B(O("换步", lt("工序", 2)), M("阶段秒数", 0)), B(A(ge("工序", 1), "/急停", "/物料错误"), coil("运行灯")))
    N("28 进料阀与进水阀互锁输出", "工序2进料，工序3进水", "运行灯", B(st(2), coil("进料阀")), B(st(3), coil("进水阀")))
    N("29 正反转互锁与暂停输出", "工序4正转、工序6反转硬件互锁", "运行灯", B(A(st(4), "/搅拌反转"), coil("搅拌正转")), B(A(st(6), "/搅拌正转"), coil("搅拌反转")), B(O(st(5), st(7)), coil("搅拌暂停")))
    N("30 研磨与排料输出", "工序8研磨，工序9排料", "运行灯", B(st(8), coil("研磨电机")), B(st(9), coil("排料阀")))
    N("31 结束报警1Hz闪烁输出", "工序10在0/2/4秒点亮报警灯", A("运行灯", st(10), O(E("阶段秒数", 0), E("阶段秒数", 2), E("阶段秒数", 4))), coil("报警灯"))
    N("32 瞬动操作命令复位", "扫描末尾统一复位HMI瞬动按键位", None, *[("rcoil", t[0]) for t in PLC_TAGS[:7]])
    return lad.build_ob(nets, name="Main", number=1, comment="工业搅拌机顺序控制(32段全中文纯LAD)")


def build_screen() -> str:
    a = []
    white, light, ink, panel = "240,248,252", "186,212,229", "15,32,49", "22,46,66"
    sky, green, gold, red, dim, steel = "68,195,249", "64,225,162", "255,196,82", "255,83,80", "62,84,101", "149,181,201"
    label = lambda s, x, y, w, h=22, z=11, fg=white, bg=None, align="Center", border=0: a.append(
        hmi.text(f"标题{len(a)}", s, x, y, w, h, size=z, fg=fg, bg=bg or panel,
                 fill="Solid" if bg else "Transparent", align=align, border=border, border_color=steel, family="微软雅黑")
    )
    box = lambda x, y, w, h, bg: label("", x, y, w, h, 8, white, bg)
    lamp = lambda n, x, y, c=green, d=18, r=None: a.append(hmi.circle(f"状态{len(a)}", n, x, y, d, on_color=c, off_color=dim, ranges=r))
    io = lambda n, x, y, w=68, edit=False, fmt="99": a.append(
        hmi.io("数值" + n, n, x, y, w, 26, mode="InOutput" if edit else "Output", fmt=fmt, size=13,
               bg="255,233,162" if edit else "219,237,246")
    )
    btn = lambda n, s, x, y, w, h, bg, z=12: a.append(
        hmi.button("按钮" + n, s, x, y, w, h, [("Press", "SetBit", n), ("Release", "ResetBit", n)], size=z, bg=bg, grad1=bg, grad2=bg, border=ink)
    )

    box(0, 0, 800, 420, ink); box(0, 0, 800, 46, "10,65,85"); box(11, 10, 5, 26, green)
    label("工业搅拌机监控系统", 23, 4, 195, 37, 16, white, None, "Near")
    label(HEADER_SUBTITLE, 224, 9, 392, 28, 10, light, None, "Near")
    lamp("运行灯", 627, 13, green, 20); label("运行", 650, 10, 45, 26)
    lamp("报警灯", 710, 13, red, 20); label("报警", 733, 10, 46, 26)

    for x, w, title in [(8, 222, "配方与模式设置"), (238, 330, "搅拌釜实时工况"), (576, 216, "批次监控与控制")]:
        box(x, 54, w, 358, panel); label(title, x, 54, w, 30, 12, white, "31,79,101")
    for j, (s, n) in enumerate([("物料量 kg", "物料设定"), ("流程次数", "流程设定"), ("搅拌次数", "搅拌设定")]):
        y = 94 + 36 * j
        label(s, 19, y, 112, 26, 11, white, None, "Near"); io(n, 134, y, 83, True, "99.99" if j == 0 else "99")
    for j, (s, n) in enumerate([("物料数量越界错误", "物料错误"), ("循环批次数须大于零", "循环错误")]):
        lamp(n, 21, 205 + 25 * j, red, 16); label(s, 45, 201 + 25 * j, 175, 24, 10, "255,206,197", None, "Near")

    btn("模式切换", "模式切换", 19, 268, 199, 36, "29,112,152")
    btn("快速", "快速 5次", 19, 310, 97, 34, "42,97,126", 11)
    btn("精细", "精细 10次", 121, 310, 97, 34, "42,97,126", 11)
    for i, s in enumerate(["快速", "精细", "自定"]):
        lamp("当前模式", 20 + i * 67, 357, green, 16, [(k, k, green if k == i else dim) for k in range(3)])
        label(s, 37 + i * 67, 353, 44, 23, 10)

    for x, s, col in [(250, "物料仓", "149,96,30"), (486, "进水箱", "23,110,158")]:
        label(s, x, 97, 70, 29, 11, white, col); box(x + 31, 126, 8, 43, steel)
    lamp("进料阀", 274, 133, gold, 22); lamp("进水阀", 518, 133, sky, 22)
    box(331, 145, 144, 153, steel); box(335, 149, 136, 145, "19,60,81")
    label("搅拌电机", 359, 97, 88, 29, 11, white, "54,94,121")
    for j, (n, s, col) in enumerate([("搅拌正转", "正转", green), ("搅拌暂停", "暂停", gold), ("搅拌反转", "反转", sky)]):
        lamp(n, 350 + 44 * j, 173, col, 18); label(s, 337 + 44 * j, 197, 44, 21, 10)
    for i, n in enumerate(["高", "中", "低"]):
        lamp(n + "料位", 254, 203 + 32 * i, gold, 16); label(n + "料", 272, 199 + 32 * i, 51, 23, 10, light)
        lamp(n + "水位", 484, 203 + 32 * i, sky, 16); label(n + "水位", 501, 199 + 32 * i, 60, 23, 10, light)
    lamp("排料阀", 392, 308, gold, 22); label("排料阀", 420, 306, 65, 25, 10)
    lamp("研磨电机", 255, 309, green, 20); label("研磨 10s", 277, 307, 76, 24, 10)
    label("配方时长(s)", 275, 376, 130, 26, 11, light); io("配方秒数", 419, 376, 60)

    for i, (s, n) in enumerate([("当前批次", "流程序号"), ("当前搅拌组", "搅拌序号"), ("进水用时 s", "进水秒数"), ("阶段用时 s", "阶段秒数")]):
        label(s, 585, 94 + i * 35, 126, 26, 11, white, None, "Near"); io(n, 714, 94 + i * 35, 65)
    for i, (n, s, c) in enumerate([("开机", "开机初始化", "35,104,141"), ("启动", "启动运行", "9,136,99"),
                                   ("手动排料", "手动排料", "177,101,20"), ("急停", "急停 / 停止", "191,42,52")]):
        btn(n, s, 588, 237 + i * 43, 192, 39, c, 13)
    return hmi.build_screen(a, name="工业搅拌机监控画面", number=1, height=420, back_color=ink)


def build() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    (DIST / "plc_tags.csv").write_text(lad.build_tag_csv(PLC_TAGS), encoding="utf-8", newline="\n")
    (DIST / "秒定时_DB.xml").write_text(lad.build_iec_timer_db("秒定时_DB", 1), encoding="utf-8", newline="\n")
    (DIST / "Main_OB1.xml").write_text(build_ob1(), encoding="utf-8", newline="\n")

    scr = build_screen()
    used_names = {e.text for e in ET.fromstring(scr).findall(".//LinkList/Tag/Name") + ET.fromstring(scr).findall(".//LinkList/Value/Name")}
    hmi_tags = [t for t in PLC_TAGS if t[0] in used_names]
    (DIST / "hmi_tags.xml").write_text(hmi.build_tags(hmi_tags, cycle="500 ms"), encoding="utf-8-sig", newline="\n")
    (DIST / "hmi_screen.xml").write_text(scr, encoding="utf-8-sig", newline="\n")

    sfc.render_sfc(
        "工业搅拌机顺序功能图",
        "MW38 工序编号  /  S1 至 S10 运行灯常亮",
        [
            ("停机", "全部输出断开，计时与序号清零", "按开机且物料合法、无急停"),
            ("初始化待机", "Q0.0 运行灯亮，允许设定配方与模式", "按启动，锁存物料质量与总批数 B"),
            ("定量进料", "Q0.1 进料阀开", "进料满配方时间 T (5/10/15 s)"),
            ("定量进水", "Q0.2 进水阀开，累计进水秒数", "达对应档位水位传感器，锁定搅拌组数 N"),
            ("搅拌正转", "Q0.3 搅拌电机正转", "正转满 10 s"),
            ("首次暂停", "正反转均断开，暂停指示亮", "暂停满 3 s"),
            ("搅拌反转", "Q0.4 搅拌电机反转", "反转满 10 s"),
            ("次轮暂停", "正反转均断开，暂停指示亮", "满 3 s 且已完成 N 组搅拌"),
            ("均质研磨", "Q0.5 研磨电机运行", "研磨满 10 s"),
            ("定量排料", "Q0.6 排料阀开 (时长等于进料 T)", "满 T 秒且已完成全部 B 批"),
            ("完工报警", "Q0.7 报警灯 1Hz 闪烁", "满 5 s 自动停机返回 S0"),
        ],
        DIST / "sfc.png",
        loops=[
            (7, 4, 182, "#006F70", "满 3 s 且组号 < N", "搅拌序号 + 1"),
            (9, 2, 76, "#225882", "满 T 秒且批号 < B", "流程序号 + 1"),
        ],
        notes=[
            ("配方换算", "0<W<5kg 取 5s；5<=W<10kg 取 10s；10<=W<=15kg 取 15s。"),
            ("手动排料与急停", "S2~S8 按手动排料立即转 S9；任意时刻按急停或 W 越界立即回 S0。"),
        ],
    )
    print("04-industrial-batch-mixer build OK:", checker.audit_template_dist(DIST))


if __name__ == "__main__":
    build()
