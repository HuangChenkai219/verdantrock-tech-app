"""OSS-P0-02. Reuse OSS-P0-01 workers and exactly the same fixture oracles."""
from __future__ import annotations

import argparse
import json
from pathlib import Path, PureWindowsPath
import shutil
from statistics import mean, median
import subprocess
import sys
import time

import benchmark as p0
from fixtures import PAGES, REJECTIONS, URL


OLD_DIR = p0.ROOT / ".pytest-tmp" / "oss-p0-01-22d9494e"
OLD_EVIDENCE = p0.ROOT / "docs/acceptance/oss/evidence/oss_p0_01/OSS-P0-01_BENCHMARK_RESULTS.json"
OLD_DIGEST = "4fbda9437be29434207291d30430060a238e9cf37e0eb47b4f7b6b306cfcc05a"
GEO_DIGEST = "55956749f854d7b2b499accc2c8db1880c17b89fe0059e3eb837b2bfee3984c1"
IMPORTANT = {"business", "product", "table", "bilingual", "short"}


def checked_scratch(value):
    path = PureWindowsPath(value)
    if (".." in path.parts or str(path).startswith("\\") or
            (path.drive and not path.is_absolute()) or ":" in str(path)[2:]):
        raise ValueError("expected local task-owned path")
    actual = Path(value).absolute()
    p0.verify(actual.parent == p0.ROOT / ".pytest-tmp" and actual.name.startswith("oss-p0-02-")
              and actual.is_dir() and actual.resolve() == actual and not actual.is_junction(),
              "expected existing OSS-P0-02 scratch directory")
    return actual


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def prepare(scratch, size):
    work = scratch / f"batch-{size}"
    work.mkdir(exist_ok=True)
    p0.verify(work.resolve() == work, "batch directory must be local")
    p0.GROUPS = size // 5
    if size == 100_000:
        historic = json.loads(OLD_EVIDENCE.read_bytes())["input_files"]
        for item in historic:
            src = OLD_DIR / item["name"]
            target = work / item["name"]
            p0.verify(src.is_file() and p0.digest(src) == item["sha256"], "historical input unavailable or changed")
            if not target.exists():
                shutil.copyfile(src, target)
            p0.verify(p0.digest(target) == item["sha256"], "staged bytes must match OSS-P0-01")
    elif not (work / "observation.parquet").exists():
        p0.prepare(work)
    (work / "empty-extensions").mkdir(exist_ok=True)
    p0.verify(not any((work / "empty-extensions").iterdir()), "extension directory unexpectedly populated")
    denied = work / "not-allowlisted.csv"
    if not denied.exists():
        denied.write_bytes(b"probe\nblocked\n")
    return work


def worker(engine, folder, warm, large):
    if large and engine.startswith("duck"):
        open_duckdb = p0.open_duckdb

        def open_large_batch(path):
            import duckdb

            connect = duckdb.connect

            def bounded_connect(database, *, config):
                return connect(database, config=dict(config, memory_limit="384MB"))

            duckdb.connect = bounded_connect
            try:
                return open_duckdb(path)
            finally:
                duckdb.connect = connect

        p0.open_duckdb = open_large_batch
    raw = p0.worker(engine, folder, warm)
    if engine == "trafilatura":
        from trafilatura import __version__, extract, extract_metadata

        p0.verify(__version__ == "2.4.0", "wrong Trafilatura version")
        titles = []
        for case in PAGES:
            try:
                metadata = extract_metadata(case.html, default_url=URL)
                title = getattr(metadata, "title", None)
                titles.append(dict(case=case.name, observed=title, expected=case.title, match=title == case.title))
            except Exception as exc:
                titles.append(dict(case=case.name, error=type(exc).__name__))
        rejected = []
        # All rejected/empty raw inputs stay at the existing byte gate. Partial HTML may reach body extraction.
        for name, body, codec, expected, issue in REJECTIONS:
            item = dict(case=name, existing_status=expected, existing_issue=issue, routed=expected == "partial")
            if item["routed"]:
                try:
                    item["candidate_has_text"] = bool(extract(body.decode(codec or "utf-8"), url=URL,
                                                               include_comments=False, include_tables=True))
                except Exception as exc:
                    item["error"] = type(exc).__name__
            rejected.append(item)
        raw["isolated_title_diagnostic"] = titles
        raw["existing_gate_routing"] = rejected
    p0.verify(not raw["forbidden_audit_events"], "unexpected attempted egress")
    return raw


def run_engine(python, scratch, engine, size):
    runs, iterations = [], []
    data = None
    for index in range(4):
        warm = index == 3
        start = time.perf_counter()
        proc = subprocess.run(
            [str(python), "-B", "-X", "utf8", str(Path(__file__).resolve()), str(scratch),
             "worker", "--size", str(size), "--engine", engine, *(["--warm"] if warm else [])],
            cwd=scratch, capture_output=True, encoding="utf-8", timeout=100,
        )
        elapsed = time.perf_counter() - start
        if proc.returncode:
            raise RuntimeError(f"{engine} exited {proc.returncode}: {proc.stderr[-3200:]}")
        value = json.loads(proc.stdout)
        report_data = value.pop("data")
        p0.verify(data is None or data == report_data, f"{engine} output changed between processes")
        data = report_data
        values = value.pop("iterations")
        p0.verify(all(m["output_sha256"] == p0.sha(data) for m in values), f"{engine} output changed within process")
        temperature = "warm" if warm else "cold"
        iterations.extend(dict(m, temperature=temperature) for m in values)
        runs.append(dict(value, temperature=temperature, startup_to_exit_seconds=elapsed))
    fields = ("wall_seconds", "cpu_seconds", "io_read_bytes", "io_write_bytes")
    summary = {}
    for temperature in ("cold", "warm"):
        selected = [item for item in iterations if item["temperature"] == temperature]
        summary[temperature] = {key: median(item[key] for item in selected) for key in fields}
    summary["peak_rss_bytes"] = max(item["process_peak_rss_bytes"] for item in iterations)
    summary["cold_startup_to_exit_seconds"] = median(p["startup_to_exit_seconds"] for p in runs if p["temperature"]=="cold")
    return dict(data=data, summary=summary, processes=runs, iterations=iterations)


