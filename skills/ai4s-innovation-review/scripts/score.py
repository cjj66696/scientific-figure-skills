"""Validate a five-dimension evidence record and perform exact CII arithmetic."""
import argparse
import json
from pathlib import Path

WEIGHTS = {"D1": 25, "D2": 25, "D3": 20, "D4": 15, "D5": 15}
BANDS = ((150, "工具层"), (250, "假说层"), (350, "范式内创新"), (501, "范式创造"))


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def text(record, key, loc):
    value = record.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{loc}.{key} must be nonblank text")
    return value.strip()


def score(data):
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    result = {key: text(data, key, "input") for key in ("subject", "version")}
    dims = data.get("dimensions")
    if not isinstance(dims, dict) or set(dims) != set(WEIGHTS):
        raise ValueError("Include exactly D1 to D5, using a null score and a gap when unknown")
    records = {}
    missing = []
    total = 0
    for key, weight in WEIGHTS.items():
        row = dims[key]
        if not isinstance(row, dict) or "score" not in row:
            raise ValueError(f"Expected {key}.score")
        n = row["score"]
        if n is None:
            missing.append(key)
            records[key] = dict(score=None, weight=weight, gap=text(row, "gap", key))
            continue
        if type(n) is not int or not 0 <= n <= 5:
            raise ValueError(f"{key}.score must be an integer 0 to 5 or null")
        total += weight * n
        records[key] = dict(score=n, weight=weight, source=text(row, "source", key),
                            reason=text(row, "reason", key), weighted=f"{weight*n/100:.2f}")
    result.update(dimensions=records, pending=missing, cii=None, band=None)
    if not missing:
        result["cii"] = f"{total/100:.2f}"
        result["band"] = next(label for high, label in BANDS if total < high)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        result = score(json.loads(args.input.read_text(encoding="utf-8-sig"),
                                  object_pairs_hook=unique))
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
