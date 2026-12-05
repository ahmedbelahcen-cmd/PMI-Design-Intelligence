"""Geometry-only functions copied from S4 tools/s4_geometry.py."""
from itertools import product

PRIORITY = {"SLAB": 3, "COLUMN": 2, "BEAM": 1}

def partition(boxes):
    axes = [sorted({b[k][i] for b in boxes.values() for k in ("lo", "hi")}) for i in range(3)]
    shape = [len(a) - 1 for a in axes]
    owner, members_of, unresolved = {}, {}, []
    for idx in product(*[range(n) for n in shape]):
        c = [(axes[i][idx[i]] + axes[i][idx[i] + 1]) / 2 for i in range(3)]
        mem = sorted(pid for pid, b in boxes.items() if all(b["lo"][i] < c[i] < b["hi"][i] for i in range(3)))
        if not mem:
            continue
        members_of[idx] = mem
        top = max(PRIORITY[boxes[p]["cls"]] for p in mem)
        winners = [p for p in mem if PRIORITY[boxes[p]["cls"]] == top]
        if len(winners) > 1:
            unresolved.append({"cell": idx, "members": mem})
            continue
        owner[idx] = winners[0]
    return axes, shape, owner, members_of, unresolved


def cell_volume(axes, idx):
    v = 1.0
    for i in range(3):
        v *= axes[i][idx[i] + 1] - axes[i][idx[i]]
    return v


