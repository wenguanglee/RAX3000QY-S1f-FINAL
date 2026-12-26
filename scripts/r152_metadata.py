#!/usr/bin/env python3
"""Read OpenWrt fwtool tails for CMCC RAX3000Q sysupgrade images on the host.

Format references: https://lxr.openwrt.org/source/fwtool/{fwimage.h,fwtool.c,crc32.h}
The signature layer is opaque. CRC success provides no proof of authenticity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zlib

_BOARD = "cmcc,rax3000q"
_TRAILER = struct.Struct(">4sIB3sI")
_SIG, _INFO = 0, 1
_HEADER = bytes(8)
_MAX_IMAGE = 32 * 1024 * 1024


def _need(ok, reason):
    if not ok:
        raise ValueError(reason)


def _read_layer(image, end):
    offset = end - _TRAILER.size
    _need(offset > 0, "fwtool_short_trailer")
    magic, crc, kind, pad, size = _TRAILER.unpack_from(image, offset)
    _need(magic == b"FWx0", "fwtool_magic")
    _need(kind in (_SIG, _INFO) and pad == bytes(3), "fwtool_type_or_padding")
    start = end - size
    limit = 1024 if kind == _SIG else len(_HEADER) + 30 * 1024
    _need(start > 0 and 0 < offset - start <= limit, "fwtool_length")
    # The checksum covers the entire prefix ending just before this trailer.
    # The fwtool CRC register has no final XOR. zlib applies that XOR.
    expected = zlib.crc32(memoryview(image)[:offset]) ^ 0xffffffff
    _need(crc == expected, "fwtool_crc")
    return kind, start, image[start:offset]


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _need(key not in result, "duplicate_metadata_field")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("invalid_json_constant")


def inspect_image(image: bytes) -> dict:
    """Read one INFO layer with an optional outer SIGNATURE. Errors raise ValueError."""
    _need(isinstance(image, bytes) and 0 < len(image) <= _MAX_IMAGE, "image_type_or_size")
    end = len(image)
    kind, start, chunk = _read_layer(image, end)
    signed = kind == _SIG
    if signed:
        end = start
        kind, start, chunk = _read_layer(image, end)
    _need(kind == _INFO, "fwtool_expected_info")
    _need(start < _TRAILER.size or image[start - _TRAILER.size:start - 12] != b"FWx0",
          "fwtool_extra_layer")
    _need(chunk.startswith(_HEADER), "fwtool_info_header")
    try:
        doc = json.loads(chunk[len(_HEADER):].decode("utf-8"),
                         object_pairs_hook=_unique, parse_constant=_invalid_constant)
    except (ValueError, RecursionError):
        raise ValueError("fwtool_metadata_json") from None
    _need(isinstance(doc, dict), "fwtool_metadata_object")
    _need(doc.get("supported_devices") == [_BOARD], "fwtool_supported_devices")
    compat = doc.get("compat_version", "1.0")
    _need(isinstance(compat, str) and re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}", compat),
          "fwtool_compat_version")
    return {
        "supported_devices": [_BOARD],
        "compat_version": compat,
        "compat_version_source": "explicit" if "compat_version" in doc else "default",
        "metadata_crc_ok": True,
        "signature_present": signed,
        "signature_crc_ok": True if signed else None,
        "signature_verified": False,
        "payload_bytes": start,
        "metadata_layer_bytes": end - start,
        "signature_layer_bytes": len(image) - end,
    }


def _read_file(path):
    st = path.lstat()
    _need(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= _MAX_IMAGE, "file_type_or_size")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        _need(os.path.samestat(st, os.fstat(f.fileno())), "file_changed")
        data = f.read(_MAX_IMAGE + 1)
    _need(len(data) == st.st_size, "file_changed")
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path)
    ap.add_argument("--sha256", help="pin the expected whole-file SHA256 before parsing")
    args = ap.parse_args()
    try:
        data = _read_file(args.image)
        digest = hashlib.sha256(data).hexdigest()
        if args.sha256 is not None:
            _need(args.sha256.lower() == digest, "image_digest_mismatch")
        info = inspect_image(data)
    except OSError:
        print("R152_METADATA_ERROR file_read", file=sys.stderr)
        return 2
    except ValueError as exc:
        print("R152_METADATA_ERROR", exc, file=sys.stderr)
        return 2
    print(json.dumps(dict(info, image_sha256=digest), sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
