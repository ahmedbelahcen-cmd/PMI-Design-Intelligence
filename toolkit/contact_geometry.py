"""Compare allocated contact footprints independent of cell subdivision."""
from math import prod


def changed_contact_pairs(baseline, revision, tolerance=1e-9):
    old = {tuple(c["ids"]): c for c in baseline}
    new = {tuple(c["ids"]): c for c in revision}
    changed = []
    for pair in sorted(old.keys() | new.keys()):
        if pair not in old or pair not in new:
            changed.append(pair)
            continue
        a, b = old[pair], new[pair]
        shared_area = sum(_intersection(p, q) for p in a["patches"] for q in b["patches"])
        if a["area_m2"] + b["area_m2"] - 2*shared_area > tolerance:
            changed.append(pair)
    return changed


def _intersection(a, b):
    axis = a["axis"]
    if axis != b["axis"] or a["lo"][axis] != b["lo"][axis]:
        return 0
    return prod(max(0, min(a["hi"][i], b["hi"][i])-max(a["lo"][i], b["lo"][i]))
                for i in range(3) if i != axis)
