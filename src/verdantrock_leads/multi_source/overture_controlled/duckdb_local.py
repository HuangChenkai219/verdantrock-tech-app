"""Opt-in, Windows-only experiment for one Locator-admitted synthetic asset."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from hashlib import file_digest
import os
from pathlib import Path
import stat
import sys
import tempfile

from .local_locator import LocatorError, _authorize_experimental_scan, select_local_records


class LocalDuckDBPolicyError(RuntimeError):
    pass


class LocalDuckDBScanError(RuntimeError):
    pass


@dataclass(frozen=True)
class ExperimentalSelection:
    records: list[dict]
    engine: str
    fallback_reason: str | None = None


def _local_temp_root():
    if sys.platform != "win32":
        raise OSError("requires Windows read-share-only file binding")
    root = Path(os.environ.get("TEMP", ""))
    if (not root.is_absolute() or len(root.drive) != 2 or ".." in root.parts
            or any(ch in str(root) for ch in "[?*")):
        raise LocalDuckDBPolicyError("experiment requires a fixed local TEMP path")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetDriveTypeW.argtypes = (wintypes.LPCWSTR,)
    kernel.GetDriveTypeW.restype = wintypes.UINT
    if kernel.GetDriveTypeW(root.anchor) != 3:
        raise LocalDuckDBPolicyError("experiment requires a fixed local TEMP path")
    # Check parents from the volume root down without following a redirected directory.
    for parent in (*reversed(root.parents), root):
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise LocalDuckDBPolicyError("experiment requires a fixed local TEMP path")
    return root


@contextmanager
def _locked_snapshot(plan, path):
    """Hold a read-share-only handle while DuckDB reopens the private snapshot."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    with path.open("xb") as stream:
        stream.write(plan.raw)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    # GENERIC_READ, FILE_SHARE_READ, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL.
    handle = create(str(path), 0x80000000, 1, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != plan.sha256:
                raise LocalDuckDBPolicyError("snapshot changed before lock")
        yield
    finally:
        close(handle)


@contextmanager
def _controlled_connection(duckdb, snapshot, extension_dir):
    policy = dict(autoload_known_extensions=False, autoinstall_known_extensions=False,
                  allow_unsigned_extensions=False, external_file_cache_spill=False)
    with duckdb.connect(":memory:", config=dict(policy, threads=1, memory_limit="128MB",
                                               max_temp_directory_size="0B",
                                               cache_local_files=True,
                                               extension_directory=str(extension_dir))) as connection:
        connection.execute("SET allowed_paths = ?", [[str(snapshot)]])
        connection.execute("SET enable_external_access = false")
        connection.execute("SET lock_configuration = true")
        expected = dict(policy, enable_external_access=False, lock_configuration=True)
        for setting, want in expected.items():
            seen = connection.execute("SELECT current_setting(?)", [setting]).fetchone()[0]
            if seen is not want:
                raise LocalDuckDBPolicyError(f"unexpected DuckDB setting: {setting}")
        yield connection


def _scan(plan):
    if not plan.ranges:
        return []
    import duckdb

    if duckdb.__version__ != "2.0.1":
        raise ImportError("the experiment requires DuckDB 2.0.1")
    # Keep a fixed SQL plan even when metadata selects many disjoint row groups.
    ordinals = [row for start, end in plan.ranges for row in range(start, end + 1)]
    west, south, east, north = plan.bbox
    query = """
        SELECT id, bbox, names, invalid_bbox
        FROM (
            SELECT id, bbox, names, file_row_number, NOT coalesce(
                bbox.xmin >= -180 AND bbox.xmin <= bbox.xmax AND bbox.xmax <= 180
                AND bbox.ymin >= -90 AND bbox.ymin <= bbox.ymax AND bbox.ymax <= 90,
                false) AS invalid_bbox
            FROM read_parquet(?, file_row_number=true, can_have_nan=true)
            WHERE file_row_number IN (SELECT unnest(?::BIGINT[]))
        )
        WHERE invalid_bbox OR (bbox.xmin <= ? AND bbox.xmax >= ? AND bbox.ymin <= ? AND bbox.ymax >= ?)
        ORDER BY file_row_number
        LIMIT ?
    """
    try:
        with tempfile.TemporaryDirectory(prefix="oss-p0-03-", dir=_local_temp_root()) as folder:
            root = Path(folder)
            snapshot, extensions = root / "asset.parquet", root / "extensions"
            extensions.mkdir()
            with _locked_snapshot(plan, snapshot), _controlled_connection(duckdb, snapshot, extensions) as conn:
                args = [str(snapshot), ordinals, east, west, north, south, plan.max_records + 1]
                rows = conn.execute(query, args).fetchall()
    except duckdb.Error as exc:
        raise LocalDuckDBScanError(type(exc).__name__) from exc
    if any(invalid for _, _, _, invalid in rows) or len(rows) > plan.max_records:
        # Hand ambiguous order (record cap vs. bad bbox) back to the original Locator.
        raise LocatorError("experimental_result_requires_arrow")
    return [dict(id=id_, bbox=bbox, names=names) for id_, bbox, names, _ in rows]


def select_experimental_records(asset, raw, *, bbox, use_duckdb=False, max_bytes=2097152,
                                max_records=100, max_scanned=1000, max_decoded_bytes=4194304):
    """Expose the records consumed by the offline provider. Its default path remains Arrow."""
    limits = dict(bbox=bbox, max_bytes=max_bytes, max_records=max_records, max_scanned=max_scanned,
                  max_decoded_bytes=max_decoded_bytes)
    reason = None
    if use_duckdb:
        if asset.synthetic is not True:
            raise LocatorError("experiment_requires_synthetic")
        try:
            plan = _authorize_experimental_scan(asset, raw, **limits)
            return ExperimentalSelection(_scan(plan), "duckdb")
        except (LocatorError, ImportError, OSError, LocalDuckDBScanError) as exc:
            reason = str(exc) if isinstance(exc, LocatorError) else type(exc).__name__
    return ExperimentalSelection(select_local_records(asset, raw, **limits)["records"], "arrow", reason)
