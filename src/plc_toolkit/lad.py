"""TIA Portal V15 SimaticML (FlgNet/v2) LAD generator and offline validator.

Boolean expr: "Tag" (NO) | "/Tag" (NC) | ("and", e...) | ("or", e...)
              | ("cmp", op, typ, a, b) | None (powerrail)
  op in Eq|Ne|Gt|Ge|Lt|Le ; operand a/b: "Tag" | ("local", "X") | ("const", typ, val)
Action out:
  ("coil"|"scoil"|"rcoil", tag)
  ("ton", db, "T#1s")                  -> yields Q signal for chaining
  ("ctu", db, pv_int, reset_expr=None[, cv_tag]) -> yields Q signal; R=None emits OpenCon
  ("branch", sub_expr, [out_spec, ...]) -> T-branch from current rung condition
  ("move", src, dst)
  ("math", op, typ, in1, in2, dst)     -> Add|Sub|Mul|Div|Sqrt (Add/Mul emit Card=2)
  ("call", fc_name, params)            -> params: [(pin, sec, typ, op), ...]
"""
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

NS = "http://www.siemens.com/automation/Openness/SW/NetworkSource/FlgNet/v2"
IF_NS = "http://www.siemens.com/automation/Openness/SW/Interface/v3"
COIL = {"coil": "Coil", "scoil": "SCoil", "rcoil": "RCoil"}
CMP_OPS = {"Eq", "Ne", "Gt", "Ge", "Lt", "Le"}
MATH_OPS = {"Add", "Sub", "Mul", "Div", "Sqrt"}
DOC_HDR = '<?xml version="1.0" encoding="utf-8"?>\n<Document>\n  <Engineering version="V15" />\n'


def _op_spec(x):
    if isinstance(x, tuple):
        return x
    return ("global", x)


