"""OSS-P0-01 Windows-only synthetic comparisons. Run as a script, not on business data."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import ctypes as ct
from ctypes import wintypes as wt
from hashlib import file_digest, sha256
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
from statistics import median
import subprocess
import sys
import time
import unicodedata

from fixtures import DIRECTORY_TYPES, EMAIL, NULL_MARKER, OBSERVATION_TYPES, PAGES, PHONE, REJECTIONS, URL
from fixtures import directory, observations

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / ".pytest-tmp" / "oss-01-2" / "scaled.parquet"
HISTORY_SHA = "6fa66f1f9be1e19ba7192871b6b3a5c59a01575e3729cfdc050e36718458de79"
HISTORY_BBOX = (103.7, 1.2, 103.9, 1.5)
GEO_COLUMNS = ["id", "names", "bbox"]
GROUPS = 20_000
ATTEMPTS = []
LOCAL_PROBES = []


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def verify(condition, label):
    if not condition:
        raise RuntimeError(label)


def workdir(value):
    text = str(value)
    name = PureWindowsPath(text)
    verify(
        not any(part == ".." for part in name.parts) and ":" not in text[2:]
        and "://" not in text and not text.startswith(("\\", "/"))
        and (not name.drive or name.is_absolute()),
        "workdir must be a local Windows path",
    )
    directory_path = Path(value).absolute()
    parent = ROOT / ".pytest-tmp"
    verify(
        directory_path.parent == parent and directory_path.name.startswith("oss-p0-01-")
        and directory_path.is_dir() and directory_path.resolve() == directory_path
        and not directory_path.is_junction() and not parent.is_junction(),
        "workdir must be an existing direct OSS-P0-01 scratch directory",
    )
    return directory_path


def install_guard():
    def reject_io(event, _args):
        if event == "socket.gethostname":
            return  # Local OS query used by platform.machine; does not resolve a name.
        if event.startswith("socket.") or event in {"sqlite3.connect", "subprocess.Popen", "os.startfile"}:
            if event == "socket.__new__":
                caller = sys._getframe(1).f_back
                if caller and caller.f_code.co_name == "_has_ipv6" and (
                        caller.f_globals.get("__name__") == "urllib3.util.connection"):
                    LOCAL_PROBES.append("urllib3 IPv6 loopback capability probe blocked before socket creation")
                    raise RuntimeError("offline_guard: IPv6 probe blocked")
            ATTEMPTS.append(event)
            raise RuntimeError(f"offline_guard: {event}")

    sys.addaudithook(reject_io)


class IoCounters(ct.Structure):
    _fields_ = [
        (name, ct.c_ulonglong) for name in
        ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")
    ]


class MemoryCounters(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("faults", wt.DWORD)] + [
        (name, ct.c_size_t) for name in (
            "peak_rss", "rss", "peak_paged_pool", "paged_pool",
            "peak_nonpaged_pool", "nonpaged_pool", "page_file", "peak_page_file",
        )
    ]


def counters():
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wt.HANDLE
    handle = kernel.GetCurrentProcess()
    io = IoCounters()
    ram = MemoryCounters()
    ram.size = ct.sizeof(ram)
    kernel.GetProcessIoCounters.argtypes = (wt.HANDLE, ct.POINTER(IoCounters))
    kernel.K32GetProcessMemoryInfo.argtypes = (wt.HANDLE, ct.POINTER(MemoryCounters), wt.DWORD)
    verify(kernel.GetProcessIoCounters(handle, ct.byref(io)), "GetProcessIoCounters failed")
    verify(kernel.K32GetProcessMemoryInfo(handle, ct.byref(ram), ram.size), "GetProcessMemoryInfo failed")
    return {"peak_rss_bytes": ram.peak_rss, "io_read_bytes": io.read_bytes, "io_write_bytes": io.write_bytes}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":")).encode()


def sha(value):
    return sha256(canonical(value)).hexdigest()


def words(value):
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return Counter(re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", normalized))


def score(expected_text, found_text):
    expected, found = words(expected_text), words(found_text)
    overlap = sum((expected & found).values())
    return {"truth_tokens": expected.total(), "output_tokens": found.total(), "matched_tokens": overlap,
            "precision": overlap / found.total() if found else None,
            "recall": overlap / expected.total(),
            "f1": 2 * overlap / (expected.total() + found.total())}


def eval_html():
    from verdantrock_leads.enrichment.contacts import extract_contacts
    from verdantrock_leads.enrichment.extractor import parse_page
    from verdantrock_leads.enrichment.offline_html import parse_offline_html

    results = []
    for case in PAGES:
        raw = case.html.encode("utf-8")
        raw_hash = sha256(raw).hexdigest()
        legacy = parse_page(URL, case.html)
        offline = parse_offline_html(URL, raw, country="SG", page_id=case.name)
        verify(legacy.title == offline.page.title == case.title, f"{case.name}: title")
        verify(offline.status == "parsed", f"{case.name}: offline parse status")
        verify(bool(offline.observations), f"{case.name}: evidence required")
        for record in offline.observations:
            verify((record.source_url, record.page_id, record.content_sha256) == (URL, case.name, raw_hash)
                   and record.locator, f"{case.name}: evidence binding")
        contacts = extract_contacts(legacy, "northstar.example.invalid", "SG")
        if case.name == "business":
            verify(contacts["email"] == [EMAIL] and contacts["phone"] == [PHONE], "legacy contacts")
            expected_contacts = {("email", EMAIL), ("phone", PHONE)}
            observed_contacts = {(obs.field, obs.value) for obs in offline.observations}
            verify(expected_contacts <= observed_contacts and len(offline.page.organizations) == 1, "offline contacts")
            verify(len(legacy.organizations) == 1 and legacy.links == [URL.rsplit("/", 1)[0] + "/contact"],
                   "legacy organization and link")
        if case.name == "static_dynamic":
            verify("Invented capacity" not in offline.page.text, "script must remain inert")
        results.append(dict(case=case.name, raw_sha256=raw_hash, status=offline.status,
                            legacy=score(case.body_truth, legacy.text),
                            offline=score(case.body_truth, offline.page.text),
                            title_match=True, locator_count=len(offline.observations),
                            structured_records=len(offline.page.organizations),
                            corporate_contacts=len(contacts["email"]) + len(contacts["phone"])))
    rejected = []
    for name, raw, codec, status, issue in REJECTIONS:
        result = parse_offline_html(URL, raw, country="SG", page_id=name, encoding=codec)
        verify(result.status == status and issue in result.issues, f"{name}: rejection changed")
        rejected.append(dict(case=name, status=result.status, issues=result.issues))
    return {"cases": results, "rejections": rejected}


def eval_trafilatura():
    from trafilatura import extract

    return {"cases": [dict(case=case.name, raw_sha256=sha256(case.html.encode("utf-8")).hexdigest(),
                           body=score(case.body_truth, extract(case.html, url=URL,
                                                               include_comments=False,
                                                               include_tables=True) or ""))
                      for case in PAGES]}


def arrow_schema(types):
    import pyarrow as pa

    mapping = {"int64": pa.int64(), "string": pa.string(), "timestamp[us]": pa.timestamp("us")}
    return {key: mapping[value] for key, value in types.items()}


def arrow_read(path, types):
    import pyarrow.csv as csv_arrow
    import pyarrow.parquet as parquet

    if path.suffix == ".parquet":
        return parquet.read_table(path, columns=list(types), use_threads=False, pre_buffer=False)
    return csv_arrow.read_csv(
        path, read_options=csv_arrow.ReadOptions(use_threads=False),
        convert_options=csv_arrow.ConvertOptions(
            column_types=arrow_schema(types), include_columns=list(types),
            null_values=[NULL_MARKER], strings_can_be_null=True, quoted_strings_can_be_null=False,
        ),
    )


def prepare(work):
    import pyarrow.parquet as parquet

    available_history = HISTORY.is_file()
    if available_history:
        verify(digest(HISTORY) == HISTORY_SHA, "historical input differs from pinned digest")
        with (work / "history.parquet").open("xb") as stream, HISTORY.open("rb") as source:
            shutil.copyfileobj(source, stream)
    for name, columns, rows in (
        ("observation", OBSERVATION_TYPES, observations(GROUPS)),
        ("directory", DIRECTORY_TYPES, directory(GROUPS)),
    ):
        csv_path = work / f"{name}.csv"
        with csv_path.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(columns))
            writer.writeheader()
            writer.writerows({key: NULL_MARKER if value is None else value for key, value in row.items()} for row in rows)
        with (work / f"{name}.parquet").open("xb") as stream:
            parquet.write_table(arrow_read(csv_path, columns), stream, row_group_size=5000)
    return available_history


def key(row):
    return row["country"], row["authority"], row["registration_id"]


def summarize(rows, stats):
    null_counts = {field: sum(row[field] is None for row in rows) for field in OBSERVATION_TYPES}
    examples = {"entity-000000", "entity-000001", "entity-000003", "entity-000004", "entity-000006",
                "entity-000058"}
    sentinels = {
        row["entity_id"]: {key: str(value) if key == "observed_at" else value for key, value in row.items()}
        for row in rows if row["entity_id"] in examples
    }
    return {"data_sha256": sha(rows), "counts": stats, "nulls": null_counts,
            "empty_production": sum(row["production"] == "" for row in rows),
            "unknown_production": sum(row["production"] == "UNKNOWN" for row in rows),
            "synthetic_sentinels": sentinels}


def arrow_batch(work, extension):
    import pyarrow as pa
    import pyarrow.compute as pc

    table = arrow_read(work / f"observation.{extension}", OBSERVATION_TYPES)
    reference = arrow_read(work / f"directory.{extension}", DIRECTORY_TYPES)
    eligible = table.filter(pc.and_(
        pc.is_in(table["country"], value_set=pa.array(["SG", "MY"])),
        pc.equal(table["received_state"], "active"),
    ))
    lookup = {key(row): row["directory_ref"] for row in reference.to_pylist()}
    selected = {}
    distinct_obs = set()
    for row in eligible.to_pylist():
        distinct_obs.add(row["observation_id"])
        # The comparison scope is exact registry identifier; missing identifiers keep distinct entity IDs.
        registration = row["registration_id"]
        identity = (*key(row), None if registration is not None else row["entity_id"])
        old = selected.get(identity)
        if old is None or (row["observed_at"], row["ordinal"]) > (old["observed_at"], old["ordinal"]):
            selected[identity] = row
    rows = sorted(selected.values(), key=lambda row: row["entity_id"])
    for row in rows:
        row["directory_ref"] = lookup.get(key(row))
    return summarize(rows, dict(input=table.num_rows, eligible=eligible.num_rows, winners=len(rows),
                                joined=sum(row["directory_ref"] is not None for row in rows),
                                observation_copies=eligible.num_rows-len(distinct_obs)))


def open_duckdb(work):
    import duckdb

    con = duckdb.connect(":memory:", config={
        "threads": 1, "memory_limit": "128MB", "max_temp_directory_size": "0B",
        "autoload_known_extensions": False, "autoinstall_known_extensions": False,
        "allow_unsigned_extensions": False,
        "extension_directory": str(work / "empty-extensions"),
    })
    loaded = {row[0] for row in con.execute("SELECT extension_name FROM duckdb_extensions() WHERE loaded").fetchall()}
    verify(not loaded & {"spatial", "httpfs", "azure", "aws"}, "forbidden DuckDB extension loaded")
    files = [work / (stem + suffix) for stem in ("observation", "directory") for suffix in (".csv", ".parquet")]
    if (work / "history.parquet").is_file():
        files.append(work / "history.parquet")
    for path in files:
        verify(path.is_file() and not path.is_symlink() and path.resolve() == path, "untrusted test input path")
    literals = ", ".join("'" + path.as_posix().replace("'", "''") + "'" for path in files)
    con.execute(f"SET allowed_paths = [{literals}]")
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")
    flags = dict(con.execute(
        "SELECT name, value FROM duckdb_settings() WHERE name IN "
        "('autoload_known_extensions', 'autoinstall_known_extensions', 'enable_external_access', 'lock_configuration', 'allow_unsigned_extensions')"
    ).fetchall())
    verify(flags == dict(autoload_known_extensions="false", autoinstall_known_extensions="false",
                         enable_external_access="false", lock_configuration="true",
                         allow_unsigned_extensions="false"), "DuckDB configuration")
    try:
        con.execute("SELECT * FROM read_csv(?)", [str(work / "not-allowlisted.csv")])
    except duckdb.PermissionException:
        pass
    else:
        raise RuntimeError("DuckDB allowed a file outside the scope")
    return con


def duck_relation(extension, types):
    if extension == "parquet":
        return "read_parquet(?)"
    columns = ", ".join(f"'{name}': 'VARCHAR'" for name in types)
    marker = NULL_MARKER.replace("'", "''")
    return f"read_csv(?, columns={{{columns}}}, header=true, nullstr='{marker}', parallel=false)"


def duck_batch(con, work, extension):
    obs = str(work / f"observation.{extension}")
    reference = str(work / f"directory.{extension}")
    source = duck_relation(extension, OBSERVATION_TYPES)
    directory_sql = duck_relation(extension, DIRECTORY_TYPES)
    projected = ", ".join(
        f'CAST("{field}" AS {dict(int64="BIGINT", string="VARCHAR").get(typ, "TIMESTAMP")}) AS "{field}"'
        for field, typ in OBSERVATION_TYPES.items()
    )
    cte = f"""WITH staged AS (SELECT {projected} FROM {source}),
       eligible AS (SELECT * FROM staged WHERE country IN ('SG', 'MY') AND received_state = 'active')"""
    cursor = con.execute(cte + f""",
        chosen AS (
          SELECT * FROM eligible QUALIFY row_number() OVER (
            PARTITION BY country, authority, registration_id, CASE WHEN registration_id IS NULL THEN entity_id END
            ORDER BY observed_at DESC, ordinal DESC
          ) = 1
        )
        SELECT chosen.*, ref.directory_ref FROM chosen
        LEFT JOIN {directory_sql} AS ref USING (country, authority, registration_id)
        ORDER BY chosen.entity_id""", [obs, reference])
    fields = [column[0] for column in cursor.description]
    rows = [dict(zip(fields, row, strict=True)) for row in cursor.fetchall()]
    total, eligible, distinct_obs = con.execute(cte + """
      SELECT (SELECT count(*) FROM staged), count(*), count(DISTINCT observation_id) FROM eligible
    """, [obs]).fetchone()
    return summarize(rows, dict(input=total, eligible=eligible, winners=len(rows),
                                joined=sum(row["directory_ref"] is not None for row in rows),
                                observation_copies=eligible-distinct_obs))


def geo_arrow(path):
    import pyarrow.dataset as ds
    import pyarrow.compute as pc

    west, south, east, north = HISTORY_BBOX
    predicate = ((pc.field("bbox", "xmin") <= east) & (pc.field("bbox", "xmax") >= west)
                 & (pc.field("bbox", "ymin") <= north) & (pc.field("bbox", "ymax") >= south))
    scanner = ds.dataset(path, format="parquet").scanner(
        columns=GEO_COLUMNS, filter=predicate, use_threads=False, batch_size=64,
        batch_readahead=0, fragment_readahead=0,
    )
    return [row for batch in scanner.to_batches() for row in batch.to_pylist()]


def geo_locator(path):
    from verdantrock_leads.multi_source.overture_controlled.local_locator import (
        VerifiedRegionalParquet, select_local_records,
    )

    raw = path.read_bytes()
    asset = VerifiedRegionalParquet(
        asset_id="oss-p0-01-historical-synthetic", release="2026-09-23.1",
        official_url=("https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/"
                      "theme=places/type=place/part-oss-synthetic.parquet"),
        sha256=HISTORY_SHA, byte_size=len(raw), country_code="SG",
        region_bbox=(-180, -90, 180, 90), synthetic=True,
    )
    return select_local_records(asset, raw, bbox=HISTORY_BBOX, max_records=1000, max_scanned=10000,
                                max_decoded_bytes=128 * 1024 * 1024)["records"]


def geo_duck(con, path):
    west, south, east, north = HISTORY_BBOX
    result = con.execute(
        """SELECT id, names, bbox FROM read_parquet(?, file_row_number=true)
        WHERE bbox.xmin<=? AND bbox.xmax>=? AND bbox.ymin<=? AND bbox.ymax>=?
        ORDER BY file_row_number""", [str(path), east, west, north, south],
    ).fetchall()
    return [dict(zip(GEO_COLUMNS, row, strict=True)) for row in result]


def worker(engine, work, warm):
    install_guard()
    sys.path.insert(0, str(ROOT / "src"))
    before = counters()
    start = time.perf_counter()
    con = None
    if engine.startswith("duck"):
        con = open_duckdb(work)
    elif engine == "locator-geo":
        from verdantrock_leads.multi_source.overture_controlled import local_locator
    elif engine == "arrow-geo":
        import pyarrow.dataset
    elif engine.startswith("arrow"):
        import pyarrow.csv
        import pyarrow.parquet
    elif engine == "trafilatura":
        import trafilatura
    else:
        from verdantrock_leads.enrichment import offline_html
    initialization = time.perf_counter() - start
    mode, _, format_name = engine.partition("-")
    path = work / "history.parquet"
    iterations = []
    data = None
    for index in range(4 if warm else 1):
        io_start, cpu_start, clock = counters(), time.process_time(), time.perf_counter()
        if format_name == "geo":
            data_rows = geo_duck(con, path) if con else (geo_locator(path) if mode == "locator" else geo_arrow(path))
            data = dict(rows=len(data_rows), data_sha256=sha(data_rows))
        elif engine == "html":
            data = eval_html()
        elif engine == "trafilatura":
            data = eval_trafilatura()
        else:
            data = duck_batch(con, work, format_name) if con else arrow_batch(work, format_name)
        wall, cpu = time.perf_counter() - clock, time.process_time() - cpu_start
        after = counters()
        if not warm or index:
            iterations.append(dict(wall_seconds=wall, cpu_seconds=cpu,
                                   process_peak_rss_bytes=after["peak_rss_bytes"],
                                   io_read_bytes=after["io_read_bytes"]-io_start["io_read_bytes"],
                                   io_write_bytes=after["io_write_bytes"]-io_start["io_write_bytes"],
                                   output_sha256=sha(data)))
    if con:
        con.close()
    verify(not ATTEMPTS, f"Python network, child or SQLite attempt: {ATTEMPTS}")
    return dict(iterations=iterations, init_seconds=initialization, process_io_delta={
        name: counters()[name]-before[name] for name in ("io_read_bytes", "io_write_bytes")
    }, data=data, forbidden_audit_events=ATTEMPTS, denied_local_probes=LOCAL_PROBES, python=sys.version)


def run_engine(python, work, engine):
    iterations = []
    processes = []
    data = None
    for run in range(4):
        is_warm = run == 3
        start = time.perf_counter()
        proc = subprocess.run(
            [str(python), "-B", "-X", "utf8", str(Path(__file__).resolve()), str(work),
             "--worker", engine, *(["--warm"] if is_warm else [])],
            cwd=work, capture_output=True, encoding="utf-8", timeout=100,
        )
        if proc.returncode:
            raise RuntimeError(f"{engine} exited {proc.returncode}: {proc.stderr[-4000:]}")
        end = time.perf_counter()
        report = json.loads(proc.stdout)
        if data is not None:
            verify(data == report["data"], f"{engine}: inconsistent run")
        data = report["data"]
        verify(all(step["output_sha256"] == sha(data) for step in report["iterations"]),
               f"{engine}: inconsistent warm or cold output")
        temperatures = {"temperature": "warm" if is_warm else "cold"}
        iterations.extend(dict(step, **temperatures) for step in report.pop("iterations"))
        processes.append(dict(report, data=None, **temperatures, startup_to_exit_seconds=end-start))
    summaries = {
        temp: {field: median(step[field] for step in iterations if step["temperature"] == temp)
               for field in ("wall_seconds", "cpu_seconds", "process_peak_rss_bytes", "io_read_bytes", "io_write_bytes")}
        for temp in ("cold", "warm")
    }
    return dict(data=data, iterations=iterations, processes=processes, median=summaries)


def oracle():
    eligible_groups = GROUPS - (1 + (GROUPS - 1 - 2) // 3)
    joining = sum(group % 3 != 2 and group % 11 != 0 and group % 17 != 0 for group in range(GROUPS))
    return dict(input=5 * GROUPS, eligible=4 * eligible_groups, winners=eligible_groups,
                joined=joining, observation_copies=eligible_groups)


def run(args, work):
    if not args.reuse:
        prepare(work)
    extensions = work / "empty-extensions"
    extensions.mkdir(exist_ok=True)
    verify(extensions.resolve() == extensions and not extensions.is_junction()
           and not any(extensions.iterdir()), "extension directory must be empty and local")
    denied_file = work / "not-allowlisted.csv"
    if not denied_file.exists():
        with denied_file.open("x", encoding="ascii") as stream:
            stream.write("probe\nblocked\n")
    for item in [*work.glob("*.csv"), *work.glob("*.parquet")]:
        verify(item.resolve() == item and item.is_file() and not item.is_symlink(), "untrusted test input path")
    engines = {"html": sys.executable, "arrow-csv": args.duck_python, "arrow-parquet": args.duck_python,
               "duck-csv": args.duck_python, "duck-parquet": args.duck_python}
    if (work / "history.parquet").is_file():
        verify(digest(work / "history.parquet") == HISTORY_SHA, "history digest")
        engines.update({"locator-geo": sys.executable, "arrow-geo": args.duck_python, "duck-geo": args.duck_python})
    if args.trafilatura_python:
        engines["trafilatura"] = args.trafilatura_python
    results = {}
    for engine, python in engines.items():
        print(f"Running {engine}", flush=True)
        results[engine] = run_engine(python, work, engine)
    outcomes = [results[engine]["data"] for engine in ("arrow-csv", "arrow-parquet", "duck-csv", "duck-parquet")]
    verify(all(item == outcomes[0] for item in outcomes), "CSV/Parquet cross-engine field or batch mismatch")
    verify(outcomes[0]["counts"] == oracle(), "independent count oracle mismatch")
    verify(all((outcomes[0]["empty_production"], outcomes[0]["unknown_production"], outcomes[0]["nulls"]["production"],
                outcomes[0]["nulls"]["registration_id"])), "null/empty/UNKNOWN scenarios required")
    sentinels = outcomes[0]["synthetic_sentinels"]
    absent, zero, sg, my, unknown, same_name = [sentinels[f"entity-{number:06}"] for number in (0, 1, 3, 4, 6, 58)]
    verify(absent["registration_id"] is None and absent["directory_ref"] is None
           and absent["production"] is None and zero["production"] == ""
           and unknown["production"] == "UNKNOWN", "null/empty/UNKNOWN oracle")
    verify((zero["registration_id"], zero["source_record_id"], zero["source_version"], zero["phone"],
            zero["observation_id"], zero["observed_at"], zero["ordinal"], zero["staff_size"])
           == ("0000000000", "000000001", "fixture-2", PHONE, "obs-000001-3", "2026-01-03 08:00:00", 9, 1),
           "stable ID, source, timestamp, phone, numeric and tie-break oracle")
    verify(sg["registration_id"] == my["registration_id"] and sg["directory_ref"] != my["directory_ref"]
           and zero["company_name"] == same_name["company_name"] and zero["directory_ref"] != same_name["directory_ref"],
           "same identifier across jurisdictions and same company name stay separate")
    if "locator-geo" in results:
        geo = results["locator-geo"]["data"]
        verify(geo["rows"] == 250 and all(geo == results[engine]["data"] for engine in ("arrow-geo", "duck-geo")),
               "historic Locator/Arrow/DuckDB divergence")
    paths = list(sorted(work.glob("*.csv"))) + list(sorted(work.glob("*.parquet")))
    return dict(
        task="OSS-P0-01", input_class="synthetic", observations=5*GROUPS,
        input_files=[dict(name=path.name, bytes=path.stat().st_size, sha256=digest(path)) for path in paths],
        results=results, count_oracle=oracle(), real_business_quality="NOT RUN",
        network_observation="Python audit hooks and locked local-only DuckDB; native packet capture NOT RUN",
        temperature="cold = fresh Python; warm = three runs after one warmup in one Python; OS cache not cleared",
        io_counters="Windows GetProcessIoCounters logical process I/O, not physical disk counters",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workdir")
    parser.add_argument("--duck-python")
    parser.add_argument("--trafilatura-python")
    parser.add_argument("--worker")
    parser.add_argument("--warm", action="store_true")
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    work = workdir(args.workdir)
    if args.worker:
        print(json.dumps(worker(args.worker, work, args.warm), ensure_ascii=False))
        return
    if not args.duck_python:
        parser.error("--duck-python is required")
    result = run(args, work)
    (work / "results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
