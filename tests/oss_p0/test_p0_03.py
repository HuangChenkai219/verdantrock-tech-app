"""Contract tests for the opted-in Locator/DuckDB experiment."""
from hashlib import sha256
from importlib.util import find_spec
import sys

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from verdantrock_leads.multi_source.overture_controlled.local_locator import (
    LocatorError,
    VerifiedRegionalParquet,
    select_local_records,
)


MODULE = "verdantrock_leads.multi_source.overture_controlled.duckdb_local"
BBOX = (103.7, 1.2, 103.9, 1.5)
LIMITS = dict(bbox=BBOX, max_records=5, max_scanned=20, max_decoded_bytes=262144)


def parquet(*, invalid_west=103.85, malformed=False):
    def row(id_, x1, x2, name):
        return dict(id=id_, bbox=dict(xmin=x1, ymin=1.3, xmax=x2, ymax=1.3),
                    names=dict(primary=name))

    rows = [row("0009", 103.9, 103.9, ""), row("outside", 104.0, 104.0, "Outside"),
            row("0001", 103.7, 103.7, None), row("0009", 103.8, 103.8, "Same ID")]
    if malformed:
        rows.append(row("invalid", invalid_west, 103.8, "Invalid bbox"))
    sink = pa.BufferOutputStream()
    pq.write_table(pa.Table.from_pylist(rows), sink, row_group_size=2)
    raw = sink.getvalue().to_pybytes()
    asset = VerifiedRegionalParquet(
        asset_id="p0-03-synthetic", release="2026-09-23.1",
        official_url=("https://overturemaps-us-west-2.s3.amazonaws.com/release/2026-09-23.1/"
                      "theme=places/type=place/part-oss-synthetic.parquet"),
        sha256=sha256(raw).hexdigest(), byte_size=len(raw), country_code="SG",
        region_bbox=(99, 1, 105, 6), synthetic=True,
    )
    return asset, raw


def test_experiment_defaults_to_arrow_without_importing_duckdb():
    assert find_spec(MODULE) is not None, "local selection needs an explicit experimental entry"
    from verdantrock_leads.multi_source.overture_controlled.duckdb_local import select_experimental_records

    asset, raw = parquet()
    was_loaded = "duckdb" in sys.modules
    selection = select_experimental_records(asset, raw, **LIMITS)
    assert selection.engine == "arrow"
    assert [x["id"] for x in selection.records] == ["0009", "0001", "0009"]
    assert ("duckdb" in sys.modules) == was_loaded


@pytest.mark.skipif(find_spec("duckdb") is None, reason="requires the pinned isolated DuckDB environment")
def test_opt_in_preserves_order_boundaries_null_empty_and_repeated_ids():
    from verdantrock_leads.multi_source.overture_controlled.duckdb_local import select_experimental_records

    asset, raw = parquet()
    selection = select_experimental_records(asset, raw, use_duckdb=True, **LIMITS)
    assert selection.engine == "duckdb"
    assert selection.records == select_local_records(asset, raw, **LIMITS)["records"]
    assert [(x["id"], x["names"]["primary"]) for x in selection.records] == [
        ("0009", ""), ("0001", None), ("0009", "Same ID"),
    ]


