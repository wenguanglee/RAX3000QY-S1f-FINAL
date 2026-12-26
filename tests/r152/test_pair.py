"""Synthetic UBI and sysupgrade pairs. No real firmware or external network required."""
from pathlib import Path
from unittest.mock import patch
import io
import json
import struct
import sys
import tarfile
import tempfile
import unittest
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
import r152_verify as v

def layer(prefix, kind, chunk):
    data=prefix+chunk
    return data+struct.pack(">4sIB3sI",b"FWx0",zlib.crc32(data)^0xffffffff,kind,bytes(3),len(chunk)+16)

def fixture(profile,control=b"BOARD=cmcc_rax3000q\n"):
    layout=v.PROFILES[profile]
    k=b"\xd0\x0d\xfe\xed"+bytes(3474680-4)
    r=bytearray(10499072 if profile=="base" else 10976256)
    r[:4]=b"hsqs"
    struct.pack_into("<Q",r,40,len(r)-31)
    r=bytes(r)
    buf=io.BytesIO()
    with tarfile.open(fileobj=buf,mode="w:") as tf:
        directory=tarfile.TarInfo(v.PREFIX)
        directory.type=tarfile.DIRTYPE
        tf.addfile(directory)
        for name,data in (("CONTROL",control),("kernel",k),("root",r)):
            m=tarfile.TarInfo(v.PREFIX+name)
            m.size=len(data)
            tf.addfile(m,io.BytesIO(data))
    meta=bytes(8)+json.dumps(dict(supported_devices=["cmcc,rax3000q"],compat_version="1.0")).encode()
    image=layer(layer(buf.getvalue(),1,meta),0,b"opaque-test-record")
    table=bytearray(3*172)
    for j,(name,size) in enumerate(zip((b"kernel",b"rootfs",b"rootfs_data"),(*layout[:2],9))):
        b=j*172
        struct.pack_into(">I",table,b,size)
        table[b+12]=1
        table[b+144]=int(j==2)
        table[b+16:b+16+len(name)]=name
    factory=bytearray()
    for vol,n,data in [(0x7fffefff,2,table),(0,layout[0],k),(1,layout[1],r)]:
        for idx in range(n):
            block=bytearray(v.PEB)
            block[:4]=b"UBI#"
            struct.pack_into(">II",block,16,2048,4096)
            block[2048:2052]=b"UBI!"
            block[2053]=1
            struct.pack_into(">II",block,2056,vol,idx)
            chunk=data if vol==0x7fffefff else data[idx*v.LEB:(idx+1)*v.LEB]
            block[4096:4096+len(chunk)]=chunk
            factory.extend(block)
    return image,factory,k,r

class Pair(unittest.TestCase):
    def test_profiles(self):
        with tempfile.TemporaryDirectory() as d, patch.object(v,"scripts",return_value=v.PINS):
            f,p=Path(d)/"f",Path(d)/"s"
            for name,layout in v.PROFILES.items():
                data,fac,k,r=fixture(name)
                f.write_bytes(fac)
                p.write_bytes(data)
                out=v.verify_pair(f,p,name)
                self.assertEqual(tuple(out["projected_layout"]),layout)
                self.assertFalse(out["signature_verified"] or out["deployment_approved"])
                self.assertTrue(out["factory_payload_match"])
                self.assertEqual(out["root_bytes"],len(r))
                self.assertEqual(out["kernel_bytes"],len(k))
                self.assertTrue(out["metadata"]["signature_present"])

    def test_bad_factory(self):
        data,fac,k,r=fixture("plus")
        for idx in (0,2048,4096+3,v.PEB+4096+144,v.PEB+4096+172+12,
                    2*v.PEB+4096,30*v.PEB+4096,31*v.PEB+2063):
            with self.subTest(index=idx), self.assertRaises(ValueError):
                fac[idx]^=1
                try:
                    v.factory_compare(fac,k,r,len(r)-31,v.PROFILES["plus"])
                finally:
                    fac[idx]^=1

    def test_drift_and_board(self):
        for p in ((28,84,"base"),(28,87,"base"),(27,87,"plus"),(28,88,"plus"),(28,117,"plus")):
            with self.assertRaises(ValueError):
                v.projected(p[0]*v.LEB,p[1]*v.LEB,p[2])
        with self.assertRaises(ValueError):
            v.parse_tar(fixture("base",b"BOARD=some-other-board\n")[0])

    def test_actual_file_pins(self):
        root=Path(__file__).resolve().parents[2]
        for rel,expected in v.PINS.items():
            self.assertEqual(v.digest((root/"source/files"/rel).read_bytes()),expected)
        pre=(root/"scripts/r139-precheck.sh").read_text()
        self.assertIn(v.PINS["lib/upgrade/platform.sh"]+"  source/files/lib/upgrade/platform.sh",pre)
        self.assertNotIn(v.OLD,pre)

if __name__=="__main__":
    unittest.main(verbosity=2)
