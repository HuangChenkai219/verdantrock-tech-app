"""Supplement P0-03 with two query scopes on one 10,000-row synthetic asset."""
import argparse
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

import benchmark as baseline
from p0_03 import save, scratch_path


ROOT = baseline.ROOT
ROW_COUNT = 10_000
QUERY_WINDOWS = {
    "sparse": (103.76, 1.25, 103.77, 1.26),
    "wide": (103.76, 1.25, 103.80, 1.30),
}
LIMITS = dict(max_bytes=2_097_152, max_records=1000, max_scanned=10_000,
              max_decoded_bytes=128 * 1024 * 1024)


def require(condition, message):
    baseline.verify(condition, message)


def generated_rows():
    for i in range(ROW_COUNT):
        group, position = divmod(i, 20)
        x = 103.90
        if position < 2:
            x = 103.76 if group % 20 == 0 else 103.78
        color = (None, "", "UNKNOWN", "合成站点")[group % 4]
        yield dict(id=f"{group:05d}:{0 if position < 2 else position:02d}",
                   bbox=dict(xmin=x, ymin=1.25, xmax=x, ymax=1.25),
                   names=None if group % 8 == 0 else dict(primary=color))


def exact_staging(rows):
    """Isolated exact key dedup and fixture join, downstream of either engine."""
    keys = dict.fromkeys(row["id"] for row in rows)
    directory = {f"{group:05d}:00": group for group in range(0, 500, 3)}
    linked = [(key, directory[key]) for key in keys if key in directory]
    return dict(unique=len(keys), joined=len(linked), linked_sha256=baseline.sha(linked))


def oracle(window):
    w, s, e, n = window
    rows = [row for row in generated_rows()
            if w <= row["bbox"]["xmin"] <= e and s <= row["bbox"]["ymin"] <= n]
    return dict(rows=len(rows), sha256=baseline.sha(rows), staging=exact_staging(rows))


def prepare(scratch):
    baseline.install_guard()
    import pyarrow as pa
    import pyarrow.parquet as pq
    schema = pa.schema([
        ("id", pa.string()),
        ("bbox", pa.struct([(k, pa.float64()) for k in ("xmin", "ymin", "xmax", "ymax")])),
        ("names", pa.struct([("primary", pa.string())])),
    ])
    table = pa.Table.from_pylist(list(generated_rows()), schema=schema)
    asset = scratch / "synthetic.parquet"
    with asset.open("xb") as stream:
        pq.write_table(table, stream, row_group_size=20, compression="snappy")
    info = {
        "format": str(schema), "rows": table.num_rows, "row_group_rows": 20,
        "bytes": asset.stat().st_size, "sha256": baseline.digest(asset),
        "oracle": {key: oracle(win) for key, win in QUERY_WINDOWS.items()},
        "pyarrow_version": pa.__version__,
    }
    require(info["bytes"] <= LIMITS["max_bytes"], "fixture changed asset budget")
    require(not baseline.ATTEMPTS, "unexpected I/O during preparation")
    save(scratch / "inputs.json", info)


def worker(scratch, engine, warm):
    start = time.perf_counter()
    baseline.install_guard()
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.append(str(ROOT / ".venv/Lib/site-packages"))
    from verdantrock_leads.multi_source.overture_controlled.duckdb_local import select_experimental_records
    from verdantrock_leads.multi_source.overture_controlled.local_locator import LocatorError, VerifiedRegionalParquet

    path = scratch / "synthetic.parquet"
    info = json.loads((scratch / "inputs.json").read_bytes())
    assert path.resolve() == path and not path.is_symlink()
    asset = VerifiedRegionalParquet(
        asset_id="synthetic-10000", release="2026-09-23.1", byte_size=info["bytes"],
        sha256=info["sha256"], country_code="SG", region_bbox=(103.7, 1.2, 104, 1.4),
        official_url=("https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/"
                      "theme=places/type=place/part-synthetic-only.parquet"),
        synthetic=True,
    )
    setup = time.perf_counter() - start
    measure = []
    candidate = engine == "duckdb"
    for index in range(4 if warm else 1):
        for scope, window in QUERY_WINDOWS.items():
            before = baseline.counters()
            begin, cpu_begin = time.perf_counter(), time.process_time()
            result = select_experimental_records(asset, path.read_bytes(), use_duckdb=candidate,
                                                 bbox=window, **LIMITS)
            result_info = dict(rows=len(result.records), sha256=baseline.sha(result.records),
                               staging=exact_staging(result.records))
            elapsed, cpu = time.perf_counter() - begin, time.process_time() - cpu_begin
            after = baseline.counters()
            require(result.engine == engine and result.fallback_reason is None,
                    f"unexpected engine or fallback {result.engine} {result.fallback_reason}")
            require(result_info == info["oracle"][scope], f"normalized data mismatch for {scope}")
            if not warm or index:
                measure.append(dict(scope=scope, result=result_info, wall_seconds=elapsed,
                                    cpu_seconds=cpu, peak_rss_bytes=after["peak_rss_bytes"],
                                    read_bytes=after["io_read_bytes"] - before["io_read_bytes"],
                                    write_bytes=after["io_write_bytes"] - before["io_write_bytes"]))
    errors = {}
    # Verify that the denser workload still observes the old Locator limits on this asset.
    cases = {
        "changed_asset": (asset.model_copy(update={"sha256": "0" * 64}), QUERY_WINDOWS["wide"], LIMITS),
        "scan_budget": (asset, QUERY_WINDOWS["wide"], {**LIMITS, "max_scanned": 9_999}),
        "record_budget": (asset, QUERY_WINDOWS["wide"], {**LIMITS, "max_records": 999}),
    }
    raw = path.read_bytes()
    for key, (manifest, window, limits) in cases.items():
        try:
            select_experimental_records(manifest, raw, use_duckdb=candidate, bbox=window, **limits)
        except LocatorError as error:
            errors[key] = str(error)
        else:
            raise AssertionError(f"Locator admitted {key}")
    require(errors == {"changed_asset": "asset_changed", "scan_budget": "scan_limit",
                       "record_budget": "record_limit"}, f"Locator rejection difference {errors}")
    require(not baseline.ATTEMPTS, f"unexpected I/O {baseline.ATTEMPTS}")
    return dict(setup_seconds=setup, measurements=measure, rejected=errors,
                blocked_external_io=baseline.ATTEMPTS, python=sys.version,
                duckdb=sys.modules["duckdb"].__version__ if candidate else None,
                pyarrow=sys.modules["pyarrow"].__version__)