class Net:
    def __init__(self):
        self.u = 20
        self.parts = []
        self.wires = {}  # src -> [dest xml]
        self.used_pins = set()

    def id(self):
        self.u += 1
        return self.u

    def link(self, src, uid, pin):
        assert (uid, pin) not in self.used_pins, f"duplicate pin target {(uid, pin)}"
        self.used_pins.add((uid, pin))
        self.wires.setdefault(src, []).append(f'<NameCon UId="{uid}" Name="{escape(pin)}" />')

    def link_out_to_ident(self, uid, pin, ident_uid):
        self.wires[(uid, pin)] = [f'<IdentCon UId="{ident_uid}" />']

    def link_open(self, uid, pin):
        oi = self.id()
        self.wires[(uid, pin)] = [f'<OpenCon UId="{oi}" />']

    def acc(self, spec):
        k, *rest = _op_spec(spec)
        i = self.id()
        if k == "global":
            parts = "".join(f'<Component Name="{escape(p)}" />' for p in rest[0].split("."))
            self.parts.append(f'<Access Scope="GlobalVariable" UId="{i}"><Symbol>{parts}</Symbol></Access>')
        elif k == "local":
            parts = "".join(f'<Component Name="{escape(p)}" />' for p in rest[0].split("."))
            self.parts.append(f'<Access Scope="LocalVariable" UId="{i}"><Symbol>{parts}</Symbol></Access>')
        elif k == "const":
            typ, val = rest
            if typ.lower() == "time":
                # V15 TypedConstant for Time MUST NOT contain <ConstantType>
                self.parts.append(
                    f'<Access Scope="TypedConstant" UId="{i}"><Constant>'
                    f'<ConstantValue>{escape(str(val))}</ConstantValue></Constant></Access>'
                )
            else:
                self.parts.append(
                    f'<Access Scope="LiteralConstant" UId="{i}"><Constant>'
                    f'<ConstantType>{escape(typ)}</ConstantType>'
                    f'<ConstantValue>{escape(str(val))}</ConstantValue></Constant></Access>'
                )
        else:
            raise ValueError(f"unknown operand spec: {spec!r}")
        return ("id", i)

    def inst(self, db):
        i = self.id()
        parts = "".join(f'<Component Name="{escape(p)}" />' for p in db.split("."))
        return f'<Instance Scope="GlobalVariable" UId="{i}">{parts}</Instance>'

    def logic(self, e, src="rail"):
        if e is None:
            return src
        if isinstance(e, str):
            neg = e.startswith("/")
            a, c = self.acc(e.lstrip("/")), self.id()
            self.parts.append(
                f'<Part Name="Contact" UId="{c}">'
                + ('<Negated Name="operand" />' if neg else "")
                + "</Part>"
            )
            self.link(a, c, "operand")
            self.link(src, c, "in")
            return (c, "out")
        op, *xs = e
        if op == "and":
            for x in xs:
                src = self.logic(x, src)
            return src
        if op == "or":
            outs = [self.logic(x, src) for x in xs]
            o = self.id()
            self.parts.append(
                f'<Part Name="O" UId="{o}"><TemplateValue Name="Card" '
                f'Type="Cardinality">{len(outs)}</TemplateValue></Part>'
            )
            for n, s in enumerate(outs, 1):
                self.link(s, o, f"in{n}")
            return (o, "out")
        if op == "cmp":
            cmp_op, typ, op1, op2 = xs
            assert cmp_op in CMP_OPS, f"bad cmp op {cmp_op}"
            a1, a2, p = self.acc(op1), self.acc(op2), self.id()
            self.parts.append(
                f'<Part Name="{cmp_op}" UId="{p}">'
                f'<TemplateValue Name="SrcType" Type="Type">{escape(typ)}</TemplateValue></Part>'
            )
            self.link(src, p, "pre")
            self.link(a1, p, "in1")
            self.link(a2, p, "in2")
            return (p, "out")
        raise ValueError(f"unknown expr op: {op!r}")

    def emit(self, spec, src):
        k = spec[0]
        if k in COIL:
            c = self.id()
            self.parts.append(f'<Part Name="{COIL[k]}" UId="{c}" />')
            self.link(src, c, "in")
            self.link(self.acc(spec[1]), c, "operand")
            return None
        if k == "ton":
            _, db, pt = spec
            b = self.id()
            ix = self.inst(db)
            self.parts.append(
                f'<Part Name="TON" Version="1.0" UId="{b}">{ix}'
                f'<TemplateValue Name="time_type" Type="Type">Time</TemplateValue></Part>'
            )
            self.link(src, b, "IN")
            self.link(self.acc(("const", "Time", pt)), b, "PT")
            self.link_open(b, "ET")
            return (b, "Q")
        if k == "ctu":
            _, db, pv = spec[:3]
            rst = spec[3] if len(spec) > 3 else None
            cv_dst = spec[4] if len(spec) > 4 else None
            b = self.id()
            ix = self.inst(db)
            self.parts.append(
                f'<Part Name="CTU" Version="1.0" UId="{b}">{ix}'
                f'<TemplateValue Name="value_type" Type="Type">Int</TemplateValue></Part>'
            )
            self.link(src, b, "CU")
            if rst is None:
                self.link_open(b, "R")
            else:
                self.link(self.logic(rst), b, "R")
            self.link(self.acc(("const", "Int", int(pv))), b, "PV")
            if cv_dst is None:
                self.link_open(b, "CV")
            else:
                self.link_out_to_ident(b, "CV", self.acc(cv_dst)[1])
            return (b, "Q")
        if k == "branch":
            _, sub_expr, sub_outs = spec
            bs = self.logic(sub_expr, src)
            for so in sub_outs:
                self.emit(so, bs)
            return None
        if k == "move":
            _, s_op, dst = spec
            a_s, a_d, p = self.acc(s_op), self.acc(dst), self.id()
            self.parts.append(
                f'<Part Name="Move" UId="{p}" DisabledENO="true">'
                f'<TemplateValue Name="Card" Type="Cardinality">1</TemplateValue></Part>'
            )
            self.link(src, p, "en")
            self.link(a_s, p, "in")
            self.link_out_to_ident(p, "out1", a_d[1])
            return None
        if k == "math":
            _, op, typ, in1, in2, dst = spec
            assert op in MATH_OPS, f"bad math op {op}"
            p = self.id()
            # V15 rule: Add/Mul MUST have Card=2; Sub/Div/Sqrt MUST NOT have Card
            card = '<TemplateValue Name="Card" Type="Cardinality">2</TemplateValue>' if op in ("Add", "Mul") else ""
            self.parts.append(
                f'<Part Name="{op}" UId="{p}" DisabledENO="true">'
                f'<TemplateValue Name="SrcType" Type="Type">{escape(typ)}</TemplateValue>{card}</Part>'
            )
            self.link(src, p, "en")
            if op == "Sqrt":
                self.link(self.acc(in1), p, "in")
            else:
                self.link(self.acc(in1), p, "in1")
                self.link(self.acc(in2), p, "in2")
            self.link_out_to_ident(p, "out", self.acc(dst)[1])
            return None
        if k == "call":
            _, fc_name, params = spec
            p = self.id()
            p_xml = "".join(
                f'<Parameter Name="{escape(pn)}" Section="{escape(sec)}" Type="{escape(typ)}" />'
                for pn, sec, typ, _ in params
            )
            self.parts.append(f'<Call UId="{p}"><CallInfo Name="{escape(fc_name)}" BlockType="FC">{p_xml}</CallInfo></Call>')
            self.link(src, p, "en")
            for pn, sec, _, op_val in params:
                a = self.acc(op_val)
                if sec == "Output":
                    self.link_out_to_ident(p, pn, a[1])
                else:
                    self.link(a, p, pn)
            return None
        raise ValueError(f"unknown output spec: {spec!r}")

    def xml(self):
        w = []
        for idx, (src, dests) in enumerate(self.wires.items(), 1):
            if src == "rail":
                head = "<Powerrail />"
            elif src[0] == "id":
                head = f'<IdentCon UId="{src[1]}" />'
            else:
                head = f'<NameCon UId="{src[0]}" Name="{escape(src[1])}" />'
            w.append(f'<Wire UId="{self.u + idx}">{head}{"".join(dests)}</Wire>')
        return f'<FlgNet xmlns="{NS}"><Parts>{"".join(self.parts)}</Parts><Wires>{"".join(w)}</Wires></FlgNet>'


