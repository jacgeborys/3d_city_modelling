"""Merge facade_auto JSONs: later files replace earlier entries with the same fid.
python -I scripts/facade_auto_merge.py OUT_TAG base_tag over_tag [...] [--drop DATA.json] -> output/diagnostics/facade_auto_OUT_TAG.json
--drop removes the "edge_ids" of a south data file from earlier tags first (their footprints were clipped there).
"""
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "output/diagnostics"


def main(out, *tags):
    drop = set()
    if "--drop" in tags:
        i = tags.index("--drop")
        drop = set(json.loads((D / tags[i + 1]).read_text())["edge_ids"])
        tags = tags[:i] + tags[i + 2:]
    dest = D / f"facade_auto_{out}.json"
    if dest.exists():
        raise FileExistsError(dest)
    rows, sources = {}, {}
    for tag in tags:
        data = json.loads((D / f"facade_auto_{tag}.json").read_text())
        for b in data["buildings"]:
            if tag != tags[-1] and b["fid"] in drop:
                continue
            rows[b["fid"]] = b
            sources[b["fid"]] = tag
    merged = dict(buildings=list(rows.values()), merged_from=list(tags))
    dest.write_text(json.dumps(merged))
    counts = {t: sum(1 for s in sources.values() if s == t) for t in tags}
    good = sum(1 for b in rows.values() if b.get("reference_wall") is not None)
    print(f"{dest.name}: {len(rows)} buildings ({counts}), {good} with a measured reference wall", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