def test_locator_denials_never_open_candidate(monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled import duckdb_local

    def forbidden(*args, **kwargs):
        pytest.fail("DuckDB was entered after the Locator should have declined the manifest")

    monkeypatch.setattr(duckdb_local, "_scan", forbidden)
    asset, raw = parquet()
    for expected, offered, limits in [
        ("asset_changed", raw[:-1], LIMITS),
        ("regional_scope", raw, dict(LIMITS, bbox=(98, 1, 105, 6))),
        ("byte_limit", raw, dict(LIMITS, max_bytes=12)),
        ("scan_limit", raw, dict(LIMITS, max_scanned=1)),
        ("decode_limit", raw, dict(LIMITS, max_decoded_bytes=1)),
    ]:
        with pytest.raises(LocatorError, match=expected):
            duckdb_local.select_experimental_records(asset, offered, use_duckdb=True, **limits)
    asset.synthetic = False
    with pytest.raises(LocatorError, match="experiment_requires_synthetic"):
        duckdb_local.select_experimental_records(asset, raw, use_duckdb=True, **LIMITS)


@pytest.mark.skipif(find_spec("duckdb") is None, reason="requires the pinned isolated DuckDB environment")
def test_invalid_bbox_and_record_budget_preserve_locator_rejections():
    from verdantrock_leads.multi_source.overture_controlled.duckdb_local import select_experimental_records

    asset, raw = parquet(malformed=True)
    with pytest.raises(LocatorError, match="invalid_bbox"):
        select_experimental_records(asset, raw, use_duckdb=True, **LIMITS)
    asset, raw = parquet(malformed=True, invalid_west=float("nan"))
    with pytest.raises(LocatorError, match="invalid_bbox"):
        select_experimental_records(asset, raw, use_duckdb=True, **LIMITS)
    asset, raw = parquet()
    with pytest.raises(LocatorError, match="record_limit"):
        select_experimental_records(asset, raw, use_duckdb=True, **dict(LIMITS, max_records=2))


def test_candidate_error_falls_back_once_with_identical_records(monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled import duckdb_local

    def engine_failed(*args, **kwargs):
        raise OSError("isolated engine unavailable")

    monkeypatch.setattr(duckdb_local, "_scan", engine_failed)
    asset, raw = parquet()
    selection = duckdb_local.select_experimental_records(asset, raw, use_duckdb=True, **LIMITS)
    assert selection.engine == "arrow" and selection.fallback_reason == "OSError"
    assert selection.records == select_local_records(asset, raw, **LIMITS)["records"]


def test_duckdb_never_attempts_a_physical_file_larger_than_the_scan_budget(monkeypatch):
    from verdantrock_leads.multi_source.overture_controlled import duckdb_local

    def forbidden(*args, **kwargs):
        pytest.fail("the whole Parquet must fit the candidate's physical-read budget")

    monkeypatch.setattr(duckdb_local, "_scan", forbidden)
    asset, raw = parquet()
    # PyArrow can prune the first group; only two rows qualify for the bounded Arrow scan.
    limits = dict(LIMITS, bbox=(103.7, 1.25, 103.85, 1.35), max_scanned=2)
    selection = duckdb_local.select_experimental_records(asset, raw, use_duckdb=True, **limits)
    assert selection.engine == "arrow" and selection.fallback_reason == "scan_limit"
    assert [row["id"] for row in selection.records] == ["0001", "0009"]


@pytest.mark.skipif(find_spec("duckdb") is None, reason="requires the pinned isolated DuckDB environment")
def test_locked_snapshot_and_sql_allowlist_deny_external_files(tmp_path):
    import duckdb
    from verdantrock_leads.multi_source.overture_controlled import duckdb_local, local_locator

    asset, raw = parquet()
    plan = local_locator._authorize_experimental_scan(asset, raw, max_bytes=2097152, **LIMITS)
    root = tmp_path / "snapshot"
    root.mkdir()
    allowed, denied = root / "asset.parquet", tmp_path / "unlisted.parquet"
    denied.write_bytes(raw)
    extensions = tmp_path / "extensions"
    extensions.mkdir()
    with duckdb_local._locked_snapshot(plan, allowed):
        with pytest.raises(PermissionError):
            with allowed.open("r+b"):
                pass
        with pytest.raises(PermissionError):
            allowed.rename(root / "replacement.parquet")
        with duckdb_local._controlled_connection(duckdb, allowed, extensions) as connection:
            assert connection.execute("SELECT count(*) FROM read_parquet(?)", [str(allowed)]).fetchone() == (4,)
            assert connection.execute(
                "SELECT current_setting('cache_local_files'), current_setting('external_file_cache_spill')"
            ).fetchone() == (True, False)
            for path in (str(denied), str(tmp_path / "*.parquet"), "http://127.0.0.1:1/synthetic.parquet"):
                with pytest.raises(duckdb.PermissionException):
                    connection.execute("SELECT count(*) FROM read_parquet(?)", [path]).fetchone()
            with pytest.raises(duckdb.InvalidInputException, match="locked"):
                connection.execute("SET enable_external_access = true")
    assert list(extensions.iterdir()) == []


@pytest.mark.skipif(find_spec("duckdb") is None, reason="requires the pinned isolated DuckDB environment")
def test_experimental_records_round_trip_existing_offline_provider(monkeypatch):
    from verdantrock_leads.lead_collection.provider_protocol import ProviderQuery, run_offline_query
    from verdantrock_leads.multi_source.overture_controlled import duckdb_local, local_locator

    query = ProviderQuery.model_validate(dict(
        provider="overture", country_code="SG", region="Singapore", bbox=(103.6, 1.2, 104.0, 1.5),
        industry="ready_mix", industry_priority=1, provider_priority=10, purposes=["place_discovery"],
        queries=[dict(language="en", terms=["concrete"], exclusions=["retail"])],
        configuration_hash="a" * 64, query_id="10000000-0000-4000-8000-000000000001",
    ))
    baseline = run_offline_query(query, "d6.sg.overture.v1")
    engines = []

    def experiment(asset, raw, **limits):
        result = duckdb_local.select_experimental_records(asset, raw, use_duckdb=True, **limits)
        engines.append(result.engine)
        return {"records": result.records}

    monkeypatch.setattr(local_locator, "select_local_records", experiment)
    candidate = run_offline_query(query, "d6.sg.overture.v1")
    assert engines == ["duckdb"]
    assert candidate.model_dump() == baseline.model_dump()
    assert len(candidate.records) == 1 and candidate.network_requests == 0