def net(expr, outs, chain=None):
    """Build FlgNet XML; chain=[(cond_expr, out_spec), ...] or (cond_expr, out_spec) from box Q."""
    n = Net()
    s = n.logic(expr)
    q = None
    for o in outs:
        q = n.emit(o, s) or q
    if chain and q:
        chains = chain if isinstance(chain, list) else [chain]
        for c_expr, c_out in chains:
            cs = n.logic(c_expr, q)
            n.emit(c_out, cs)
    return n.xml()


def validate(xml):
    """Offline checks catching TIA V15 SimaticML import errors without TIA Portal installed."""
    r = ET.fromstring(xml)
    flgs = [r] if r.tag == f"{{{NS}}}FlgNet" else list(r.iter(f"{{{NS}}}FlgNet"))
    assert flgs, "no FlgNet found"
    for f in flgs:
        ids = [e.get("UId") for e in f.iter() if e.get("UId") is not None]
        assert all(i.isdigit() for i in ids), "non-decimal UId in FlgNet"
        parts = [e.get("UId") for e in f.find(f"{{{NS}}}Parts")]
        assert len(parts) == len(set(parts)), "duplicate part/access UId"
        wires = [e.get("UId") for e in f.find(f"{{{NS}}}Wires")]
        assert len(wires) == len(set(wires)), "duplicate wire UId"
        assert sum(1 for _ in f.iter(f"{{{NS}}}Powerrail")) <= 1, "multiple powerrails in one network"
        for tc in f.iter(f"{{{NS}}}Access"):
            if tc.get("Scope") == "TypedConstant":
                assert tc.find(f".//{{{NS}}}ConstantType") is None, "TypedConstant must not have ConstantType in V15"
        for p in f.iter(f"{{{NS}}}Part"):
            nm = p.get("Name")
            if nm in ("Add", "Mul"):
                assert p.find(f"{{{NS}}}TemplateValue[@Name='Card']") is not None, f"{nm} requires Card"
            if nm in ("Sub", "Div", "Sqrt"):
                assert p.find(f"{{{NS}}}TemplateValue[@Name='Card']") is None, f"{nm} forbids Card in V15"
            if nm == "TON":
                assert p.find(f"{{{NS}}}TemplateValue[@Name='time_type']") is not None, "TON requires time_type"
                uid = p.get("UId")
                assert f.find(f".//{{{NS}}}NameCon[@UId='{uid}'][@Name='ET']") is not None, "TON requires ET pin"
            if nm == "CTU":
                uid = p.get("UId")
                assert f.find(f".//{{{NS}}}NameCon[@UId='{uid}'][@Name='CV']") is not None, "CTU requires CV pin"
    return True


def _ml(hid, comp, text=""):
    t = f"<Text>{escape(text)}</Text>" if text else "<Text />"
    return (
        f'<MultilingualText ID="{hid:X}" CompositionName="{comp}"><ObjectList>'
        f'<MultilingualTextItem ID="{hid+1:X}" CompositionName="Items"><AttributeList>'
        f'<Culture>zh-CN</Culture>{t}</AttributeList></MultilingualTextItem></ObjectList></MultilingualText>'
    )


