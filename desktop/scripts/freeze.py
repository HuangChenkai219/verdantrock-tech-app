"""Read-only source fingerprint and approved template copy. Run once from repo root."""
from pathlib import Path
import hashlib
import json
import shutil
import os

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(r"D:\Thoma\Workbuddy files\绿磐科技软件外壳\wecom-style-template")
DEST = ROOT / "desktop"


def manifest(root, excluded):
    result = {}
    for parent, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in excluded)
        for name in sorted(files):
            p = Path(parent) / name
            result[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    before = manifest(SOURCE, {"node_modules"})
    baseline = ROOT / "data/diagnostics/workbuddy_template_audit"
    old = json.loads((baseline / "manifest.json").read_text(encoding="utf-8"))
    # All previously recorded source/dist/lock fingerprints must still match.
    for name, info in old["before_files"].items():
        assert before[name] == info["sha256"], f"Approved source drift: {name}"
    for name in ("src", "index.html", "package.json", "package-lock.json", "tsconfig.json",
                 "tsconfig.app.json", "tsconfig.node.json", "vite.config.ts"):
        src, dst = SOURCE / name, DEST / name
        assert not dst.exists(), f"Refusing to overwrite {dst}"
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copy2(src, dst)
    shutil.copytree(baseline / "screenshots", DEST / "evidence/baseline/screenshots")
    shutil.copy2(baseline / "manifest.json", DEST / "evidence/baseline/manifest.json")
    result = {"source": str(SOURCE), "files": before,
              "screenshots": manifest(DEST / "evidence/baseline/screenshots", set())}
    (DEST / "evidence/source-integrity.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    protected = manifest(ROOT, {".git", ".venv", ".uv-cache", "node_modules", ".desktop-tools", "desktop", ".pytest_cache", ".pytest-tmp", "__pycache__"})
    (DEST / "evidence/protected-before.json").write_text(json.dumps(protected, indent=2), encoding="utf-8")
    print(f"Frozen {len(before)} template files; {len(result['screenshots'])} screenshots; {len(protected)} existing project files")
