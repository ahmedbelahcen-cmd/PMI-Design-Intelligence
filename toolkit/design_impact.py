"""Parametric axis-aligned design scenarios. Coordinates and quantities use SI."""
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
import json
from math import isfinite, prod

from contact_geometry import changed_contact_pairs
from s4_partition import partition, cell_volume


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def generate(column_x=.4, column_y=.4, beam_width=.3, beam_depth=.5,
             slab=.2, height=3.5, spacing_x=6, spacing_y=6, bays_x=1,
             bays_y=1, storeys=1, material="C30/37", slab_overhang=.2):
    sizes = [column_x, column_y, beam_width, beam_depth, slab, height,
             spacing_x, spacing_y]
    if any(not isfinite(x) or x < 1e-6 for x in sizes):
        raise ValueError("Dimensions must be finite and at least 1 micrometre.")
    if not isfinite(slab_overhang) or slab_overhang < 0:
        raise ValueError("Invalid slab overhang.")
    if any(type(n) is not int or n < 1 for n in (bays_x, bays_y, storeys)):
        raise ValueError("Bay and storey counts must be positive integers.")
    if not isinstance(material, str) or not material.strip():
        raise ValueError("Enter a material designation.")
    if (max(column_x, beam_width) >= spacing_x or max(column_y, beam_width) >= spacing_y
            or beam_width > min(column_x, column_y) or not slab < beam_depth < height):
        raise ValueError("Grid, member dimensions or slab clearance fall outside the box model.")
    if (bays_x + 1) * (bays_y + 1) * storeys > 100:
        raise ValueError("The prototype supports at most 100 columns.")

    boxes = {}

    def add(pid, cls, lo, hi):
        lo, hi = [round(x, 9) for x in lo], [round(x, 9) for x in hi]
        if any(not isfinite(a) or not isfinite(b) or a >= b for a, b in zip(lo, hi)):
            raise ValueError("Invalid solid bounds for " + pid)
        boxes[pid] = dict(cls=cls, lo=lo, hi=hi, material=material,
                          fingerprint=fingerprint([cls, lo, hi]))

    for k in range(storeys):
        z0, z1 = k * height, (k + 1) * height
        suffix = "" if k == 0 else "@L{:02d}".format(k + 1)
        for i in range(bays_x + 1):
            for j in range(bays_y + 1):
                x, y = i * spacing_x, j * spacing_y
                column_id = {(0, 0): "C01", (1, 0): "C02",
                             (1, 1): "C03", (0, 1): "C04"}.get((i, j), "C{}_{}".format(i, j))
                add(column_id + suffix, "COLUMN",
                    (x-column_x/2, y-column_y/2, z0),
                    (x+column_x/2, y+column_y/2, z1))
                if i < bays_x:
                    beam_id = {(0, 0): "B01", (0, 1): "B03"}.get((i, j), "BX{}_{}".format(i, j))
                    add(beam_id + suffix, "BEAM", (x, y-beam_width/2, z1-beam_depth),
                        (x+spacing_x, y+beam_width/2, z1))
                if j < bays_y:
                    beam_id = {(1, 0): "B02", (0, 0): "B04"}.get((i, j), "BY{}_{}".format(i, j))
                    add(beam_id + suffix, "BEAM", (x-beam_width/2, y, z1-beam_depth),
                        (x+beam_width/2, y+spacing_y, z1))
        add("S01" + suffix, "SLAB", (-slab_overhang, -slab_overhang, z1-slab),
            (bays_x*spacing_x+slab_overhang, bays_y*spacing_y+slab_overhang, z1))
    return boxes


def evaluate(boxes):
    if not boxes:
        raise ValueError("A scenario must contain solids.")
    axes, _, owner, memberships, unresolved = partition(boxes)
    if unresolved:
        raise ValueError("S4 allocation has unresolved equal-priority cells: {}".format(len(unresolved)))
    net, overlaps = defaultdict(float), defaultdict(float)
    contacts = defaultdict(list)
    for cell, pid in owner.items():
        volume = cell_volume(axes, cell)
        net[pid] += volume
        for pair in combinations(memberships[cell], 2):
            overlaps[pair] += volume
        for axis in range(3):
            neighbor = list(cell)
            neighbor[axis] += 1
            other = owner.get(tuple(neighbor))
            if other is None or other == pid:
                continue
            lo = [axes[a][cell[a]] for a in range(3)]
            hi = [axes[a][cell[a]+1] for a in range(3)]
            lo[axis] = hi[axis]
            pair = tuple(sorted((pid, other)))
            contacts[pair].append(dict(axis=axis, lo=lo, hi=hi,
                area_m2=prod(hi[a]-lo[a] for a in range(3) if a != axis)))

    elements = {}
    for pid, box in boxes.items():
        lengths = [b-a for a,b in zip(box["lo"], box["hi"])]
        elements[pid] = dict(box, gross_m3=prod(lengths), net_m3=net[pid],
                             surface_indicator_m2=2*sum(a*b for a,b in combinations(lengths,2)))
    return dict(id=fingerprint(boxes), elements=elements,
                gross_m3=sum(e["gross_m3"] for e in elements.values()),
                net_m3=sum(net.values()), contacts=[
                    dict(ids=list(pair), patches=patches, area_m2=sum(p["area_m2"] for p in patches))
                    for pair, patches in sorted(contacts.items())],
                overlaps=[dict(ids=list(pair), volume_m3=value) for pair,value in sorted(overlaps.items())])


def compare(baseline, revision):
    before, after = baseline["elements"], revision["elements"]
    changed_pairs = changed_contact_pairs(baseline["contacts"], revision["contacts"])
    changed = {pid for pair in changed_pairs for pid in pair}
    rows = []
    for pid in sorted(before.keys() | after.keys()):
        old, new = before.get(pid), after.get(pid)
        old_net, new_net = (old or {}).get("net_m3", 0), (new or {}).get("net_m3", 0)
        delta = round(new_net - old_net, 9)
        if old is None:
            status = "added"
        elif new is None:
            status = "removed"
        elif old["fingerprint"] != new["fingerprint"]:
            status = "direct"
        elif abs(delta) > 1e-9:
            status = "indirect"
        else:
            status = "unchanged"
        rows.append(dict(id=pid, classification=status, contact_changed=pid in changed,
                         material_changed=bool(old and new and old["material"] != new["material"]),
                         net_delta_m3=delta, net_delta_pct=100*delta/old_net if old_net else None,
                         gross_delta_m3=(new or {}).get("gross_m3", 0)-(old or {}).get("gross_m3", 0)))
    return dict(schema="pmi.design_geometry.v1", status="research_geometry_only",
                baseline_id=baseline["id"], baseline=baseline, revision=revision, elements=rows,
                changed_contact_pairs=changed_pairs,
                net_delta_m3=revision["net_m3"]-baseline["net_m3"],
                candidate_adjacency=[c["ids"] for c in revision["contacts"]],
                warnings=["S4 hypothetical overlap allocation. Contact areas are geometric.",
                          "Candidate adjacency is undirected. Construction precedence is unavailable.",
                          "Engineering approval, estimation and scheduling are unavailable."])
