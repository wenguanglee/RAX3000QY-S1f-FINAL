"""Offline fwtool tail fixtures. The simulated signature layer contains no keys."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from r152_metadata import inspect_image  # noqa: E402

BOARD = "cmcc,rax3000q"
BASE = b"payload" + bytes(10240 - len("payload"))
DOC = {"metadata_version": "1.1", "compat_version": "1.0",
       "supported_devices": [BOARD], "version": {"dist": "ImmortalWrt",
       "version": "21.02-SNAPSHOT", "revision": "r20123-e1ea5628d4-s1f-r99",
       "target": "ipq50xx/arm", "board": "cmcc_rax3000q"}}


def reference_crc(prefix):
    # Independent bit-wise CRC calculation for tiny fixtures, no zlib.
    value = 0xffffffff
    for char in prefix:
        value ^= char
        for _ in range(8):
            value = (value >> 1) ^ (0xedb88320 if value & 1 else 0)
    return value


def layer(before, kind, data):
    body = before + data
    return body + struct.pack(">4sIB3sI", b"FWx0", reference_crc(body), kind,
                              bytes(3), len(data) + 16)


def meta(doc=DOC, before=BASE):
    body = json.dumps(doc, separators=(",", ":")).encode()
    return layer(before, 1, bytes(8) + body + b"\n")


def corrupt(blob, pos):
    buf = bytearray(blob)
    buf[pos] ^= 1
    return bytes(buf)


class Metadata(unittest.TestCase):
    def test_common_layers(self):
        self.assertEqual(reference_crc(b"123456789"), 0x340bc6d9)
        plain = meta()
        data = layer(plain, 0, bytes(516))
        out = inspect_image(data)
        self.assertEqual(out["supported_devices"], [BOARD])
        self.assertEqual(out["compat_version"], "1.0")
        self.assertEqual(out["compat_version_source"], "explicit")
        self.assertEqual(out["payload_bytes"], len(BASE))
        self.assertEqual(out["metadata_layer_bytes"], len(plain) - len(BASE))
        self.assertEqual(out["signature_layer_bytes"], 532)
        self.assertTrue(out["metadata_crc_ok"] and out["signature_crc_ok"])
        self.assertTrue(out["signature_present"])
        self.assertFalse(out["signature_verified"])
        self.assertNotIn("ImmortalWrt", json.dumps(out))

    def test_default_and_explicit(self):
        doc = dict(DOC)
        del doc["compat_version"]
        out = inspect_image(meta(doc))
        self.assertEqual(out["compat_version_source"], "default")
        self.assertEqual(out["compat_version"], "1.0")
        self.assertFalse(out["signature_present"] or out["signature_verified"])
        self.assertIsNone(out["signature_crc_ok"])
        self.assertEqual(out["signature_layer_bytes"], 0)
        self.assertEqual(inspect_image(meta(dict(doc, compat_version="1.2")))["compat_version"], "1.2")
        for bad in (None, False, 1, " 1.0", "1.0x", "1"):
            with self.assertRaises(ValueError):
                inspect_image(meta(dict(doc, compat_version=bad)))

    def test_board_identity(self):
        for boards in (None, [], BOARD, [BOARD.upper()], [BOARD+"y"], ["cmcc_rax3000q"],
                       ["another",BOARD], [BOARD,BOARD]):
            with self.assertRaises(ValueError):
                inspect_image(meta(dict(DOC, supported_devices=boards)))

    def test_layer_check(self):
        plain = meta()
        data = layer(plain, 0, bytes(516))
        bad_inner = layer(corrupt(plain, -12), 0, bytes(516))
        for bad in (b"", b"FWx0", data[:-1], data + b"x", plain[:-16],
                    corrupt(plain, 1), corrupt(data, -17), bad_inner,
                    corrupt(plain, -16), corrupt(plain, -8), corrupt(plain, -5),
                    plain[:-4] + bytes(4), plain[:-4] + bytes([255])*4,
                    layer(plain, 2, b"x"), layer(data, 0, b"x"), meta(before=plain),
                    layer(plain, 0, b""), layer(plain, 0, bytes(1025)),
                    layer(BASE, 1, bytes(8) + b"x"*30721)):
            with self.assertRaises(ValueError):
                inspect_image(bad)

    def test_info_header_and_json(self):
        body = json.dumps(DOC).encode()
        with self.assertRaises(ValueError):
            inspect_image(layer(BASE, 1, bytes([1])+bytes(7)+body))
        for bad in (b"{}", b"", b"[]", b"\xff", b"garbage", body+b"!",
                    body[:-1]+b',"compat_version":"1.0"}', body[:-1]+b',"value":NaN}'):
            with self.assertRaises(ValueError):
                inspect_image(layer(BASE, 1, bytes(8)+bad))

    def test_cli_digest_and_no_mutation(self):
        data = meta()
        digest = hashlib.sha256(data).hexdigest()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "fixture.bin"
            path.write_bytes(data)
            cmd = [sys.executable, "-B", str(SCRIPTS / "r152_metadata.py")]
            ok = subprocess.run(cmd+[str(path), "--sha256", digest], capture_output=True, check=True)
            self.assertEqual(json.loads(ok.stdout)["image_sha256"], digest)
            link = path.with_name("link")
            link.symlink_to(path)
            for src, expected in [(path, "f"*64), (link, digest)]:
                bad = subprocess.run(cmd+[str(src), "--sha256", expected], capture_output=True)
                self.assertEqual(bad.returncode, 2)
                self.assertNotIn(str(path).encode(), bad.stderr)
            self.assertEqual(path.read_bytes(), data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