def run(scratch):
    runs = {"arrow": [], "duckdb": []}
    for warm in (False, True):
        for trial in range(3):
            order = ("arrow", "duckdb") if trial % 2 == 0 else ("duckdb", "arrow")
            for engine in order:
                test_runner = ("import runpy,sys; from pathlib import Path; "
                               "p=sys.argv.pop(1); sys.path.insert(0,str(Path(p).parent)); "
                               "runpy.run_path(p,run_name='__main__')")
                cmd = [sys.executable, "-I", "-B", "-X", "utf8", "-c", test_runner,
                       str(Path(__file__).resolve()), str(scratch), "worker", "--engine", engine]
                if warm:
                    cmd.append("--warm")
                env = dict(os.environ, TEMP=str(scratch), TMP=str(scratch))
                begin = time.perf_counter()
                try:
                    process = subprocess.run(cmd, cwd=scratch, env=env, capture_output=True,
                                             text=True, encoding="utf-8", timeout=90)
                    elapsed = time.perf_counter() - begin
                    require(process.returncode == 0, process.stderr.replace(str(ROOT), "<workspace>"))
                    data = json.loads(process.stdout)
                except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as exc:
                    save(scratch / "failure.json", dict(engine=engine, warm=warm, trial=trial,
                                                        error=str(exc).replace(str(ROOT), "<workspace>"),
                                                        completed=runs))
                    raise
                runs[engine].append(dict(data, warm=warm, process_seconds=elapsed))
    summary = {}
    for engine, processes in runs.items():
        summary[engine] = {}
        for warm in (False, True):
            group = [process for process in processes if process["warm"] == warm]
            table = {}
            for scope in QUERY_WINDOWS:
                items = [x for p in group for x in p["measurements"] if x["scope"] == scope]
                walls = sorted(x["wall_seconds"] for x in items)
                table[scope] = {
                    "samples": len(walls), "wall_median_seconds": median(walls),
                    "wall_p95_seconds": walls[math.ceil(.95 * len(walls))-1],
                    "cpu_median_seconds": median(x["cpu_seconds"] for x in items),
                    "peak_rss_bytes": max(x["peak_rss_bytes"] for x in items),
                    "read_median_bytes": median(x["read_bytes"] for x in items),
                    "write_median_bytes": median(x["write_bytes"] for x in items),
                }
            table["setup_median_seconds"] = median(x["setup_seconds"] for x in group)
            table["process_median_seconds"] = median(x["process_seconds"] for x in group)
            summary[engine]["hot" if warm else "cold"] = table
    save(scratch / "benchmark.json", dict(
        synthetic_only=True, process_cache="OS cache not flushed; first pass per hot process discarded",
        io_policy="Existing locked native connection and Python audit. Windows process logical I/O.",
        fixture=json.loads((scratch / "inputs.json").read_bytes()), limits=LIMITS, windows=QUERY_WINDOWS,
        runs=runs, summary=summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch")
    parser.add_argument("action", choices=("prepare", "run", "worker"))
    parser.add_argument("--engine", choices=("arrow", "duckdb"))
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    scratch = scratch_path(args.scratch)
    if args.action == "prepare":
        prepare(scratch)
    elif args.action == "run":
        run(scratch)
    else:
        print(json.dumps(worker(scratch, args.engine, args.warm)))
