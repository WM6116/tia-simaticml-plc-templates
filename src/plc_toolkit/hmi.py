"""TIA Portal V15 SimaticML HMI TagTable & Screen generator and offline validator.

Tags (Absolute mode):
  tag(name, typ, addr, conn="HMI_连接_1", cycle="1 s")
  - Bool -> Length=1; Int -> Length=2; DInt -> Length=4; Real -> Length=4 + <Coding>IEEE754</Coding>
Screen items:
  text(name, label, x, y, w, h, size=14, ...)
  io(name, tag, x, y, w, h, mode="InOutput"|"Output", fmt="999", size=16, bg="255,255,255")
  button(name, label, x, y, w, h, events=[("Click","SetBit","Tag")], ...)
  circle(name, tag, x, y, size, on_color="50, 190, 110", off_color="217, 217, 217")
"""
import re
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

TAG_SIZES = {"Bool": 1, "Int": 2, "UInt": 2, "Word": 2, "DInt": 4, "UDInt": 4, "DWord": 4, "Real": 4}
DOC_HDR = '<?xml version="1.0" encoding="utf-8"?>\n<Document>\n  <Engineering version="V15" />\n'


def _ml(hid, comp, text="", body=False):
    if text:
        t = f"<Text><body><p>{escape(text)}</p></body></Text>" if body else f"<Text>{escape(text)}</Text>"
    else:
        t = "<Text />"
    return (
        f'<MultilingualText ID="{hid}" CompositionName="{comp}"><ObjectList>'
        f'<MultilingualTextItem ID="{hid}" CompositionName="Items"><AttributeList>'
        f'<Culture>zh-CN</Culture>{t}</AttributeList></MultilingualTextItem></ObjectList></MultilingualText>'
    )


def _font(size=14, family="宋体", style="Bold"):
    return (
        '<Hmi.Globalization.MultiLingualFont ID="0" CompositionName="Font"><ObjectList>'
        '<Hmi.Globalization.FontItem ID="0" CompositionName="Items"><AttributeList>'
        f'<Culture>zh-CN</Culture><FontFamily>{escape(family)}</FontFamily>'
        f'<FontSize>{size}</FontSize><FontStyle>{style}</FontStyle>'
        '</AttributeList></Hmi.Globalization.FontItem></ObjectList></Hmi.Globalization.MultiLingualFont>'
    )


def _renumber_ids(xml_str):
    """Assign globally unique sequential hex IDs to every ID='...' attribute in Document."""
    n = -1

    def repl(_m):
        nonlocal n
        n += 1
        return f'ID="{n:X}"'

    return re.sub(r'\bID="[^"]*"', repl, xml_str)


def _extract_doc_head(base_xml, stop_tag):
    i = base_xml.find(stop_tag)
    return base_xml[:i] if i >= 0 else DOC_HDR


def build_tags(tags, table_name="默认变量表", conn="HMI_连接_1", cycle="1 s", base_xml=None):
    """Build importable Hmi.Tag.TagTable XML. tags: [(name, typ, addr[, comment]), ...]"""
    items = []
    for row in tags:
        name, typ, addr = row[0], row[1], row[2]
        cmt = row[3] if len(row) > 3 else ""
        assert typ in TAG_SIZES, f"unsupported HMI tag type: {typ}"
        coding = "<Coding>IEEE754</Coding>" if typ == "Real" else ""
        items.append(
            f'<Hmi.Tag.Tag ID="0" CompositionName="Tags"><AttributeList>{coding}'
            f'<AcquisitionTriggerMode>Visible</AcquisitionTriggerMode>'
            f'<AddressAccessMode>Absolute</AddressAccessMode>'
            f'<Length>{TAG_SIZES[typ]}</Length>'
            f'<LogicalAddress>{escape(addr)}</LogicalAddress>'
            f'<Name>{escape(name)}</Name></AttributeList>'
            f'<LinkList>'
            f'<AcquisitionCycle TargetID="@OpenLink"><Name>{escape(cycle)}</Name></AcquisitionCycle>'
            f'<Connection TargetID="@OpenLink"><Name>{escape(conn)}</Name></Connection>'
            f'<DataType TargetID="@OpenLink"><Name>{escape(typ)}</Name></DataType>'
            f'<HmiDataType TargetID="@OpenLink"><Name>{escape(typ)}</Name></HmiDataType>'
            f'</LinkList><ObjectList>'
            f'{_ml(0,"Comment",cmt,body=False)}{_ml(0,"DisplayName")}{_ml(0,"TagValue")}'
            f'</ObjectList></Hmi.Tag.Tag>'
        )
    hdr = _extract_doc_head(base_xml, "<Hmi.Tag.TagTable") if base_xml else DOC_HDR
    raw = (
        f'{hdr}<Hmi.Tag.TagTable ID="0"><AttributeList><Name>{escape(table_name)}</Name></AttributeList>'
        f'<ObjectList>{"".join(items)}</ObjectList></Hmi.Tag.TagTable>\n</Document>\n'
    )
    out = _renumber_ids(raw)
    validate_tags(out)
    return out


