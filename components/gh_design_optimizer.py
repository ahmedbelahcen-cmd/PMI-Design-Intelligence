#! python 3
"""PMI Multi-Objective Design Optimizer for Grasshopper Python 3 Script Mode."""
import json
from pathlib import Path
import sys

import Rhino
import scriptcontext

root = str(Path(Toolkit).resolve())
if root not in sys.path:
    sys.path.insert(0, root)
from design_optimizer import DEFAULT_OBJECTIVES, SearchSession, optimize, present
from design_impact import compare
from rhino_units import metres_to_model


def read(text, fallback):
    return json.loads(text) if text else fallback


ScenarioIDs = ScenarioTable = ParetoIDs = ParetoTable = []
SelectedParameters = SelectedPayload = ""
SelectedGeometry = PlotPoints = PlotLabels = ParetoPoints = DominatedPoints = SelectedPoint = []
PlotAxes = ""
Summary = "Set Run to True to evaluate the search."

key = (root, ReferenceParameters, SearchSpace, Objectives, Constraints, MaxScenarios)
cache_id = ("PMI GH4 v1", str(ghenv.Component.InstanceGuid))
session = scriptcontext.sticky.setdefault(cache_id, SearchSession())
result = session.update(key, bool(Run), lambda: optimize(
    read(ReferenceParameters, {}), read(SearchSpace, {}),
    read(Objectives, DEFAULT_OBJECTIVES), read(Constraints, {}),
    128 if MaxScenarios is None else MaxScenarios))
if result is not None:
    rows, feasible, selected, normalized = present(result, SelectedScenario, read(Weights, {}))
    ScenarioIDs = [row["id"] for row in feasible]
    ScenarioTable = [json.dumps(row, ensure_ascii=False) for row in rows]
    ParetoIDs = [row["id"] for row in feasible if row["pareto"]]
    ParetoTable = [json.dumps(row, ensure_ascii=False) for row in rows if row["pareto"]]
    G = Rhino.Geometry

    def plot_point(sid):
        vector = normalized[sid]
        return G.Point3d(vector[0], vector[1] if len(vector) > 1 else 0, 0)

    PlotPoints = [plot_point(sid) for sid in ScenarioIDs]
    PlotLabels = ["{} | {} | {}".format(
        index, row["id"][:8],
        ", ".join("{}={:.6g}".format(k, row["metrics"][k]) for k in result["objectives"]))
        for index, row in enumerate(feasible)]
    ParetoPoints = [plot_point(sid) for sid in ParetoIDs]
    DominatedPoints = [plot_point(row["id"]) for row in feasible if not row["pareto"]]
    objectives = list(result["objectives"])
    PlotAxes = "X {} | Y {} | normalized penalty from 0 best to 1 worst".format(
        objectives[0], objectives[1] if len(objectives) > 1 else "unused")
    if selected:
        scenario = result["scenarios"][selected["id"]]
        SelectedParameters = json.dumps(selected["parameters"])
        SelectedPayload = json.dumps(compare(result["baseline"], scenario))
        SelectedPoint = [plot_point(selected["id"])]
        scale = metres_to_model(Rhino)
        for box in scenario["elements"].values():
            lo, hi = [G.Point3d(*(v*scale for v in box[k])) for k in ("lo", "hi")]
            SelectedGeometry.append(G.BoundingBox(lo, hi).ToBrep())
    notes = ["{} evaluated | {} feasible | {} Pareto | {} infeasible".format(
        len(rows), len(feasible), len(ParetoIDs), len(rows)-len(feasible)),
        "Duplicate objective vectors: {} groups | repeated axis entries: {} | duplicate geometries: {}".format(
            len(result["duplicate_vectors"]), result["repeated_values"], result["duplicate_geometry"]),
        "Unavailable objectives: " + ", ".join(result["unavailable"]),
        "Geometric exploration only. D13 active."]
    if selected:
        notes.append("Selected " + selected["id"])
    if not feasible:
        notes.append("No alternatives satisfy the geometric constraints. Inspect ScenarioTable.")
    if result["constant"]:
        notes.append("Constant objectives: " + ", ".join(result["constant"]))
    if result["common_optima"]:
        notes.append("All objectives share {} optimum scenario(s). No objective conflict at the optimum.".format(
            len(result["common_optima"])))
    Summary = "\n".join(notes)
elif Run:
    Summary = "Search inputs changed or the run failed. Set Run False, then True to evaluate."
