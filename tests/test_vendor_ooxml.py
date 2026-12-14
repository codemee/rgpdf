import base64
import hashlib
from io import BytesIO
import json
import tarfile

import pytest

from scripts import vendor_ooxml as vendor


def npm_archive(version, *, include_worker=True):
    contents = {
        "package.json": json.dumps({"name": vendor.PACKAGE, "version": version}).encode(),
        "LICENSE": b"MIT\r\n",
        "THIRD_PARTY_NOTICES.md": b"Notices",
        "dist/docx.mjs": b'import("./docx-extra.js"); new URL("./assets/worker.js", import.meta.url);',
        "dist/docx-extra.js": b'const bindings={"./docx_parser_bg.js":{}};',
        "dist/docx-source-worker.mjs": b"",
        "dist/docx_parser_bg.wasm": b"\x00asm\r\n",
        "dist/xlsx.mjs": b"",
    }
    if include_worker:
        contents["dist/assets/worker.js"] = b'export * from "../docx-extra.js";'
    buffer = BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for name, data in contents.items():
            info = tarfile.TarInfo(f"package/{name}")
            info.size = len(data)
            archive.addfile(info, BytesIO(data))
    data = buffer.getvalue()
    return data, "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


def test_rebuild_selects_docx_and_verifies_integrity(tmp_path):
    version = "0.91.2"
    data, integrity = npm_archive(version)
    with pytest.raises(ValueError, match="expected SHA-512"):
        vendor.archive_members(data + b"!", version, integrity)
    files = vendor.docx_files(vendor.archive_members(data, version, integrity))
    assert "dist/assets/worker.js" in files
    assert "dist/xlsx.mjs" not in files
    assert files["LICENSE"] == b"MIT\n"
    assert files["dist/docx_parser_bg.wasm"] == b"\x00asm\r\n"

    manifest = vendor.snapshot(version, integrity, files)
    vendor.write_snapshot(tmp_path, manifest, files)
    (tmp_path / "LICENSE").write_bytes(b"MIT\r\n")
    assert vendor.check_snapshot(tmp_path, strict=True) == (manifest, [])
    (tmp_path / "dist/docx.mjs").write_bytes(b"changed")
    with pytest.raises(ValueError, match="dist/docx.mjs"):
        vendor.check_snapshot(tmp_path)


def test_missing_dynamic_worker_is_an_error():
    data, integrity = npm_archive("0.91.2", include_worker=False)
    files = vendor.archive_members(data, "0.91.2", integrity)
    with pytest.raises(ValueError, match="dist/assets/worker.js"):
        vendor.docx_files(files)


def test_update_preserves_project_files_and_refuses_unknown_assets(tmp_path):
    root = tmp_path / "ooxml"
    data, integrity = npm_archive("0.91.2")
    files = vendor.docx_files(vendor.archive_members(data, "0.91.2", integrity))
    vendor.write_snapshot(root, vendor.snapshot("0.91.2", integrity, files), files)
    (root / "direct_preview.html").write_bytes(b"local preview")

    data, integrity = npm_archive("0.92.0")
    files = vendor.docx_files(vendor.archive_members(data, "0.92.0", integrity))
    files["dist/renamed.js"] = files.pop("dist/docx-extra.js")
    manifest = vendor.snapshot("0.92.0", integrity, files)
    untracked = root / "dist/local.js"
    untracked.write_bytes(b"untracked")
    with pytest.raises(ValueError, match="Unrecorded renderer files"):
        vendor.apply_snapshot(root, manifest, files)
    assert untracked.read_bytes() == b"untracked"
    untracked.unlink()
    vendor.apply_snapshot(root, manifest, files)
    assert not (root / "dist/docx-extra.js").exists()
    assert (root / "direct_preview.html").read_bytes() == b"local preview"
    assert vendor.check_snapshot(root, strict=True) == (manifest, [])
