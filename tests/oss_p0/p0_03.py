"""Reproduce P0-03 on the isolated Windows interpreter and P0-02 synthetic inputs."""
import argparse
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

import benchmark as previous
import p0_02


ROOT = previous.ROOT
HISTORY_EVIDENCE = ROOT / "docs/acceptance/oss/evidence/oss_p0_02/duckdb_benchmark.json"
GEO_LIMITS = dict(bbox=previous.HISTORY_BBOX, max_records=1000, max_scanned=10000,
                  max_decoded_bytes=128 * 1024 * 1024)


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def scratch_path(text):
    path = Path(text).absolute()
    previous.verify(path.parent == ROOT / ".pytest-tmp" and path.name.startswith("oss-p0-03-")
                    and path.is_dir() and path.resolve() == path and not path.is_junction(),
                    "use a dedicated, local OSS-P0-03 working directory")
    return path


def prepare(scratch):
    expected = json.loads(HISTORY_EVIDENCE.read_bytes())
    evidence = {}
    for size in (100_000, 500_000):
        folder = p0_02.prepare(scratch, size)
        historical = expected[f"batch_{size}"]["outcome"]["inputs"]
        actual = [dict(name=item["name"], bytes=(folder / item["name"]).stat().st_size,
                       sha256=previous.digest(folder / item["name"])) for item in historical]
        previous.verify(historical == actual, f"changed historical fixture bytes for {size}")
        evidence[size] = actual
    save(scratch / "input_proof.json", evidence)


def geo_worker(folder, duck, warm):
    t0 = time.perf_counter()
    previous.install_guard()
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.append(str(ROOT / ".venv/Lib/site-packages"))
    from verdantrock_leads.multi_source.overture_controlled.duckdb_local import select_experimental_records
    from verdantrock_leads.multi_source.overture_controlled.local_locator import VerifiedRegionalParquet

    path = folder / "history.parquet"
    previous.verify(path.is_file() and path.resolve() == path, "historical input must be local")
    asset = VerifiedRegionalParquet(
        asset_id="oss-p0-01-historical-synthetic", release="2026-09-23.1",
        official_url=("https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/"
                      "theme=places/type=place/part-oss-synthetic.parquet"),
        sha256=previous.HISTORY_SHA, byte_size=753553, country_code="SG",
        region_bbox=(-180, -90, 180, 90), synthetic=True,
    )
    initialization = time.perf_counter() - t0
    result = []
    for pass_index in range(5 if warm else 1):
        before = previous.counters()
        cpu_start, wall_start = time.process_time(), time.perf_counter()
        selection = select_experimental_records(asset, path.read_bytes(), use_duckdb=duck, **GEO_LIMITS)
        wall, cpu = time.perf_counter() - wall_start, time.process_time() - cpu_start
        after = previous.counters()
        if not warm or pass_index:
            result.append(dict(wall_seconds=wall, cpu_seconds=cpu,
                               rss_bytes=after["peak_rss_bytes"],
                               read_bytes=after["io_read_bytes"]-before["io_read_bytes"],
                               write_bytes=after["io_write_bytes"]-before["io_write_bytes"],
                               rows=len(selection.records), result_sha256=previous.sha(selection.records),
                               engine=selection.engine, fallback=selection.fallback_reason))
    previous.verify(not previous.ATTEMPTS, f"unexpected I/O audit events: {previous.ATTEMPTS}")
    return dict(initialization_seconds=initialization, measurements=result, network_events=previous.ATTEMPTS,
                excluded_local_probes=previous.LOCAL_PROBES)


def child(scratch, action, engine, size=100_000, warm=False):
    args = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).resolve()), str(scratch),
            action, "--engine", engine, "--size", str(size)]
    if warm:
        args.append("--warm")
    environment = dict(os.environ, TEMP=str(scratch), TMP=str(scratch))
    start = time.perf_counter()
    proc = subprocess.run(args, cwd=scratch, env=environment, capture_output=True, encoding="utf-8", timeout=100)
    elapsed = time.perf_counter() - start
    if proc.returncode:
        # Keep task evidence useful without embedding the workstation path.
        error = proc.stderr[-3500:].replace(str(ROOT), "<workspace>")
        raise RuntimeError(f"{engine} exited {proc.returncode}: {error}")
    return json.loads(proc.stdout), elapsed


