#! python 3
"""PMI Construction Impact Heatmap. Rhino 8 Grasshopper Python 3 script mode."""
from math import isfinite
from pathlib import Path
import sys

import Rhino
import clr

clr.AddReference('Grasshopper')
from Grasshopper.Kernel.Types import GH_Material
from System.Drawing import Color

root = str(Path(Toolkit).resolve())
if root not in sys.path:
    sys.path.insert(0, root)
from construction_heatmap import build_preview
from rhino_units import metres_to_model


def display_material(rgb, transparency=0.0):
    display = Rhino.Display.DisplayMaterial(Color.FromArgb(*rgb), transparency)
    try:
        # GH_Material copies the display material.
        return GH_Material(display)
    finally:
        display.Dispose()


def point(x, y, z):
    return G.Point3d(x * scale, y * scale, z * scale)


def bounds(box):
    return G.BoundingBox(point(*box["lo"]), point(*box["hi"]))


def top_anchor(box):
    lo, hi = box["lo"], box["hi"]
    lift = min(0.06, min(hi[i] - lo[i] for i in (0, 1)) * 0.2)
    return point((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2] + lift)


mode = 0 if Mode is None else Mode
transparency = 0.15 if Transparency is None else Transparency
if not isfinite(transparency) or not 0 <= transparency <= 1:
    raise ValueError("Transparency must be between 0 and 1.")
entries, legend, palette, prior_boxes = build_preview(
    Payload, mode, Filter or "", Highlight or "", Palette or "", bool(ShowBaseline))
scale = metres_to_model(Rhino)
G = Rhino.Geometry

Geometry = [bounds(entry["box"]).ToBrep() for entry in entries]
Colors = [Color.FromArgb(*entry["color"]) for entry in entries]
Materials = [display_material(entry["color"], transparency) for entry in entries]
ElementIDs = [entry["id"] for entry in entries]
labels_visible = ShowLabels is None or ShowLabels
LabelPoints = [top_anchor(entry["box"]) for entry in entries] if labels_visible else []
LabelText = [entry["label"] for entry in entries] if labels_visible else []

ContactMarks = []
if ShowContacts is None or ShowContacts:
    for entry in entries:
        if entry["contact_changed"]:
            box = entry["box"]
            radius = min(0.25, min(b-a for a, b in zip(box["lo"][:2], box["hi"][:2])) * 0.4)
            ContactMarks.append(G.Circle(top_anchor(box), radius * scale).ToNurbsCurve())
    if ContactMarks:
        legend.append("Blue rings by default | element has changed geometric contacts.")
ContactMaterial = display_material(palette["contact"])

GhostGeometry = [bounds(box).ToBrep() for box in prior_boxes]
GhostMaterial = display_material(palette["ghost"], 0.82)
HighlightGeometry = [curve for entry in entries if entry["highlighted"]
                     for curve in bounds(entry["box"]).ToBrep().DuplicateEdgeCurves()]
HighlightMaterial = display_material(palette["highlight"])
Legend = "\n".join(legend) if ShowLegend is None or ShowLegend else ""