def text(name, label, x, y, w, h, size=14, family="宋体", bg="255,255,255",
         fill="Transparent", border=0, border_color="71,73,87", fg="49,52,74", align="Near"):
    al = f"<HorizontalAlignment>{align}</HorizontalAlignment>" if align != "Near" else ""
    return (
        f'<Hmi.Screen.TextField ID="0" CompositionName="ScreenItems"><AttributeList>'
        f'<BackColor>{bg}</BackColor><BackFillStyle>{fill}</BackFillStyle>'
        f'<BorderBackColor>{border_color}</BorderBackColor><BorderColor>{border_color}</BorderColor>'
        f'<BorderWidth>{border}</BorderWidth><BottomMargin>2</BottomMargin><CornerRadius>3</CornerRadius>'
        f'<EdgeStyle>Double</EdgeStyle><ForeColor>{fg}</ForeColor>'
        f'<Height>{h}</Height><Left>{x}</Left><LeftMargin>3</LeftMargin>'
        f'<ObjectName>{escape(name)}</ObjectName><RightMargin>2</RightMargin>'
        f'<Top>{y}</Top><TopMargin>2</TopMargin><UseDesignColorSchema>false</UseDesignColorSchema>'
        f'<VerticalAlignment>Middle</VerticalAlignment><Width>{w}</Width>{al}'
        f'</AttributeList><ObjectList>{_font(size,family)}{_ml(0,"Text",label,True)}</ObjectList></Hmi.Screen.TextField>'
    )


def io(name, tag, x, y, w, h, mode="Output", fmt="999", size=16, bg="255,255,255"):
    assert mode in ("InOutput", "Output", "Input")
    return (
        f'<Hmi.Screen.IOField ID="0" CompositionName="ScreenItems"><AttributeList>'
        f'<AboveUpperLimitColor>237, 88, 97</AboveUpperLimitColor><BackColor>{bg}</BackColor>'
        f'<BelowLowerLimitColor>241, 161, 44</BelowLowerLimitColor>'
        f'<BorderBackColor>101, 103, 115</BorderBackColor><BorderColor>71, 73, 87</BorderColor>'
        f'<BorderWidth>2</BorderWidth><BottomMargin>2</BottomMargin><CornerRadius>3</CornerRadius>'
        f'<EdgeStyle>Double</EdgeStyle><ForeColor>49, 52, 74</ForeColor>'
        f'<FormatPattern>{escape(fmt)}</FormatPattern><Height>{h}</Height><Left>{x}</Left><LeftMargin>3</LeftMargin>'
        f'<Mode>{mode}</Mode><ObjectName>{escape(name)}</ObjectName><RightMargin>2</RightMargin>'
        f'<TabIndex>0</TabIndex><Top>{y}</Top><TopMargin>2</TopMargin>'
        f'<UseDesignColorSchema>false</UseDesignColorSchema><VerticalAlignment>Middle</VerticalAlignment><Width>{w}</Width>'
        f'</AttributeList><ObjectList>{_font(size)}{_ml(0,"HelpText")}'
        f'<Hmi.Screen.Property ID="0" CompositionName="Properties"><AttributeList><Name>ProcessValue</Name></AttributeList>'
        f'<ObjectList><Hmi.Dynamic.TagConnectionDynamic ID="0" CompositionName="Dynamic">'
        f'<AttributeList><Indirect>false</Indirect></AttributeList>'
        f'<LinkList><Tag TargetID="@OpenLink"><Name>{escape(tag)}</Name></Tag></LinkList>'
        f'</Hmi.Dynamic.TagConnectionDynamic></ObjectList></Hmi.Screen.Property>'
        f'</ObjectList></Hmi.Screen.IOField>'
    )


