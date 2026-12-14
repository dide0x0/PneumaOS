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


class BootTest(unittest.TestCase):
    def test_boot_banner(self):
        host = KernelHost()
        blocks = host.boot()
        joined = "\n".join(blocks)
        self.assertIn("ritual pneuma_boot ousia=mudir", joined)
        self.assertIn("PNEUMAOS 0.1", joined)
        self.assertIn("agora ready", joined)

    def test_all_modules_load_clean(self):
        host = KernelHost()
        blocks = host.boot()
        self.assertEqual(len(blocks), 6)
        for block in blocks:
            self.assertIn("nihaya clean", block)


if __name__ == "__main__":
    unittest.main()
