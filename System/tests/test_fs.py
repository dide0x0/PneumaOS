import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2] / "NafsLogos"
SIMDIR = pathlib.Path(__file__).resolve().parents[1] / "simulator"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SIMDIR) not in sys.path:
    sys.path.insert(0, str(SIMDIR))

from kernel_host import KernelHost


class FsTest(unittest.TestCase):
    def _boot(self):
        host = KernelHost()
        host.boot()
        return host

    def test_write_read(self):
        host = self._boot()
        val, fault = host.call("fs_write", ["a.txt", "hello"])
        self.assertIsNone(fault)
        self.assertEqual(val, 1)
        val, fault = host.call("fs_read", ["a.txt"])
        self.assertIsNone(fault)
        self.assertEqual(val, "hello")

    def test_write_update(self):
        host = self._boot()
        host.call("fs_write", ["a.txt", "v1"])
        val, fault = host.call("fs_write", ["a.txt", "v2"])
        self.assertIsNone(fault)
        self.assertEqual(val, 2)
        val, _ = host.call("fs_read", ["a.txt"])
        self.assertEqual(val, "v2")

    def test_fs_full(self):
        host = self._boot()
        host.call("fs_write", ["a", "1"])
        host.call("fs_write", ["b", "2"])
        val, fault = host.call("fs_write", ["c", "3"])
        self.assertIsNone(val)
        self.assertEqual(fault.kind, "iflas")

    def test_read_missing(self):
        host = self._boot()
        val, fault = host.call("fs_read", ["none"])
        self.assertIsNone(fault)
        self.assertEqual(val, "")


if __name__ == "__main__":
    unittest.main()
