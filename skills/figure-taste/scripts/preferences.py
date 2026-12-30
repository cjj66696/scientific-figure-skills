"""Resolve explicit, scoped drawing preferences without learning from whole-image votes."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import re
import sys

NUMERIC = {"width_mm", "height_mm", "font_pt", "stroke_pt"}
OPTIONS = {"grid": ("none", "light", "major"), "labels": ("direct", "legend")}
FIELDS = NUMERIC | set(OPTIONS) | {"palette"}
COMMON = {"id", "revision", "task", "kind", "type"}
EXTRA = {"direct": {"field", "value"}, "choice": {"field", "options", "selected"},
         "vote": {"sign"}, "region": {"sign", "points"}}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def token(s):
    return isinstance(s, str) and re.fullmatch(r"[\w.-]{1,80}", s) is not None


def check_style(style):
    need(isinstance(style, dict) and set(style) <= FIELDS, "unsupported style field")
    for f, v in style.items():
        if f in NUMERIC:
            need(number(v) and v > 0, "expected positive dimension")
        elif f == "palette":
            need(isinstance(v, list) and len(v) > 0 and all(
                isinstance(s, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", s) for s in v
            ), "expected RGB color list")
        else:
            need(v in OPTIONS[f], "unsupported style option")


def check_event(e):
    need(isinstance(e, dict) and isinstance(e.get("type"), str) and e["type"] in EXTRA,
         "invalid event type")
    t = e["type"]
    need(set(e) == COMMON | EXTRA[t], "incomplete or extra event fields")
    need(token(e["id"]) and type(e["revision"]) is int and e["revision"] > 0, "invalid id or revision")
    need(all(token(e[k]) or e[k] == "*" for k in ("task", "kind")), "invalid scope")
    if t in ("vote","region"):
        need(type(e["sign"]) is int and e["sign"] in (-1,1), "invalid sign")
        if t == "region":
            coords = e["points"]
            need(isinstance(coords,list) and (len(coords) == 1 or len(coords) >= 3), "invalid outline")
            need(all(isinstance(p, list) and len(p) == 2 and all(
                number(v) and 0 <= v <= 1 for v in p
            ) for p in coords), "invalid point")
        return None
    f = e["field"]
    need(isinstance(f,str) and f in FIELDS, "unrecognized parameter")
    if t == "direct":
        check_style({f:e["value"]})
        return e["value"]
    options = e["options"]
    need(isinstance(options,dict) and len(options) == 2 and all(token(k) for k in options)
         and token(e["selected"]) and e["selected"] in options, "invalid selected option")
    for item in options.values():
        check_style(item)
    a, b = options.values()
    need(a.keys() == b.keys() and {k for k in a if a[k] != b[k]} == {f}, "need one varying field")
    return options[e["selected"]][f]


def resolve(data):
    need(isinstance(data,dict) and set(data) == {"schema","target","defaults","required","events"}
         and data["schema"] == "figure-taste-v1", "invalid schema")
    target = data["target"]
    need(isinstance(target,dict) and set(target) == {"kind","task"} and
         all(token(x) for x in target.values()), "invalid target")
    check_style(data["defaults"])
    check_style(data["required"])
    need(isinstance(data["events"],list), "expected event list")
    candidates, context, seen = {}, [], set()
    for e in data["events"]:
        value = check_event(e)
        need(e["id"] not in seen, "duplicate id")
        seen.add(e["id"])
        if not all(e[k] in ("*", target[k]) for k in target):
            continue
        if value is None:
            context.append(e["id"])
            continue
        rank = (e["type"] == "direct", sum(e[k] != "*" for k in target), e["revision"])
        candidates.setdefault(e["field"], []).append((rank, e["id"], value))

    confirmed, conflicts = {}, {}
    applied = dict(data["defaults"])
    origins = dict.fromkeys(applied, "default")
    for f, records in sorted(candidates.items()):
        top = max(r[0] for r in records)
        best = [(i,v) for rank,i,v in records if rank == top]
        ids = sorted(i for i,_ in best)
        if all(v == best[0][1] for _,v in best):
            applied[f] = best[0][1]
            origins[f] = "confirmed"
            confirmed[f] = {"value":applied[f], "evidence":ids}
        else:
            conflicts[f] = ids
    for f,v in data["required"].items():
        applied[f] = v
        origins[f] = "required"
    return dict(target=target, confirmed=confirmed, conflicts=conflicts, context_only=sorted(context),
                unknown=sorted(FIELDS - set(candidates)), applied=applied, origins=origins)


def verify(profile, proposal):
    check_style(proposal)
    needed = {k for k, v in profile["origins"].items() if v != "default"}
    mismatch = sorted(f for f in needed if proposal.get(f) != profile["applied"][f])
    pending = sorted(f for f in profile["conflicts"] if profile["origins"].get(f) != "required")
    state = "mismatch" if mismatch else "inconclusive" if pending or not needed else "matched"
    return dict(status=state, different=mismatch, pending=pending)


def read(path):
    def unique(pairs):
        need(len(dict(pairs)) == len(pairs), "duplicate JSON key")
        return dict(pairs)

    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    try:
        result = resolve(read(args.input))
        status = 0
        if args.check:
            result["check"] = verify(result, read(args.check))
            status = int(result["check"]["status"] != "matched")
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        print(json.dumps({"status":"invalid","reason":str(exc) if type(exc) is ValueError
                          else type(exc).__name__}),file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
