# Copyright (C) 2026 meebox
# SPDX-License-Identifier: AGPL-3.0-only
"""Reproduce or update the vendored DOCX renderer from a verified npm archive."""

from __future__ import annotations

import argparse
import base64
import hashlib
from io import BytesIO
import json
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import tarfile
from tempfile import mkdtemp
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "rgpdf" / "assets" / "ooxml"
MANIFEST = "SNAPSHOT.json"
PACKAGE = "@silurus/ooxml"
REGISTRY = f"https://registry.npmjs.org/{PACKAGE}"
ENTRIES = ("dist/docx.mjs", "dist/docx-source-worker.mjs", "dist/docx_parser_bg.wasm")
NOTICES = ("LICENSE", "THIRD_PARTY_NOTICES.md")
PROJECT_FILES = ("converter.html", "direct_preview.html", "warm.docx")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")
SHA512 = re.compile(r"sha512-[A-Za-z0-9+/]{86}==")
MAX_DOWNLOAD = 64 * 1024 * 1024
MAX_ARCHIVE_FILES = 256 * 1024 * 1024
# The published JS uses literal relative names for imports, workers, and assets.
# WASM-bindgen also uses './docx_parser_bg.js' as an import-object key, not a file.
REFERENCES = re.compile(
    rb"""(?P<quote>['"`])(?P<path>\.{1,2}/[\w./-]+\."""
    rb"""(?:m?js|wasm|css|json|woff2?|ttf|otf|png|jpe?g|svg|webp|gif|bin))(?P=quote)(?!\s*:)"""
)
TEXT_SUFFIXES = {".js", ".mjs", ".json", ".css", ".md"}


def tarball_url(version):
    if not VERSION.fullmatch(version):
        raise ValueError("Specify an exact stable npm version such as 0.91.2.")
    return f"{REGISTRY}/-/ooxml-{version}.tgz"


def asset_path(name):
    path = PurePosixPath(name)
    if (not re.fullmatch(r"[\w./-]+", name, re.ASCII) or path.is_absolute() or ".." in path.parts
            or path.as_posix() != name):
        raise ValueError(f"Invalid snapshot path: {name}")
    if name not in NOTICES and not name.startswith("dist/"):
        raise ValueError(f"Unexpected snapshot path: {name}")
    return path


def canonical_bytes(name, data):
    # Accept Git's CRLF checkout of text without ever changing binary assets.
    if name in NOTICES or PurePosixPath(name).suffix in TEXT_SUFFIXES:
        return data.replace(b"\r\n", b"\n")
    return data


def file_record(data):
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def snapshot(version, integrity, files):
    if not SHA512.fullmatch(integrity):
        raise ValueError("Expected the npm dist.integrity SHA-512 value.")
    return {
        "package": PACKAGE,
        "version": version,
        "url": tarball_url(version),
        "integrity": integrity,
        "files": {name: file_record(data) for name, data in sorted(files.items())},
    }


def read_snapshot(root):
    manifest = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    if (manifest["package"] != PACKAGE or manifest["url"] != tarball_url(manifest["version"])
            or not SHA512.fullmatch(manifest["integrity"])):
        raise ValueError("The snapshot does not identify a fixed npm archive.")
    if not set((*ENTRIES, *NOTICES)) <= manifest["files"].keys():
        raise ValueError("The snapshot omits a required DOCX entry point or notice.")
    for name in manifest["files"]:
        asset_path(name)
    return manifest


def check_snapshot(root, *, strict=False):
    """Verify committed bytes and optionally reject dist files outside the snapshot."""
    manifest = read_snapshot(root)
    if (root / "VERSION").read_text(encoding="utf-8").strip() != manifest["version"]:
        raise ValueError("VERSION differs from the renderer snapshot.")
    missing_or_changed = []
    for name, record in manifest["files"].items():
        path = root / asset_path(name)
        if (not path.is_file() or not path.resolve().is_relative_to(root.resolve())
                or file_record(canonical_bytes(name, path.read_bytes())) != record):
            missing_or_changed.append(name)
    unexpected = sorted(
        path.relative_to(root).as_posix() for path in (root / "dist").rglob("*")
        if path.is_file() and path.relative_to(root).as_posix() not in manifest["files"]
    )
    if missing_or_changed:
        raise ValueError("Missing or modified snapshot files:\n  " + "\n  ".join(missing_or_changed))
    if strict and unexpected:
        raise ValueError("Unrecorded renderer files; use a clean checkout:\n  " + "\n  ".join(unexpected))
    return manifest, unexpected


def fetch(url, limit):
    with urlopen(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"Download exceeds the size limit: {url}")
    return data


def archive_members(data, version, integrity):
    expected = snapshot(version, integrity, {})
    actual = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")
    if actual != expected["integrity"]:
        raise ValueError("The npm archive did not match the expected SHA-512.")
    files = {}
    size = 0
    # No extraction of archive paths: only read regular members and write selected files later.
    with tarfile.open(fileobj=BytesIO(data), mode="r:gz") as archive:
        for item in archive:
            if not item.isfile() or not item.name.startswith("package/"):
                continue
            name = item.name.removeprefix("package/")
            if name != "package.json":
                if name not in NOTICES and (not name.startswith("dist/") or name.startswith("dist/types/")):
                    continue
                asset_path(name)
            size += item.size
            if size > MAX_ARCHIVE_FILES or name in files:
                raise ValueError("The npm archive is too large or contains duplicate assets.")
            with archive.extractfile(item) as stream:
                files[name] = stream.read()
    package = json.loads(files.pop("package.json"))
    if package["name"] != PACKAGE or package["version"] != version:
        raise ValueError("The npm archive package name or version does not match.")
    return files


