"""Rhino 8 document units shared by the two Grasshopper adapters."""
from math import isfinite


def metres_to_model(rhino):
    doc = rhino.RhinoDoc.ActiveDoc
    if doc is None:
        raise ValueError("Open a Rhino document first.")
    if str(doc.ModelUnitSystem) in ("None", "None_", "CustomUnits", "Unset"):
        raise ValueError("Unsupported Rhino model units.")
    scale = rhino.RhinoMath.UnitScale(rhino.UnitSystem.Meters, doc.ModelUnitSystem)
    if not isfinite(scale) or scale <= 0:
        raise ValueError("Invalid Rhino model unit conversion.")
    return scale