def circle(name, tag, x, y, size, on_color="50, 190, 110", off_color="217, 217, 217", ranges=None):
    if ranges is None:
        ranges = [(0, 0, off_color), (1, 1, on_color)]
    r_xml = "".join(
        f'<Hmi.Dynamic.Range ID="0" CompositionName="RangeValues"><AttributeList>'
        f'<BackColor>{c}</BackColor><FlashingType>No</FlashingType>'
        f'<ForeColor>24, 28, 49</ForeColor><LowerLimit>{lo}</LowerLimit><UpperLimit>{hi}</UpperLimit></AttributeList></Hmi.Dynamic.Range>'
        for lo, hi, c in ranges
    )
    return (
        f'<Hmi.Screen.Circle ID="0" CompositionName="ScreenItems"><AttributeList>'
        f'<BackColor>{off_color}</BackColor><BorderColor>24, 28, 49</BorderColor>'
        f'<Height>{size}</Height><Left>{x}</Left><ObjectName>{escape(name)}</ObjectName>'
        f'<Radius>{size // 2}</Radius><Top>{y}</Top><UseDesignColorSchema>false</UseDesignColorSchema><Width>{size}</Width>'
        f'</AttributeList><ObjectList>'
        f'<Hmi.Dynamic.RangeAppearanceAnimation ID="0" CompositionName="Animations">'
        f'<AttributeList><Name>RangeAppearanceAnimation</Name></AttributeList><ObjectList>'
        f'<Hmi.Dynamic.TagElementTrigger ID="0" CompositionName="RangeTag">'
        f'<LinkList><Tag TargetID="@OpenLink"><Name>{escape(tag)}</Name></Tag></LinkList>'
        f'</Hmi.Dynamic.TagElementTrigger>{r_xml}'
        f'</ObjectList></Hmi.Dynamic.RangeAppearanceAnimation></ObjectList></Hmi.Screen.Circle>'
    )


def button(name, label, x, y, w, h, events, size=14,
           bg="99, 101, 113", fg="255, 255, 255", grad1="131, 132, 142", grad2="88, 90, 103", border="71, 73, 87"):
    """events: [(event_name, sys_func, tag_or_screen), ...] e.g. [("Press","SetBit","Start"),("Release","ResetBit","Start")]"""
    evs = []
    for ev_name, func, target in events:
        pname = "ScreenName" if func == "ActivateScreen" else "Tag"
        evs.append(
            f'<Hmi.Event.Event ID="0" CompositionName="Events"><AttributeList><Name>{escape(ev_name)}</Name></AttributeList>'
            f'<ObjectList><Hmi.Event.FunctionListEventHandler ID="0" CompositionName="EventHandler"><ObjectList>'
            f'<Hmi.Event.FunctionListEntry ID="0" CompositionName="FunctionListEntries">'
            f'<AttributeList><Name>{escape(func)}</Name><Type>SystemFunction</Type></AttributeList>'
            f'<ObjectList><Hmi.Event.FunctionListEntryParameter ID="0" CompositionName="Parameters">'
            f'<AttributeList><Name>{pname}</Name></AttributeList>'
            f'<LinkList><Value TargetID="@OpenLink"><Name>{escape(target)}</Name></Value></LinkList>'
            f'</Hmi.Event.FunctionListEntryParameter></ObjectList></Hmi.Event.FunctionListEntry>'
            f'</ObjectList></Hmi.Event.FunctionListEventHandler></ObjectList></Hmi.Event.Event>'
        )
    return (
        f'<Hmi.Screen.Button ID="0" CompositionName="ScreenItems"><AttributeList>'
        f'<BackColor>{bg}</BackColor><BackFillStyle>GradientVertical</BackFillStyle>'
        f'<BorderBackColor>{border}</BorderBackColor><BorderColor>{border}</BorderColor><BorderWidth>2</BorderWidth>'
        f'<CornerRadius>3</CornerRadius><CornerStyle>Pointed</CornerStyle>'
        f'<FirstGradientColor>{grad1}</FirstGradientColor><FirstGradientOffset>15</FirstGradientOffset>'
        f'<FocusColor>148, 182, 231</FocusColor><FocusWidth>2</FocusWidth><ForeColor>{fg}</ForeColor>'
        f'<Height>{h}</Height><Left>{x}</Left><MiddleGradientColor>{bg}</MiddleGradientColor>'
        f'<ObjectName>{escape(name)}</ObjectName><SecondGradientColor>{grad2}</SecondGradientColor>'
        f'<SecondGradientOffset>15</SecondGradientOffset><Top>{y}</Top><UseDesignColorSchema>false</UseDesignColorSchema>'
        f'<UseFirstGradient>true</UseFirstGradient><UseSecondGradient>true</UseSecondGradient><Width>{w}</Width>'
        f'</AttributeList><ObjectList>{"".join(evs)}{_font(size)}{_ml(0,"HelpText")}'
        f'{_ml(0,"TextOff",label,True)}{_ml(0,"TextOn",label,True)}</ObjectList></Hmi.Screen.Button>'
    )