def compile_unit(flg_xml, hid, title="", comment=""):
    return (
        f'<SW.Blocks.CompileUnit ID="{hid:X}" CompositionName="CompileUnits"><AttributeList>'
        f'<NetworkSource>{flg_xml}</NetworkSource><ProgrammingLanguage>LAD</ProgrammingLanguage>'
        f'</AttributeList><ObjectList>{_ml(hid+1,"Comment",comment)}{_ml(hid+3,"Title",title)}'
        f'</ObjectList></SW.Blocks.CompileUnit>'
    )


def build_ob(units, name="Main", number=1, comment="", base_xml=None):
    """Build complete importable SW.Blocks.OB XML (units: [(flg_xml, title, comment), ...])."""
    if base_xml:
        hdr = base_xml[: base_xml.index("<ObjectList>")]
        if "<ProgrammingLanguage>SCL</ProgrammingLanguage>" in hdr:
            hdr = hdr.replace("<ProgrammingLanguage>SCL</ProgrammingLanguage>", "<ProgrammingLanguage>LAD</ProgrammingLanguage>", 1)
    else:
        hdr = (
            f'{DOC_HDR}  <SW.Blocks.OB ID="0">\n    <AttributeList>\n'
            f'      <Interface><Sections xmlns="{IF_NS}"><Section Name="Input">'
            f'<Member Name="Initial_Call" Datatype="Bool" Informative="true" />'
            f'<Member Name="Remanence" Datatype="Bool" Informative="true" />'
            f'</Section><Section Name="Temp" /><Section Name="Constant" /></Sections></Interface>\n'
            f'      <MemoryLayout>Optimized</MemoryLayout><Name>{escape(name)}</Name>'
            f'<Number>{number}</Number><ProgrammingLanguage>LAD</ProgrammingLanguage>'
            f'<SecondaryType>ProgramCycle</SecondaryType><SetENOAutomatically>False</SetENOAutomatically>\n'
            f'    </AttributeList>\n    '
        )
    hid = 3
    cu = []
    for item in units:
        fx, title, cmt = item if isinstance(item, tuple) else (item, "", "")
        cu.append(compile_unit(fx, hid, title, cmt))
        hid += 5
    xml = f'{hdr}<ObjectList>{_ml(1,"Comment",comment)}{"".join(cu)}{_ml(hid,"Title","")}</ObjectList>\n  </SW.Blocks.OB>\n</Document>\n'
    validate(xml)
    return xml


def build_fc(units, name, number, inputs=(), outputs=(), temps=(), comment=""):
    """Build complete importable SW.Blocks.FC XML (inputs/outputs/temps: [(name, typ), ...])."""
    def sec(sname, items):
        if not items:
            return f'<Section Name="{sname}" />'
        m = "".join(f'<Member Name="{escape(n)}" Datatype="{escape(t)}" />' for n, t in items)
        return f'<Section Name="{sname}">{m}</Section>'

    iface = (
        f'<Sections xmlns="{IF_NS}">{sec("Input",inputs)}{sec("Output",outputs)}'
        f'<Section Name="InOut" />{sec("Temp",temps)}<Section Name="Constant" />'
        f'<Section Name="Return"><Member Name="Ret_Val" Datatype="Void" /></Section></Sections>'
    )
    hid = 3
    cu = []
    for item in units:
        fx, title, cmt = item if isinstance(item, tuple) else (item, "", "")
        cu.append(compile_unit(fx, hid, title, cmt))
        hid += 5
    xml = (
        f'{DOC_HDR}  <SW.Blocks.FC ID="0"><AttributeList><Interface>{iface}</Interface>'
        f'<MemoryLayout>Optimized</MemoryLayout><Name>{escape(name)}</Name><Number>{number}</Number>'
        f'<ProgrammingLanguage>LAD</ProgrammingLanguage><SetENOAutomatically>False</SetENOAutomatically>'
        f'</AttributeList><ObjectList>{_ml(1,"Comment",comment)}{"".join(cu)}</ObjectList></SW.Blocks.FC>\n</Document>\n'
    )
    validate(xml)
    return xml