def docx_files(files):
    selected = {}
    pending = list((*ENTRIES, *NOTICES))
    while pending:
        name = pending.pop()
        if name in selected:
            continue
        if name not in files:
            raise ValueError(f"Required DOCX asset is missing from the npm archive: {name}")
        data = canonical_bytes(name, files[name])
        selected[name] = data
        if name.endswith((".js", ".mjs")):
            for match in REFERENCES.finditer(data):
                relative = match["path"].decode("ascii")
                target = posixpath.normpath(posixpath.join(posixpath.dirname(name), relative))
                asset_path(target)
                pending.append(target)
    return selected


def write_snapshot(root, manifest, files):
    for name, data in files.items():
        path = root / asset_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (root / "VERSION").write_text(manifest["version"] + "\n", encoding="utf-8", newline="\n")
    (root / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")


def apply_snapshot(root, manifest, files):
    # Do not replace a dirty asset directory or discard local files outside the vendored snapshot.
    check_snapshot(root, strict=True)
    if root.is_symlink() or root.resolve().parent != root.parent.resolve():
        raise ValueError("The asset directory must be inside its project directory.")
    temporary = Path(mkdtemp(prefix=".ooxml-update-", dir=root.parent)).resolve()
    if temporary.parent != root.parent.resolve():
        raise ValueError("The staged snapshot must be next to the asset directory.")
    stage, backup = temporary / "new", temporary / "previous"
    preserve_backup = False
    try:
        shutil.copytree(root, stage, ignore=shutil.ignore_patterns("dist", *NOTICES, "VERSION", MANIFEST),
                        symlinks=True)
        write_snapshot(stage, manifest, files)
        check_snapshot(stage, strict=True)
        root.rename(backup)
        try:
            stage.rename(root)
        except BaseException:
            try:
                backup.rename(root)
            except OSError as error:
                preserve_backup = True
                raise OSError(f"Could not restore the previous renderer. Recover it from {backup}.") from error
            raise
    finally:
        if not preserve_backup:
            shutil.rmtree(temporary)


def rebuild(args, root):
    current = read_snapshot(root)
    version = args.version or current["version"]
    url = tarball_url(version)
    integrity = args.integrity
    if integrity is None:
        if version == current["version"]:
            integrity = current["integrity"]
        else:
            if args.archive:
                raise ValueError("--integrity is required for an offline archive of a new version.")
            metadata = json.loads(fetch(f"{REGISTRY}/{version}", 2 * 1024 * 1024))
            if metadata["dist"]["tarball"] != url:
                raise ValueError("Unexpected npm tarball URL for this version.")
            integrity = metadata["dist"]["integrity"]
    if args.archive and args.archive.stat().st_size > MAX_DOWNLOAD:
        raise ValueError("The local npm archive exceeds the size limit.")
    data = args.archive.read_bytes() if args.archive else fetch(url, MAX_DOWNLOAD)
    files = docx_files(archive_members(data, version, integrity))
    manifest = snapshot(version, integrity, files)
    if args.verify:
        check_snapshot(root)
        if manifest != current:
            raise ValueError("The rebuilt archive differs from the checked-in renderer snapshot.")
        print(f"Reproduced {version}: all {len(files)} files match.")
    elif args.apply:
        apply_snapshot(root, manifest, files)
        print(f"Updated to {version}. Review the diff and run the WebView checks before committing.")
    else:
        args.output.mkdir(parents=True)
        write_snapshot(args.output, manifest, files)
        print(f"Staged {version} in {args.output}.")
    previous = current["files"]
    added, removed = files.keys() - previous.keys(), previous.keys() - files.keys()
    changed = sum(previous[name] != manifest["files"][name] for name in files.keys() & previous.keys())
    print(f"{len(files)} files, {sum(map(len, files.values())):,} bytes "
          f"(+{len(added)} / -{len(removed)} / {changed} changed).")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="Verify the committed snapshot offline.")
    check.add_argument("--strict", action="store_true", help="Reject files outside the snapshot.")
    build = commands.add_parser("rebuild", help="Rebuild from an exact npm archive.")
    build.add_argument("--version", help="Exact version (defaults to the current snapshot).")
    build.add_argument("--archive", type=Path, help="Use a local npm archive instead of downloading it.")
    build.add_argument("--integrity", help="Expected npm SHA-512 integrity for the archive.")
    destination = build.add_mutually_exclusive_group(required=True)
    destination.add_argument("--verify", action="store_true", help="Compare the rebuilt snapshot with the checkout.")
    destination.add_argument("--output", type=Path, help="Write the snapshot to a new directory for review.")
    destination.add_argument("--apply", action="store_true", help="Replace the snapshot in a clean checkout.")
    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            manifest, unexpected = check_snapshot(ASSETS, strict=args.strict)
            print(f"Checked {PACKAGE} {manifest['version']}: {len(manifest['files'])} files.")
            if unexpected:
                print(f"{len(unexpected)} local dist files are outside the snapshot and excluded from the bundle.")
        else:
            rebuild(args, ASSETS)
    except (OSError, ValueError, KeyError, tarfile.TarError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
