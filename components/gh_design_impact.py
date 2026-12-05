#! python 3
"""Grasshopper Python 3 script mode. Inputs and outputs are listed in README.md."""
from pathlib import Path
import json
import sys
import Rhino

root = str(Path(Toolkit).resolve())
if root not in sys.path:
    sys.path.insert(0, root)
from design_impact import compare, evaluate, generate
from rhino_units import metres_to_model

settings = json.loads(Parameters or "{}")
reference = dict(settings, column_x=0.4, column_y=0.4)
revision = dict(settings, column_x=ColumnXmm / 1000.0, column_y=ColumnYmm / 1000.0)
before, after = evaluate(generate(**reference)), evaluate(generate(**revision))
result = compare(before, after)
scale = metres_to_model(Rhino)
G = Rhino.Geometry

def brep(box):
    points = [G.Point3d(*(v * scale for v in box[k])) for k in ("lo", "hi")]
    return G.BoundingBox(*points).ToBrep()

def by_status(status):
    return [brep(after["elements"][r["id"]]) for r in result["elements"]
            if r["classification"] == status]

Direct = by_status("direct")
Indirect = by_status("indirect")
Unchanged = by_status("unchanged")
ContactMarkers = []
for r in result["elements"]:
    if r["contact_changed"] and r["classification"] == "unchanged":
        box = after["elements"][r["id"]]
        point = G.Point3d((box["lo"][0]+box["hi"][0])*scale/2,
                          (box["lo"][1]+box["hi"][1])*scale/2, box["hi"][2]*scale)
        ContactMarkers.append(point)
Payload = json.dumps(result, indent=2)
Summary = ("Gross {:.3f} to {:.3f} m³\nNet {:.3f} to {:.3f} m³ ({:+.3f} m³)\n"
           + "\n".join(r["id"]+" "+r["classification"]+
                       (" | contacts changed" if r["contact_changed"] else "") for r in result["elements"])
           ).format(before["gross_m3"], after["gross_m3"], before["net_m3"],
                    after["net_m3"], result["net_delta_m3"])