def html_result(results):
    baseline, candidate = results["html"]["data"], results["trafilatura"]["data"]
    pairs = zip(baseline["cases"], candidate["cases"], strict=True)
    p0.verify(all([a["case"], a["raw_sha256"]] == [b["case"], b["raw_sha256"]] for a,b in pairs),
              "HTML fixtures or evidence digests differ")
    precision_recall = ("precision", "recall", "f1")
    macros = {
        metric: {key: mean(row[metric][key] or 0 for row in cases) for key in precision_recall}
        for metric, cases in (
            ("legacy", baseline["cases"]), ("offline", baseline["cases"]), ("body", candidate["cases"])
        )
    }
    checks = dict(
        f1=macros["body"]["f1"] >= 0.826,
        macro_recall=macros["body"]["recall"] >= 0.98,
        critical_recall=all(case["body"]["recall"] >= 0.98 for case in candidate["cases"] if case["case"] in IMPORTANT),
        table_content=next(case["body"]["recall"] for case in candidate["cases"] if case["case"]=="table") == 1,
        no_exception=all(not x.get("error") for proc in results["trafilatura"]["processes"]
                         for x in proc["existing_gate_routing"]),
        repeatable=True,
    )
    return {"macros": macros, "thresholds": checks, "adoption_quality_pass": all(checks.values()),
            "real_business_quality": "NOT RUN"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch")
    parser.add_argument("action", choices=["prepare", "worker", "html", "data"])
    parser.add_argument("--size", type=int, choices=[100_000,500_000], default=100_000)
    parser.add_argument("--engine")
    parser.add_argument("--warm", action="store_true")
    args = parser.parse_args()
    scratch = checked_scratch(args.scratch)
    work = scratch / f"batch-{args.size}"
    if args.action == "prepare":
        prepare(scratch,args.size)
        return
    if args.action == "worker":
        print(json.dumps(worker(args.engine, work, args.warm, args.size == 500_000), ensure_ascii=False))
        return
    project = p0.ROOT / ".venv/Scripts/python.exe"
    envs = {name: scratch / name / "Scripts/python.exe" for name in ("duckdb", "reference", "trafilatura")}
    if args.action == "html":
        matrix = [("html","html",project), ("trafilatura","trafilatura",envs["trafilatura"])]
    else:
        matrix = []
        for fmt in ["csv", "parquet", "geo"] if args.size == 100_000 else ["parquet"]:
            matrix.extend([(f"arrow-{fmt}",f"arrow-{fmt}",envs["reference"]),
                           (f"duck156-{fmt}",f"duck-{fmt}",envs["reference"]),
                           (f"duck201-{fmt}",f"duck-{fmt}",envs["duckdb"])])
            if fmt == "geo":
                matrix.append(("locator-geo","locator-geo",project))
    result, errors = {}, {}
    for label, engine, python in matrix:
        try:
            result[label] = run_engine(python,scratch,engine,args.size)
            print(f"{label}: PASS execution", flush=True)
        except (ValueError, RuntimeError, OSError, subprocess.SubprocessError) as exc:
            errors[label] = str(exc)
            print(f"{label}: {type(exc).__name__}: {str(exc).splitlines()[-1]}", flush=True)
        save(scratch / f"{args.action}-{args.size}.json",dict(results=result,errors=errors))
    outcome = {}
    if args.action == "html" and not errors:
        outcome = html_result(result)
    elif args.action == "data":
        p0.GROUPS = args.size//5
        outcome = dict(count_oracle=p0.oracle(), samples=args.size,
                       duckdb_memory_config="128MB" if args.size == 100_000 else "384MB",
                       zero_spill=True, max_seconds=100,
                       inputs=[dict(name=p.name,bytes=p.stat().st_size,sha256=p0.digest(p))
                               for p in sorted(work.iterdir()) if p.is_file()])
        outcome["checks"] = {}
        for label, record in result.items():
            group = label.split("-")[-1]
            data = record["data"]
            if group == "geo":
                ok = data == dict(rows=250,data_sha256=GEO_DIGEST)
            else:
                known = OLD_DIGEST if args.size == 100_000 else result.get("arrow-parquet",{}).get("data",{}).get("data_sha256")
                ok = data["counts"] == outcome["count_oracle"] and data["data_sha256"] == known
            outcome["checks"][label] = ok
    save(scratch / f"{args.action}-{args.size}.json",dict(results=result,errors=errors,outcome=outcome))
    return int(bool(errors) or any(not x for x in outcome.get("checks", {}).values()))


if __name__ == "__main__":
    raise SystemExit(main())
