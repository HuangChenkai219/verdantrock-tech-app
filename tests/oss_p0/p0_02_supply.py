"""Fetch and audit only the software wheels used by OSS-P0-02."""
import argparse
import base64
import csv
from email import policy
from email.parser import BytesParser
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
import zipfile

from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import sys_tags
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version, InvalidVersion

from p0_02 import checked_scratch


ALLOWED_HOSTS = {"pypi.org", "files.pythonhosted.org", "api.osv.dev"}
PYTHON = "3.14.5"
TAGS = {tag: rank for rank, tag in enumerate(sys_tags())}
FIXED = {
    ("trafilatura", "2.4.0"): ("trafilatura-2.4.0-py3-none-any.whl",
                             "49dec72fb60d8bc0bb393a8b447706b511593fe88cfb1fd10d47e35ea2e2bf77"),
    ("duckdb", "2.0.1"): ("duckdb-2.0.1-cp312-abi3-win_amd64.whl",
                         "67a7dab509897ec1f1d46283783edb8fdc005f02fde6e263fb77a8a3bf7f1b85"),
    ("duckdb", "1.5.6"): ("duckdb-1.5.6-cp314-cp314-win_amd64.whl",
                         "ebcbd09cd8578ab1093393e9b16289cda0e8f1791ac595bf00eb5bad75c3cf00"),
    ("pyarrow", "23.0.1"): ("pyarrow-23.0.1-cp314-cp314-win_amd64.whl",
                           "3a4c85ef66c134161987c17b147d6bffdca4566f9a4c1d81a0a01cdf08414ea5"),
}
GROUPS = {
    "trafilatura": ["trafilatura==2.4.0"],
    "duckdb": ["duckdb==2.0.1", "pyarrow==23.0.1"],
    "reference": ["duckdb==1.5.6", "pyarrow==23.0.1"],
}


def permitted(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS or parts.port not in (None, 443)
            or parts.username is not None or parts.password is not None):
        raise ValueError("URL outside approved HTTPS scope")
    return url


