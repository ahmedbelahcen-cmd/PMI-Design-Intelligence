"""Deterministic bounded design search on the GH2 geometry engine."""
from collections import Counter, defaultdict
from decimal import Decimal
from inspect import signature
from itertools import product
from math import isfinite, prod, sqrt

from design_impact import compare, evaluate, fingerprint, generate

DEFAULTS = {p.name: p.default for p in signature(generate).parameters.values()}
COUNTS = {"bays_x", "bays_y", "storeys"}
VARIABLES = tuple(k for k in DEFAULTS if k not in {"material", "height", "slab_overhang"})
CLASSES = ("direct", "indirect", "added", "removed", "unchanged")
METRICS = ("gross_m3", "net_m3", "net_delta_m3", "authored_surface_m2",
           "element_count", "changed_contact_pairs", "parameter_deviation",
           "clear_span_m", "clear_bay_area_m2", *CLASSES)
UNAVAILABLE = ("cost", "duration", "carbon", "reinforcement", "formwork", "structural_feasibility")
DEFAULT_OBJECTIVES = {"net_m3": "min", "authored_surface_m2": "min"}
HARD_LIMIT = 1000


def _numeric(value):
    return type(value) in (float, int) and isfinite(value)


def _parameter(name, value):
    if name == "material":
        if isinstance(value, str) and value.strip():
            return value
    elif name in COUNTS:
        if type(value) is int and value > 0:
            return value
    elif _numeric(value) and (value > 0 or name == "slab_overhang" and value == 0):
        return float(value)
    raise ValueError("Invalid parameter " + name)


def _mapping(value, label, keys):
    if not isinstance(value, dict):
        raise ValueError(label + " must be a JSON object.")
    unknown = sorted(value.keys() - set(keys))
    if unknown:
        raise ValueError(label + " contains unsupported keys: " + ", ".join(unknown))
    return value


