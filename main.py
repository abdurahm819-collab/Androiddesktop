#!/usr/bin/env python3
"""Extract AndroidDesktop.zip into the repository root without running its contents."""

from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ARCHIVE = Path(__file__).with_name("AndroidDesktop.zip")
DESTINATION = Path(__file__).resolve().parent
MAX_FILES = 10_000
MAX_UNCOMPRESSED_BYTES = 100 * 1024 * 1024


def main() -> None:
    if not ARCHIVE.is_file():
        raise SystemExit(f"Archive not found: {ARCHIVE}")

    total_size = 0
    extracted = 0
    root = DESTINATION.resolve()

    with ZipFile(ARCHIVE) as archive:
        members = archive.infolist()
        if len(members) > MAX_FILES:
            raise SystemExit(f"Archive contains too many entries ({len(members)}).")

        for member in members:
            # This archive stores its project beneath AndroidDesktop/; remove only
            # that leading directory so main.py and the project files land here.
            archive_path = PurePosixPath(member.filename)
            if archive_path.is_absolute() or ".." in archive_path.parts:
                raise SystemExit(f"Unsafe archive path: {member.filename!r}")
            parts = archive_path.parts
            if parts and parts[0] == "AndroidDesktop":
                parts = parts[1:]
            if not parts:
                continue

            target = root.joinpath(*parts).resolve()
            if target != root and root not in target.parents:
                raise SystemExit(f"Unsafe archive path: {member.filename!r}")

            total_size += member.file_size
            if total_size > MAX_UNCOMPRESSED_BYTES:
                raise SystemExit("Archive exceeds the 100 MiB extraction limit.")

            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as destination:
                while chunk := source.read(1024 * 1024):
                    destination.write(chunk)
            extracted += 1

    print(f"Extracted {extracted} files into {root}")


if __name__ == "__main__":
    main()
