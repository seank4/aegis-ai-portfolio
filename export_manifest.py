"""Record and verify checksums for the three Aegis export files."""

import hashlib
import json
from pathlib import Path


EXPORT_FILES = ("evidence.json", "closed_finding.json", "finding_report.md")
MANIFEST_VERSION = 1


def export_digests(folder: Path) -> dict[str, str]:
    digests = {}
    for filename in EXPORT_FILES:
        path = folder / filename
        if not path.is_file():
            raise ValueError(f"missing export file: {filename}")
        digests[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digests


def write_manifest(folder: Path) -> None:
    manifest = {"version": MANIFEST_VERSION, "sha256": export_digests(folder)}
    (folder / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


def verify_manifest(folder: Path, *, required: bool = True) -> bool:
    path = folder / "manifest.json"
    if not path.is_file():
        if not required and not path.exists():
            return False
        raise ValueError("missing export manifest")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or type(manifest.get("version")) is not int:
        raise ValueError("invalid export manifest")
    if manifest["version"] != MANIFEST_VERSION:
        raise ValueError("unsupported export manifest version")
    expected = manifest.get("sha256")
    if not isinstance(expected, dict) or set(expected) != set(EXPORT_FILES):
        raise ValueError("manifest must list exactly the three export files")
    for filename, digest in export_digests(folder).items():
        if expected[filename] != digest:
            raise ValueError(f"checksum mismatch: {filename}")
    return True
