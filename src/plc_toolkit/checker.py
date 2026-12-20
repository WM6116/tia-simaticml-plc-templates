"""Offline Cross-Artifact Auditor for PLC Tag CSV, SimaticML LAD/DB XML, and WinCC HMI XML.

Catches overlapping PLC memory addresses (%I/%Q/%M), undeclared global variable references in LAD,
SimaticML V15 schema violations, and broken HMI tag/screen bindings — 100% offline for CI.
"""
import pathlib
import re
import xml.etree.ElementTree as ET
from . import lad, hmi

BIT_WIDTHS = {"Bool": 1, "Byte": 8, "Int": 16, "UInt": 16, "Word": 16, "DInt": 32, "UDInt": 32, "DWord": 32, "Real": 32, "Time": 32}
ADDR_RE = re.compile(r"^%([IQM])([BWD])?(\d+)(?:\.([0-7]))?$")


def check_plc_tags_csv(csv_path: str | pathlib.Path, check_overlap: bool = True) -> dict[str, tuple[str, str]]:
    """Parse semicolon PLC tag CSV and check address syntax and memory overlap."""
    p = pathlib.Path(csv_path)
    tags: dict[str, tuple[str, str]] = {}
    occupied: dict[tuple[str, int], str] = {}

    for lineno, raw in enumerate(p.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(";")
        if len(parts) < 3:
            raise ValueError(f"{p.name}:{lineno} invalid CSV row (expected name;type;addr[;comment]): {line}")
        name, dtype, addr = parts[0].strip(), parts[1].strip(), parts[2].strip()
        if name in tags:
            raise ValueError(f"{p.name}:{lineno} duplicate tag name: {name}")
        if dtype not in BIT_WIDTHS:
            raise ValueError(f"{p.name}:{lineno} unsupported PLC data type '{dtype}' on tag '{name}'")
        m = ADDR_RE.fullmatch(addr)
        if not m:
            raise ValueError(f"{p.name}:{lineno} invalid Siemens logical address '{addr}' on tag '{name}'")
        area, width_ch, byte_s, bit_s = m.groups()
        width = BIT_WIDTHS[dtype]
        if dtype == "Bool" and (width_ch is not None or bit_s is None):
            raise ValueError(f"{p.name}:{lineno} Bool tag '{name}' must use bit address %Xbyte.bit, got '{addr}'")
        if dtype != "Bool" and bit_s is not None:
            raise ValueError(f"{p.name}:{lineno} non-Bool tag '{name}' ({dtype}) cannot have bit suffix: '{addr}'")
        if check_overlap:
            start_bit = int(byte_s) * 8 + int(bit_s or 0)
            for b in range(start_bit, start_bit + width):
                key = (area, b)
                if key in occupied:
                    raise ValueError(f"{p.name}:{lineno} address overlap on %{area} bit {b}: '{name}' ({addr}) collides with '{occupied[key]}'")
                occupied[key] = f"{name}({addr})"
        tags[name] = (dtype, addr)
    return tags


def check_lad_xml(xml_path: str | pathlib.Path, valid_globals: set[str] | None = None) -> int:
    """Validate SimaticML FlgNet V15 rules and optionally verify all GlobalVariable symbols exist."""
    p = pathlib.Path(xml_path)
    xml_text = p.read_text(encoding="utf-8-sig")
    lad.validate(xml_text)
    root = ET.fromstring(xml_text)
    for el in root.iter():
        el.tag = el.tag.split("}")[-1]
    nets = list(root.iter("FlgNet"))
    if valid_globals is not None:
        missing = set()
        for acc in root.iter("Access"):
            if acc.get("Scope") == "GlobalVariable":
                comp = acc.find(".//Component")
                if comp is not None and comp.get("Name") not in valid_globals:
                    missing.add(comp.get("Name"))
        if missing:
            raise ValueError(f"{p.name} references undeclared global symbols: {sorted(missing)}")
    return len(nets)


def audit_template_dist(dist_dir: str | pathlib.Path, check_overlap: bool = True) -> dict:
    """Full cross-file audit of a template's dist/ directory."""
    d = pathlib.Path(dist_dir)
    plc_tags: dict[str, tuple[str, str]] = {}
    for csv_f in sorted(d.glob("*.csv")):
        plc_tags.update(check_plc_tags_csv(csv_f, check_overlap=check_overlap))

    # Collect DB/FC block names from XML files so instance DB & FC references are recognized
    known_symbols = set(plc_tags.keys())
    lad_files = []
    for xf in sorted(d.glob("*.xml")):
        if xf.name.startswith("hmi_"):
            continue
        root = ET.fromstring(xf.read_text(encoding="utf-8-sig"))
        for nm in root.findall(".//AttributeList/Name"):
            if nm.text:
                known_symbols.add(nm.text)
        if "<FlgNet" in xf.read_text(encoding="utf-8-sig"):
            lad_files.append(xf)

    total_nets = 0
    for lf in lad_files:
        total_nets += check_lad_xml(lf, valid_globals=known_symbols if plc_tags else None)

    hmi_tag_names: set[str] = set()
    for htf in sorted(d.glob("hmi_*tags*.xml")):
        txt = htf.read_text(encoding="utf-8-sig")
        hmi.validate_tags(txt)
        r = ET.fromstring(txt)
        for t in r.iter("Hmi.Tag.Tag"):
            nm = t.findtext("AttributeList/Name")
            if nm:
                hmi_tag_names.add(nm)

    hmi_screens = 0
    for hsf in sorted(d.glob("hmi_*screen*.xml")):
        txt = hsf.read_text(encoding="utf-8-sig")
        hmi.validate_screen(txt, defined_tags=hmi_tag_names if hmi_tag_names else None)
        hmi_screens += 1

    return {
        "dist": str(d),
        "plc_tags": len(plc_tags),
        "lad_blocks": len(lad_files),
        "lad_networks": total_nets,
        "hmi_tags": len(hmi_tag_names),
        "hmi_screens": hmi_screens,
        "status": "PASS",
    }
