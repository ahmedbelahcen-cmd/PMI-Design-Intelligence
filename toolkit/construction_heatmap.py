"""Translate the GH2 scenario payload into geometry-independent preview rows."""
import json
from math import isfinite

SCHEMA = "pmi.design_geometry.v1"
MODES = ("Change classification", "Gross concrete volume", "Net concrete volume",
         "Net volume change", "Net volume change", "Contact relationship changes",
         "Construction cost impact", "Construction duration impact", "Environmental impact")
CLASS_COLORS = {"direct": (200, 46, 40), "indirect": (224, 152, 42),
                "unchanged": (80, 148, 103), "added": (35, 155, 164),
                "removed": (140, 72, 152)}
COLORS = dict(CLASS_COLORS, zero=(188, 195, 199), unavailable=(93, 99, 110),
              contact=(36, 100, 203), low=(158, 206, 214), high=(15, 99, 114),
              positive=(198, 50, 44), negative=(39, 101, 194),
              highlight=(243, 224, 53), ghost=(124, 137, 147))


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key: " + key)
        result[key] = value
    return result


def _number(value):
    return type(value) in (float, int) and isfinite(value)


def _identity(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _scenario(scenario):
    if not isinstance(scenario, dict) or not _identity(scenario.get("id")):
        raise ValueError("Expected a scenario with an ID.")
    elements = scenario.get("elements")
    if not isinstance(elements, dict):
        raise ValueError("Expected scenario elements keyed by PMI ID.")
    for pid, box in elements.items():
        if not _identity(pid) or not isinstance(box, dict):
            raise ValueError("Invalid scenario element identity.")
        lo, hi = box.get("lo"), box.get("hi")
        if (not all(isinstance(point, list) and len(point) == 3
                    and all(map(_number, point)) for point in (lo, hi))
                or any(a >= b for a, b in zip(lo, hi))):
            raise ValueError("Invalid authored box for " + pid)
        gross, net = box.get("gross_m3"), box.get("net_m3")
        if not (_number(gross) and _number(net) and 0 <= net <= gross + 1e-9 and gross > 0):
            raise ValueError("Invalid reported volumes for " + pid)
    return elements


def read_payload(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Connect the Design Impact Engine Payload output.")
    payload = json.loads(text, object_pairs_hook=_unique_pairs)
    if (not isinstance(payload, dict) or payload.get("schema") != SCHEMA
            or payload.get("status") != "research_geometry_only"):
        raise ValueError("Expected " + SCHEMA + " research geometry payload.")
    revision = _scenario(payload.get("revision"))
    baseline_id, baseline = payload.get("baseline_id"), payload.get("baseline")
    if not _identity(baseline_id):
        raise ValueError("Missing baseline scenario ID.")
    before = None
    if baseline is not None:
        before = _scenario(baseline)
        if baseline["id"] != baseline_id:
            raise ValueError("Baseline scenario ID mismatch.")
    rows = payload.get("elements")
    if not isinstance(rows, list):
        raise ValueError("Expected change rows as an array.")
    seen = set()
    for row in rows:
        pid = row.get("id") if isinstance(row, dict) else None
        if not _identity(pid) or pid in seen:
            raise ValueError("Missing or repeated PMI ID in change rows: " + str(pid))
        seen.add(pid)
        cls = row.get("classification")
        if not isinstance(cls, str) or cls not in CLASS_COLORS:
            raise ValueError("Unknown change classification for " + pid)
        if (pid in revision) != (cls != "removed"):
            raise ValueError("Revision identity disagrees with classification for " + pid)
        if before is not None and (pid in before) != (cls != "added"):
            raise ValueError("Baseline identity disagrees with classification for " + pid)
        if cls == "removed" and before is None:
            raise ValueError("Removed element requires baseline bounds: " + pid)
        pct = row.get("net_delta_pct")
        if (type(row.get("contact_changed")) is not bool
                or not _number(row.get("net_delta_m3"))
                or "net_delta_pct" not in row
                or (pct is not None and not _number(pct))):
            raise ValueError("Invalid change metrics for " + pid)
    if seen != revision.keys() | (before or {}).keys():
        raise ValueError("Scenario and change row identities differ.")
    return before, revision, rows


def _palette(text):
    if not text:
        return COLORS
    overrides = json.loads(text, object_pairs_hook=_unique_pairs)
    if not isinstance(overrides, dict):
        raise ValueError("Palette must be a JSON object of RGB overrides.")
    for name, rgb in overrides.items():
        if (name not in COLORS or not isinstance(rgb, list) or len(rgb) != 3
                or any(type(c) is not int or not 0 <= c <= 255 for c in rgb)):
            raise ValueError("Invalid palette colour for " + name)
    return dict(COLORS, **overrides)


def _mix(a, b, weight):
    return tuple(round(x + (y - x)*weight) for x, y in zip(a, b))


def _key(name, rgb):
    return "{} #{:02X}{:02X}{:02X}".format(name, *rgb)


def build_preview(text, mode=0, filter_ids="", highlight_ids="", palette="", show_baseline=False):
    if type(mode) is not int or not 0 <= mode < len(MODES):
        raise ValueError("Mode must be an integer from 0 to 8.")
    before, after, rows = read_payload(text)
    rgb = _palette(palette)
    filtered = {s.strip() for s in filter_ids.split(",") if s.strip()}
    highlighted = {s.strip() for s in highlight_ids.split(",") if s.strip()}
    unknown = (filtered | highlighted) - {r["id"] for r in rows}
    if unknown:
        raise ValueError("Unknown PMI IDs: " + ", ".join(sorted(unknown)))
    rows = [r for r in rows if not filtered or r["id"] in filtered]
    units = "m³" if mode in (1, 2, 3) else "%" if mode == 4 else ""
    quantity = {1: "gross_m3", 2: "net_m3"}.get(mode)
    delta = {3: "net_delta_m3", 4: "net_delta_pct"}.get(mode)
    values = {}
    for row in rows:
        pid = row["id"]
        if quantity:
            values[pid] = after.get(pid, {}).get(quantity)
        elif delta:
            values[pid] = row[delta]
    peak = max((abs(v) for v in values.values() if v is not None), default=0)
    entries = []
    for row in rows:
        pid = row["id"]
        value = values.get(pid)
        if mode == 0:
            label = row["classification"]
            color = rgb[label]
        elif mode == 5:
            label = "Changed" if row["contact_changed"] else "Unchanged"
            color = rgb["contact" if row["contact_changed"] else "zero"]
        elif value is None:
            label, color = "Unavailable", rgb["unavailable"]
        elif value == 0:
            label, color = "0 " + units, rgb["zero"]
        else:
            precision = ".3g" if quantity else "+.3g"
            label = format(value, precision) + " " + units
            if quantity:
                color = _mix(rgb["low"], rgb["high"], value / peak)
            else:
                color = _mix(rgb["zero"], rgb["positive" if value > 0 else "negative"],
                             0.25 + 0.75 * abs(value) / peak)
        entries.append(dict(id=pid, box=after.get(pid) or before[pid], color=color, value=value,
                            label=pid + " | " + label, highlighted=pid in highlighted,
                            contact_changed=row["contact_changed"]))

    legend = [MODES[mode] + (" (" + units + ")" if units else "")]
    if mode == 0:
        legend.extend(_key(name.capitalize(), rgb[name]) for name in CLASS_COLORS)
    elif quantity:
        legend.extend([_key("Zero", rgb["zero"]), _key("Low positive", rgb["low"]),
                       _key("Peak {:.3g} {}".format(peak, units), rgb["high"]),
                       _key("Unavailable", rgb["unavailable"])])
    elif delta:
        legend.extend([_key("Negative", rgb["negative"]), _key("Zero", rgb["zero"]),
                       _key("Positive", rgb["positive"]), _key("Unavailable", rgb["unavailable"]),
                       "Colour scale ±{:.3g} {}".format(peak, units)])
    elif mode == 5:
        legend.extend([_key("Changed", rgb["contact"]), _key("Unchanged", rgb["zero"])])
    else:
        legend.append(_key("Unavailable", rgb["unavailable"]) + " | qualified PMI results absent")
    if mode in (1, 2):
        legend.append("Revision quantities | removed elements have no revision value.")
    if mode == 3:
        legend.append("Signed revision minus baseline in cubic metres.")
    if mode == 4:
        legend.append("Change relative to baseline | unavailable when baseline net volume is zero.")
    if show_baseline and before is None:
        legend.append("Baseline preview unavailable in this payload.")
    ghosts = []
    if show_baseline and before is not None:
        for entry in entries:
            pid = entry["id"]
            box = before.get(pid)
            if box and pid in after and (box["lo"], box["hi"]) != (entry["box"]["lo"], entry["box"]["hi"]):
                ghosts.append(box)
        if ghosts:
            legend.append(_key("Baseline ghost | prior bounds of modified elements", rgb["ghost"]))
    if highlighted:
        legend.append(_key("Highlighted outline", rgb["highlight"]))
    return entries, legend, rgb, ghosts