def build_screen(items, name="起保停画面", number=None, height=420, back_color="182, 182, 182", base_xml=None):
    hdr = _extract_doc_head(base_xml, "<Hmi.Screen.Screen") if base_xml else DOC_HDR
    num_xml = f"<Number>{int(number)}</Number>" if number is not None else ""
    raw = (
        f'{hdr}<Hmi.Screen.Screen ID="0"><AttributeList>'
        f'<BackColor>{back_color}</BackColor><Height>{height}</Height>'
        f'<Name>{escape(name)}</Name>{num_xml}</AttributeList><ObjectList>'
        f'{_ml(0,"HelpText")}'
        f'<Hmi.Screen.ScreenLayer ID="0" CompositionName="Layers"><AttributeList>'
        f'<Index>0</Index><Name /><VisibleES>true</VisibleES></AttributeList>'
        f'<ObjectList>{"".join(items)}</ObjectList></Hmi.Screen.ScreenLayer>'
        f'</ObjectList></Hmi.Screen.Screen>\n</Document>\n'
    )
    out = _renumber_ids(raw)
    validate_screen(out)
    return out


def _check_ids(root):
    ids = [e.get("ID") for e in root.iter() if e.get("ID") is not None]
    assert len(ids) == len(set(ids)), "duplicate ID in HMI XML"
    assert all(int(i, 16) >= 0 for i in ids), "non-hex ID in HMI XML"


def validate_tags(xml):
    r = ET.fromstring(xml)
    _check_ids(r)
    for t in r.iter("Hmi.Tag.Tag"):
        dt = t.find("./LinkList/DataType/Name")
        if dt is not None and dt.text == "Real":
            assert t.find("./AttributeList/Coding") is not None, "Real tag requires <Coding>IEEE754</Coding>"
    return True


def validate_screen(xml, defined_tags=None):
    r = ET.fromstring(xml)
    _check_ids(r)
    if defined_tags is not None:
        refs = set()
        for el in r.iter():
            if el.tag in ("Tag", "Value") and el.get("TargetID") == "@OpenLink":
                nm = el.find("Name")
                if nm is not None and nm.text:
                    # skip ActivateScreen ScreenName parameters
                    refs.add(nm.text)
        # filter out screen names referenced by ScreenName parameter
        scr_refs = {
            nm.text
            for p in r.findall(".//Hmi.Event.FunctionListEntryParameter")
            if (p.find("./AttributeList/Name") is not None and p.find("./AttributeList/Name").text == "ScreenName")
            for nm in p.findall("./LinkList/Value/Name")
            if nm.text
        }
        missing = (refs - scr_refs) - set(defined_tags)
        assert not missing, f"HMI screen references undefined tags: {sorted(missing)}"
    return True


if __name__ == "__main__":
    t_spec = [("SB_START", "Bool", "%M10.0"), ("KM", "Bool", "%M10.2"), ("Speed", "Real", "%MD100")]
    txml = build_tags(t_spec)
    sxml = build_screen([
        text("Title", "Demo", 20, 10, 200, 28, 18),
        button("Btn", "Start", 20, 60, 80, 32, [("Press", "SetBit", "SB_START"), ("Release", "ResetBit", "SB_START")]),
        circle("Lamp", "KM", 120, 60, 28),
        io("Val", "Speed", 180, 60, 80, 28, mode="InOutput", fmt="999.9"),
    ], number=1)
    validate_screen(sxml, defined_tags=[x[0] for x in t_spec])
    print(f"HMI Tags ok ({len(txml)} B), Screen ok ({len(sxml)} B)")
