#!/usr/bin/env python3
"""Loaf Achieved: A Flour-Dusted Robot's First Sourdough.

The shipped picture shows a flour-dusted tiny robot in an apron, one eye
squinting with pride, both arms hoisting a board that carries a huge
lopsided sourdough drooping off the edge. A tiny red victory flag stands
in the loaf, a tipped flour bag and flour footprints trail across the
counter, and the whole scene sits in a warm kitchen.

This program verifies the shipped entry.png (PNG signature, dimensions,
size, and SHA-256) and writes it atomically to /output/entry.png, falling
back to ./output/entry.png when /output is not writable. An optional first
command-line argument names an explicit output file path instead. The
write goes to a temporary file in the destination directory first; its
SHA-256 is re-checked after writing, and only then is it moved into place
with os.replace, so a failed or interrupted run never leaves a partial
entry.png behind.
"""

import hashlib
import os
import struct
import sys
import tempfile
from pathlib import Path

EXPECTED_SHA256 = (
    "bb9a72f09534dbc54773035d53bd400182d57fe9b04acbf440dadc17da9eeb8e"
)
MAX_BYTES = 1048576
MAX_DIMENSION = 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    return 1


def verify(source):
    """Check the shipped image; return (width, height, size) or raise."""
    if not source.is_file():
        raise ValueError(f"shipped image not found: {source}")

    data = source.read_bytes()
    size = len(data)

    if size > MAX_BYTES:
        raise ValueError(f"image is {size} bytes, over the {MAX_BYTES}-byte limit")
    if len(data) < 24 or not data.startswith(PNG_SIGNATURE):
        raise ValueError("image does not start with a PNG signature")
    if data[12:16] != b"IHDR":
        raise ValueError("first PNG chunk is not IHDR")

    width, height = struct.unpack(">II", data[16:24])
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        raise ValueError(
            f"image is {width}x{height}, over the "
            f"{MAX_DIMENSION}x{MAX_DIMENSION} limit"
        )

    digest = hashlib.sha256(data).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError(
            f"sha256 mismatch: expected {EXPECTED_SHA256}, got {digest}"
        )

    return width, height, size


def copy_to(source, destination):
    """Copy source to destination atomically, verifying the bytes written.

    The image is written to a temporary file in the destination directory,
    flushed to disk, and re-hashed; only if the temporary file's SHA-256
    matches the expected digest is it moved over the destination with
    os.replace (atomic on the same filesystem). On any failure the
    temporary file is removed and the destination is left untouched.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)

    handle = tempfile.NamedTemporaryFile(
        mode="wb",
        dir=destination.parent,
        prefix=f".{destination.name}.",
        suffix=".tmp",
        delete=False,
    )
    temp_path = Path(handle.name)
    try:
        with handle:
            with source.open("rb") as shipped:
                while True:
                    chunk = shipped.read(65536)
                    if not chunk:
                        break
                    handle.write(chunk)
            handle.flush()
            os.fsync(handle.fileno())

        digest = hashlib.sha256(temp_path.read_bytes()).hexdigest()
        if digest != EXPECTED_SHA256:
            raise OSError(
                f"written copy failed verification: expected "
                f"{EXPECTED_SHA256}, got {digest}"
            )

        # NamedTemporaryFile creates the file mode 0600; make the result
        # readable like a normally written output file before moving it.
        temp_path.chmod(0o644)
        os.replace(temp_path, destination)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def main(argv):
    source = Path(__file__).resolve().parent / "entry.png"

    try:
        width, height, size = verify(source)
    except (OSError, ValueError) as exc:
        return fail(str(exc))

    if len(argv) > 1:
        destination = Path(argv[1])
        try:
            copy_to(source, destination)
        except OSError as exc:
            return fail(f"could not write {destination}: {exc}")
    else:
        destination = Path("/output/entry.png")
        try:
            copy_to(source, destination)
        except OSError:
            destination = Path.cwd() / "output" / "entry.png"
            try:
                copy_to(source, destination)
            except OSError as exc:
                return fail(f"could not write {destination}: {exc}")

    print(f"wrote {destination} ({width}x{height}, {size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
