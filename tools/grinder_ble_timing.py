"""Summarize one GrinderInterval console JSON response, never an OTA or device client."""
import argparse
import json
import math
from pathlib import Path
from statistics import median, pstdev


def summarize(response):
    run = response["GrinderInterval"]
    request, count, rows = run["Request"], run["Total"], run["FastOff"]
    if type(request) is not int or request not in (0, 6, 12, 24):
        raise ValueError("invalid requested interval")
    if type(count) is not int or not isinstance(rows, list) or not 1 <= count <= 32 or count != len(rows):
        raise ValueError("empty, truncated or overflowing run; repeat with 1 to 32 samples")
    times = []
    actual = set()
    for row in rows:
        if not isinstance(row, list) or len(row) != 3 or any(type(n) is not int for n in row):
            raise ValueError("expected [id, interval, elapsed_us]")
        request_id, interval, elapsed = row
        if not (1 <= request_id <= 255 and 6 <= interval <= 3200 and 0 <= elapsed <= 0xFFFFFFFF):
            raise ValueError("invalid sample")
        times.append(elapsed)
        actual.add(interval)
    if len(actual) != 1 or (request and request not in actual):
        raise ValueError(f"interval changed or request not applied: requested {request}, observed {sorted(actual)}")
    return {
        "requested_ms": request * 1.25 if request else None,
        "observed_ms": actual.pop() * 1.25,
        "n": count,
        "plug_processing_us": {
            "median": median(times),
            "p95": sorted(times)[math.ceil(0.95 * count) - 1],
            "max": max(times),
            "stddev": round(pstdev(times), 2),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(summarize(json.loads(args.snapshot.read_text(encoding="utf-8-sig"))), indent=2))
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.error(str(error))