def build_iec_timer_db(name, number):
    """Build importable SW.Blocks.InstanceDB XML for system IEC_TIMER (V15 verified)."""
    return (
        f'{DOC_HDR}  <SW.Blocks.InstanceDB ID="0">\n    <AttributeList>\n'
        f'      <InstanceOfName>IEC_TIMER</InstanceOfName>\n'
        f'      <Interface><Sections xmlns="{IF_NS}"><Section Name="Static">'
        f'<Member Name="PT" Datatype="Time" />'
        f'<Member Name="ET" Datatype="Time"><AttributeList><BooleanAttribute Name="ExternalWritable" SystemDefined="true">false</BooleanAttribute></AttributeList></Member>'
        f'<Member Name="IN" Datatype="Bool" />'
        f'<Member Name="Q" Datatype="Bool"><AttributeList><BooleanAttribute Name="ExternalWritable" SystemDefined="true">false</BooleanAttribute></AttributeList></Member>'
        f'</Section></Sections></Interface>\n'
        f'      <MemoryLayout>Optimized</MemoryLayout>\n'
        f'      <Name>{escape(name)}</Name>\n      <Number>{int(number)}</Number>\n'
        f'      <OfSystemLibElement>IEC_TIMER</OfSystemLibElement>\n'
        f'      <OfSystemLibVersion>1.0</OfSystemLibVersion>\n'
        f'      <ProgrammingLanguage>DB</ProgrammingLanguage>\n'
        f'    </AttributeList>\n    <ObjectList>'
        f'{_ml(1,"Comment","")}{_ml(3,"Title","")}'
        f'</ObjectList>\n  </SW.Blocks.InstanceDB>\n</Document>\n'
    )


def build_iec_counter_db(name, number):
    """Build importable SW.Blocks.InstanceDB XML for system IEC_COUNTER (V15 verified)."""
    members = "".join(
        f'<Member Name="{m}" Datatype="{t}" Remanence="Retain" />'
        for m, t in [("CU", "Bool"), ("CD", "Bool"), ("R", "Bool"), ("LD", "Bool"),
                     ("QU", "Bool"), ("QD", "Bool"), ("PV", "Int"), ("CV", "Int")]
    )
    return (
        f'{DOC_HDR}  <SW.Blocks.InstanceDB ID="0">\n    <AttributeList>\n'
        f'      <InstanceOfName>IEC_COUNTER</InstanceOfName>\n'
        f'      <Interface><Sections xmlns="{IF_NS}"><Section Name="Static">{members}</Section></Sections></Interface>\n'
        f'      <MemoryLayout>Optimized</MemoryLayout>\n'
        f'      <Name>{escape(name)}</Name>\n      <Number>{int(number)}</Number>\n'
        f'      <OfSystemLibElement>IEC_COUNTER</OfSystemLibElement>\n'
        f'      <OfSystemLibVersion>1.0</OfSystemLibVersion>\n'
        f'      <ProgrammingLanguage>DB</ProgrammingLanguage>\n'
        f'    </AttributeList>\n    <ObjectList>'
        f'{_ml(1,"Comment","")}{_ml(3,"Title","")}'
        f'</ObjectList>\n  </SW.Blocks.InstanceDB>\n</Document>\n'
    )


def build_tag_csv(rows):
    """Serialize [(name, datatype, logical_addr, comment), ...] to Openness semicolon CSV."""
    lines = []
    for r in rows:
        name, dtype, addr = r[0], r[1], r[2]
        cmt = r[3] if len(r) > 3 else ""
        lines.append(f"{name};{dtype};{addr};{cmt}")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    # Self-test covering all V15 constructs: Contact/OR/NC, TON, CTU, Cmp+Move, Math, Call
    u1 = net(("and", ("or", "SB_START", "KM"), "/SB_STOP"), [("coil", "KM")])
    u2 = net("KM", [("ton", "IEC_Timer_1_DB", "T#1s")], chain=(None, ("coil", "T1_Q")))
    u3 = net("T3_Q", [("ctu", "IEC_Counter_1_DB", 3, "/KM")], chain=(None, ("rcoil", "KM")))
    u4 = net(("cmp", "Gt", "Real", ("local", "A"), ("const", "Real", "0.0")),
             [("call", "FC_MUL", [("In1", "Input", "Real", ("local", "A")),
                                   ("In2", "Input", "Real", ("local", "A")),
                                   ("Out", "Output", "Real", ("local", "A2"))])])
    u5 = net(None, [("math", "Sub", "Real", ("local", "In1"), ("local", "In2"), ("local", "Out"))])
    ob = build_ob([(u1, "1 StartStop", ""), (u2, "2 TON", ""), (u3, "3 CTU", "")])
    fc = build_fc([(u4, "1 Call", ""), (u5, "2 Sub", "")], "FC_Test", 99,
                  inputs=[("A", "Real"), ("In1", "Real"), ("In2", "Real")],
                  outputs=[("Out", "Real")], temps=[("A2", "Real")])
    print(f"OB ok ({len(ob)} bytes), FC ok ({len(fc)} bytes)")