def _axis(name, spec, default, limit):
    if spec is None or spec == {"locked": True}:
        return (default,), 0
    if isinstance(spec, dict):
        if set(spec) != {"min", "max", "step"}:
            raise ValueError(name + " requires min, max and step, or locked:true.")
        a, b, step = (_parameter(name, spec[k]) for k in ("min", "max", "step"))
        if a > b:
            raise ValueError(name + " has reversed bounds.")
        a, b, step = map(lambda x: Decimal(str(x)), (a, b, step))
        if (b-a) >= step*limit:
            raise ValueError("Search exceeds MaxScenarios before evaluation.")
        count = int((b-a)//step)+1
        cast = int if name in COUNTS else float
        values = [cast(a+i*step) for i in range(count)]
    elif isinstance(spec, list):
        if not spec:
            raise ValueError(name + " has an empty value list.")
        values = [_parameter(name, v) for v in spec]
    else:
        values = [_parameter(name, spec)]
    unique = tuple(sorted(set(values)))
    return unique, len(values)-len(unique)


def search_grid(reference, space, limit):
    if type(limit) is not int or not 1 <= limit <= HARD_LIMIT:
        raise ValueError("MaxScenarios must be an integer from 1 to {}.".format(HARD_LIMIT))
    reference = _mapping(reference, "ReferenceParameters", DEFAULTS)
    fixed = dict(DEFAULTS, **{k: _parameter(k, v) for k,v in reference.items()})
    _mapping(space, "SearchSpace", VARIABLES)
    axes = [_axis(k, space.get(k), fixed[k], limit) for k in VARIABLES]
    count = prod(len(values) for values, _ in axes)
    if count > limit:
        raise ValueError("Search has {} distinct combinations, exceeding MaxScenarios={}.".format(count, limit))
    return fixed, [dict(fixed, **dict(zip(VARIABLES, row)))
                   for row in product(*(axis for axis, _ in axes))], sum(d for _,d in axes)


def _identity_scope(parameters, boxes):
    x, y = parameters["bays_x"], parameters["bays_y"]
    expected = ((x+1)*(y+1) + x*(y+1) + y*(x+1) + 1)*parameters["storeys"]
    if len(boxes) != expected:
        raise ValueError("GH2 topology does not provide unique PMI IDs.")
    return boxes


def _metrics(reference, parameters, baseline, scenario):
    report = compare(baseline, scenario)
    counts = Counter(row["classification"] for row in report["elements"])
    clear_x = parameters["spacing_x"] - parameters["column_x"]
    clear_y = parameters["spacing_y"] - parameters["column_y"]
    deviation = sqrt(sum(((parameters[k]-reference[k])/reference[k])**2
                         for k in VARIABLES)/len(VARIABLES))
    values = dict(gross_m3=scenario["gross_m3"], net_m3=scenario["net_m3"],
                  net_delta_m3=report["net_delta_m3"],
                  authored_surface_m2=sum(e["surface_indicator_m2"] for e in scenario["elements"].values()),
                  element_count=len(scenario["elements"]), changed_contact_pairs=len(report["changed_contact_pairs"]),
                  parameter_deviation=deviation, clear_span_m=min(clear_x, clear_y),
                  clear_bay_area_m2=clear_x*clear_y, **{k: counts[k] for k in CLASSES})
    return {k: round(v, 9) for k,v in values.items()}


def dominates(left, right):
    """Dominance for vectors already converted to minimization."""
    return all(a <= b for a,b in zip(left,right)) and any(a < b for a,b in zip(left,right))


def pareto_ids(vectors):
    return [key for key, vector in vectors.items()
            if not any(dominates(other, vector) for other in vectors.values())]


def optimize(reference, space, objectives, constraints, limit):
    fixed, candidates, duplicates = search_grid(reference, space, limit)
    if isinstance(objectives, dict) and objectives.keys() & set(UNAVAILABLE):
        raise ValueError("Unavailable objectives: " + ", ".join(sorted(objectives.keys() & set(UNAVAILABLE))))
    _mapping(objectives, "Objectives", METRICS)
    if not objectives or any(v not in ("min", "max") for v in objectives.values()):
        raise ValueError("Objectives require at least one metric with min or max.")
    _mapping(constraints, "Constraints", (*METRICS, *(k for k in DEFAULTS if k != "material")))
    for name, bounds in constraints.items():
        _mapping(bounds, "Constraint " + name, ("min", "max"))
        if (not bounds or not all(map(_numeric, bounds.values()))
                or bounds.get("min", -float("inf")) > bounds.get("max", float("inf"))):
            raise ValueError("Invalid constraint bounds for " + name)
    baseline = evaluate(_identity_scope(fixed, generate(**fixed)))
    scenarios, rows, vectors, by_geometry = {}, [], {}, {}
    for parameters in candidates:
        sid = fingerprint(parameters)
        row = dict(id=sid, parameters=parameters, feasible=False, reasons=[], metrics=None)
        rows.append(row)
        try:
            boxes = _identity_scope(parameters, generate(**parameters))
            geom_key = fingerprint(boxes)
            if geom_key not in by_geometry:
                by_geometry[geom_key] = evaluate(boxes)
            scenario = by_geometry[geom_key]
            metrics = _metrics(fixed, parameters, baseline, scenario)
        except ValueError as exc:
            row["reasons"] = [str(exc)]
            continue
        row["metrics"] = metrics
        quantities = dict(parameters, **metrics)
        row["reasons"] = [name for name, bounds in sorted(constraints.items())
                          if not bounds.get("min", -float("inf")) <= quantities[name]
                          <= bounds.get("max", float("inf"))]
        if row["reasons"]:
            continue
        row["feasible"] = True
        scenarios[sid] = scenario
        vectors[sid] = tuple(metrics[k] * (1 if direction == "min" else -1)
                             for k,direction in objectives.items())
    front = set(pareto_ids(vectors))
    groups = defaultdict(list)
    for sid, vector in vectors.items():
        groups[vector].append(sid)
    rows.sort(key=lambda r: (r["id"] not in front, not r["feasible"], vectors.get(r["id"], ()), r["id"]))
    for row in rows:
        row["pareto"] = row["id"] in front
    columns = list(zip(*vectors.values()))
    constant = [name for name,column in zip(objectives, columns) if len(set(column)) == 1]
    ideal = tuple(min(column) for column in columns)
    common = [sid for sid, vector in vectors.items() if vector == ideal] if len(columns) >= 2 else []
    return dict(reference=fixed, baseline=baseline, scenarios=scenarios, rows=rows,
                vectors=vectors, objectives=objectives.copy(), constant=constant,
                common_optima=common, unavailable=list(UNAVAILABLE),
                duplicate_vectors=[ids for ids in groups.values() if len(ids) > 1],
                repeated_values=duplicates,
                duplicate_geometry=sum(r["metrics"] is not None for r in rows)-len(by_geometry))


def present(result, selection="", weights=None):
    """Rank and select cached scenarios without reevaluating GH2 quantities."""
    keys = list(result["objectives"])
    vectors = result["vectors"]
    weights = {} if weights is None else weights
    _mapping(weights, "Weights", keys)
    if weights and (any(not _numeric(w) or w < 0 for w in weights.values())
                    or not any(weights.values())):
        raise ValueError("Weights require finite non-negative values and one positive weight.")
    rows = [dict(row) for row in result["rows"]]
    columns = list(zip(*vectors.values()))
    ranges = [(min(column), max(column)) for column in columns]
    normalized = {sid: tuple((v-lo)/(hi-lo) if lo != hi else 0
                             for v,(lo,hi) in zip(vector,ranges)) for sid,vector in vectors.items()}
    if weights:
        peak_weight = max(weights.values())
        factors = [weights.get(k, 0)/peak_weight for k in keys]
        total = sum(factors)
        for row in rows:
            if row["feasible"]:
                row["weighted_score"] = sum(w*v for w,v in zip(factors,normalized[row["id"]]))/total
        rows.sort(key=lambda r: (not r["pareto"], not r["feasible"], r.get("weighted_score", 0), r["id"]))
    feasible = [row for row in rows if row["feasible"]]
    selected = None
    if feasible:
        token = str(selection or "").strip()
        by_id = {r["id"]: r for r in feasible}
        if token in by_id:
            selected = by_id[token]
        elif not token or token.isascii() and token.isdecimal() and len(token) < 10:
            index = int(token or 0)
            if index >= len(feasible):
                raise ValueError("SelectedScenario index is outside the feasible table.")
            selected = feasible[index]
        else:
            raise ValueError("SelectedScenario is not a feasible scenario ID.")
    return rows, feasible, selected, normalized


class SearchSession:
    """A rising edge is required for new inputs. Selection and ranking are presentation."""
    def __init__(self):
        self.held = False
        self.key = None
        self.result = None

    def update(self, key, run, calculate):
        rising = run and not self.held
        self.held = run
        if key != self.key:
            self.result = None
        if rising and self.result is None:
            self.key = key
            self.result = calculate()
        return self.result