def performance(scratch):
    runs = {"arrow": [], "duckdb": []}
    summaries = {}
    errors = []
    for warm in (False, True):
        for repeat in range(3):
            order = ("arrow", "duckdb") if repeat % 2 == 0 else ("duckdb", "arrow")
            for engine in order:
                try:
                    result, elapsed = child(scratch, "geo-worker", engine, warm=warm)
                    runs[engine].append(dict(result, warm=warm, startup_through_exit_seconds=elapsed))
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    errors.append(dict(engine=engine, warm=warm, process=repeat, detail=str(exc)))
                save(scratch / "geo-results.json", dict(processes=runs, errors=errors))
    for engine, records in runs.items():
        summaries[engine] = {}
        for temperature in (False, True):
            matched = [record for record in records if record["warm"] == temperature]
            measures = [row for run in matched for row in run["measurements"]]
            if not measures:
                continue
            values = sorted(item["wall_seconds"] for item in measures)
            summaries[engine]["hot" if temperature else "cold"] = dict(
                iterations=len(measures), median_seconds=median(values),
                p95_seconds=values[math.ceil(len(values) * 0.95)-1],
                median_cpu_seconds=median(row["cpu_seconds"] for row in measures),
                max_rss_bytes=max(row["rss_bytes"] for row in measures),
                median_read_bytes=median(row["read_bytes"] for row in measures),
                median_write_bytes=median(row["write_bytes"] for row in measures),
                median_init_seconds=median(row["initialization_seconds"] for row in matched),
                median_process_seconds=median(row["startup_through_exit_seconds"] for row in matched),
            )
    output_matches = not errors and all(
        item["result_sha256"] == p0_02.GEO_DIGEST and item["rows"] == 250
        and item["engine"] == engine and item["fallback"] is None
        for engine, records in runs.items() for record in records for item in record["measurements"]
    )
    save(scratch / "geo-results.json", dict(processes=runs, summary=summaries, errors=errors,
                                            geo_digest=p0_02.GEO_DIGEST, result_matches=output_matches))
    return not output_matches


def historical_controls(scratch):
    historical = json.loads(HISTORY_EVIDENCE.read_bytes())
    results = {}
    for size, fmt in ((100_000, "csv"), (100_000, "parquet"), (500_000, "parquet")):
        datum = historical[f"batch_{size}"]
        case = {}
        for engine in ("arrow", "duck"):
            value, elapsed = child(scratch, "control-worker", f"{engine}-{fmt}", size=size)
            historical_engine = f"{'duck201' if engine == 'duck' else engine}-{fmt}"
            expected = datum["results"][historical_engine]["data"]
            value["historical_result_matches"] = value["data"] == expected
            value["independent_counts_match"] = value["data"]["counts"] == datum["outcome"]["count_oracle"]
            value["startup_through_exit_seconds"] = elapsed
            case[engine] = value
        case["cross_engine_result_matches"] = case["arrow"]["data"] == case["duck"]["data"]
        results[f"{size}-{fmt}"] = case
        save(scratch / "historical-results.json", results)
    return not all(item["cross_engine_result_matches"] and all(
        item[engine]["historical_result_matches"] and item[engine]["independent_counts_match"]
        for engine in ("arrow", "duck")) for item in results.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch")
    parser.add_argument("action", choices=("prepare", "geo", "controls", "geo-worker", "control-worker"))
    parser.add_argument("--engine")
    parser.add_argument("--size", type=int, choices=(100_000, 500_000), default=100_000)
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    scratch = scratch_path(args.scratch)
    if args.action == "prepare":
        prepare(scratch)
    elif args.action == "geo":
        return performance(scratch)
    elif args.action == "controls":
        return historical_controls(scratch)
    else:
        folder = scratch / f"batch-{args.size}"
        previous.verify(folder.is_dir() and folder.resolve() == folder, "fixture folder must be local")
        if args.action == "geo-worker":
            result = geo_worker(folder, args.engine == "duckdb", args.warm)
        else:
            result = p0_02.worker(args.engine, folder, False, args.size == 500_000)
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