class Redirects(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return super().redirect_request(request, fp, code, message, headers, permitted(new_url))


OPENER = build_opener(ProxyHandler({}), Redirects())


def get(url, max_bytes=32 * 1024 * 1024, payload=None):
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    request = Request(permitted(url), headers=headers, data=payload)
    with OPENER.open(request, timeout=30) as response:
        permitted(response.geturl())
        body = response.read(max_bytes + 1)
    if len(body) > max_bytes:
        raise ValueError("response exceeds software acquisition cap")
    return body


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def loads(raw):
    return json.loads(raw)


def json_file(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def wheel_options(rows, fixed_name=None):
    for row in rows:
        filename = row["filename"]
        if not filename.endswith(".whl") or row.get("yanked") or (fixed_name and filename != fixed_name):
            continue
        if row.get("requires_python") and not SpecifierSet(row["requires_python"]).contains(PYTHON):
            continue
        _, _, _, tags = parse_wheel_filename(filename)
        compatible = [TAGS[tag] for tag in tags if tag in TAGS]
        if compatible:
            yield min(compatible), filename, row


def select(name, pending):
    exact = next((spec.version for req in pending for spec in req.specifier
                  if spec.operator == "==" and "*" not in spec.version), None)
    fits = lambda version: all(req.specifier.contains(version) for req in pending)
    base = f"https://pypi.org/pypi/{name}"
    if exact is None:
        index = loads(get(f"{base}/json"))
        compatible_versions = []
        for label, rows in index["releases"].items():
            try:
                version = Version(label)
            except InvalidVersion:
                continue
            if not version.is_prerelease and fits(version) and any(wheel_options(rows)):
                compatible_versions.append(version)
        if not compatible_versions:
            raise ValueError(f"no compatible official wheel for {name}")
        exact = str(max(compatible_versions))
    if not fits(exact):
        raise ValueError(f"dependency conflict for {name}=={exact}")
    metadata_url = f"{base}/{quote(exact)}/json"
    release = loads(get(metadata_url))
    fixed = FIXED.get((name, exact))
    chosen = min(wheel_options(release["urls"], fixed[0] if fixed else None), default=None)
    if not chosen:
        raise ValueError(f"no compatible official release wheel for {name}=={exact}")
    entry = chosen[2]
    if fixed and entry["digests"]["sha256"] != fixed[1]:
        raise ValueError(f"published checksum differs from fixed digest for {name}=={exact}")
    return exact, metadata_url, entry


def audit_wheel(raw, entry, name, ver):
    if sha(raw) != entry["digests"]["sha256"] or len(raw) != entry["size"]:
        raise ValueError(f"wheel digest/length mismatch: {entry['filename']}")
    with zipfile.ZipFile(io.BytesIO(raw)) as wheel:
        names = [info.filename for info in wheel.infolist() if not info.is_dir()]
        if (len(set(names)) != len(names) or any(
                "\\" in path or PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts
                or ":" in path for path in names)):
            raise ValueError("unexpected wheel member path")
        record_path, = [x for x in names if x.endswith(".dist-info/RECORD")]
        prefix = record_path.removesuffix("RECORD")
        record = list(csv.reader(io.StringIO(wheel.read(record_path).decode("utf-8"))))
        if {name for name, _, _ in record} != set(names) or len(record) != len(names):
            raise ValueError("wheel RECORD inventory differs from archive")
        licenses, native = [], []
        for path, checksum, size in record:
            if path == record_path and not checksum and not size:
                continue
            body = wheel.read(path)
            digest = hashlib.sha256(body).digest()
            if checksum != "sha256=" + base64.urlsafe_b64encode(digest).decode().rstrip("=") or int(size) != len(body):
                raise ValueError(f"wheel RECORD mismatch: {path}")
            base = PurePosixPath(path).name
            if base.casefold().startswith(("license", "licence", "notice", "copyright", "copying", "third-party")):
                lines = body.decode("utf-8", "replace").splitlines()
                licenses.append(dict(path=path, sha256=digest.hex(),
                                     heading=[line.strip() for line in lines if line.strip()][:3],
                                     copyright=[line.strip() for line in lines
                                                if re.search(r"copyright|\(c\)", line, re.I)][:12]))
            if base.lower().endswith((".dll", ".pyd", ".exe")):
                native.append(dict(path=path, bytes=len(body), sha256=digest.hex(), pe=body.startswith(b"MZ")))
        header = BytesParser(policy=policy.default).parsebytes(wheel.read(prefix + "METADATA"))
        if (canonicalize_name(header["Name"]) != name or header["Version"] != ver
                or not SpecifierSet(header["Requires-Python"] or "").contains(PYTHON)):
            raise ValueError("wheel METADATA identity or Python constraint disagrees")
        return dict(record_verified=len(record)-1, licenses=licenses, native=native,
                    license_expression=header["License-Expression"],
                    license_metadata=(header["License"] or "")[:180],
                    declared_license_files=header.get_all("License-File", []),
                    requires_python=header["Requires-Python"], requires_dist=header.get_all("Requires-Dist", []),
                    wheel_tags=[line.split(": ", 1)[1] for line in wheel.read(prefix + "WHEEL").decode().splitlines()
                                if line.startswith("Tag: ")])


def provenance(name, ver, entry):
    url = f"https://pypi.org/integrity/{name}/{quote(ver)}/{quote(entry['filename'])}/provenance"
    try:
        value = loads(get(url, 4 * 1024 * 1024))
    except HTTPError as exc:
        if exc.code == 404:
            return {"status": "not_provided", "url": url}
        return {"status": "unavailable", "url": url, "http_status": exc.code}
    except URLError as exc:
        return {"status": "unavailable", "url": url, "error": str(exc.reason)}
    subjects, publishers = [], []
    for bundle in value.get("attestation_bundles", []):
        publishers.append(bundle.get("publisher"))
        for doc in bundle.get("attestations", []):
            message = loads(base64.b64decode(doc["envelope"]["statement"]))
            subjects.extend(message.get("subject", []))
    match = any(item.get("name") == entry["filename"] and item.get("digest", {}).get("sha256")
                == entry["digests"]["sha256"] for item in subjects)
    return {"status": "subject_matched_pypi_provenance" if match else "subject_mismatch",
            "url": url, "publishers": publishers, "subjects": subjects,
            "signature_reverified_locally": False}


def acquire(group, scratch, previous):
    folder = scratch / "wheelhouse" / group
    folder.mkdir(parents=True, exist_ok=True)
    demands = {}
    chosen = {}
    pending = [(Requirement(req), "task") for req in GROUPS[group]]
    while pending:
        req, parent = pending.pop(0)
        name = canonicalize_name(req.name)
        if req.url or req.extras:
            raise ValueError(f"unexpected URL or required extra: {req}")
        demands.setdefault(name, []).append((req, parent))
        if name in chosen:
            if not req.specifier.contains(chosen[name]["version"]):
                raise ValueError(f"new constraint conflicts with chosen wheel: {req}")
            continue
        version, metadata_url, entry = select(name, [r for r, _ in demands[name]])
        filename = entry["filename"]
        if urlsplit(permitted(entry["url"])).hostname != "files.pythonhosted.org":
            raise ValueError("wheel storage host differs from official whitelist")
        local = folder / filename
        prior = previous / filename
        if local.is_file():
            origin = "task_ignored_wheelhouse"
            raw = local.read_bytes()
        elif prior.is_file():
            origin = "previous_digest_checked_wheelhouse"
            raw = prior.read_bytes()
        else:
            origin = "pypi_download"
            raw = get(entry["url"], max_bytes=entry["size"])
        audit = audit_wheel(raw, entry, name, version)
        attest = provenance(name, version, entry)
        if attest["status"] == "subject_mismatch":
            raise ValueError(f"PyPI provenance subject does not match {filename}")
        if not local.exists():
            with local.open("xb") as stream:
                stream.write(raw)
        digest = sha(raw)
        chosen[name] = dict(name=name, version=version, filename=filename, bytes=len(raw),
                            sha256=digest, download_url=entry["url"], release_metadata=metadata_url,
                            acquisition=origin, provenance=attest, **audit)
        for value in audit["requires_dist"]:
            dependency = Requirement(value)
            if dependency.marker is None or dependency.marker.evaluate({"extra": ""}):
                pending.append((dependency, name))
        print(f"{group}: {name}=={version} {origin} {attest['status']}", flush=True)
    for name, item in chosen.items():
        item["required_by"] = [dict(parent=parent, specifier=str(req)) for req, parent in demands[name]]
    manifest = [chosen[key] for key in sorted(chosen)]
    lock = "".join(f"{item['name']}=={item['version']} --hash=sha256:{item['sha256']}\n" for item in manifest)
    (folder / "requirements.txt").write_text(lock, encoding="utf-8")
    json_file(scratch / f"packages-{group}.json", manifest)
    return manifest


def osv(scratch):
    packages = {}
    for path in scratch.glob("packages-*.json"):
        for item in loads(path.read_bytes()):
            packages[item["name"], item["version"]] = item["filename"]
    ordered = sorted(packages)
    url = "https://api.osv.dev/v1/querybatch"
    query = {"queries": [dict(package={"name": name, "ecosystem": "PyPI"}, version=version)
                         for name, version in ordered]}
    results = loads(get(url, payload=json.dumps(query).encode()))["results"]
    ids = {item["id"] for result in results for item in result.get("vulns", [])}
    full = {}
    for identity in sorted(ids):
        info = loads(get(f"https://api.osv.dev/v1/vulns/{quote(identity)}"))
        full[identity] = {field: info[field] for field in (
            "id", "aliases", "summary", "published", "modified", "severity", "database_specific", "affected"
        ) if field in info}
    json_file(scratch / "osv.json", {
        "source": url, "count": len(ordered),
        "results": [dict(name=name, version=version, wheel=packages[name, version],
                         ids=[r["id"] for r in result.get("vulns", [])])
                    for (name, version), result in zip(ordered, results, strict=True)],
        "advisories": full,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scratch")
    parser.add_argument("group", choices=[*GROUPS, "osv"])
    args = parser.parse_args()
    scratch = checked_scratch(args.scratch)
    if args.group == "osv":
        osv(scratch)
    else:
        previous = scratch.parent / "oss-01-2-r2" / "wheelhouse"
        acquire(args.group, scratch, previous)


if __name__ == "__main__":
    main()
