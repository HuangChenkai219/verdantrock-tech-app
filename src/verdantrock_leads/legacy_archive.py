"""Registered D22 archive identity, independent of launch flags and manifests."""
from pathlib import Path

D22_WORKSPACE_ID = 'd5cf0d0c-4bb4-455c-86b0-9f0fb1542bc1'
D22_WORKER_AUTHORITY_ID = '5075ac3c-534a-4fb4-b5f6-b38974996244'
D22_ROOT = Path(__file__).resolve().parents[2] / 'data' / 'test_tmp' / ('d1_3_' + D22_WORKSPACE_ID)
RETIRED = 'legacy_workspace_retired'


def is_d22_archive(path):
    return Path(path).resolve().is_relative_to(D22_ROOT.resolve())


def is_d22_database(path, name):
    path = Path(path).resolve()
    archive = D22_ROOT / name
    return is_d22_archive(path) or (path.exists() and archive.exists() and path.samefile(archive))
