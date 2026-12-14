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


class JitShellTest(unittest.TestCase):
    def _boot(self):
        host = KernelHost()
        host.boot()
        return host

    def test_jit_persistent_state(self):
        host = self._boot()
        r1 = host.eval_line("kan x pathos int = 5")
        self.assertNotIsInstance(r1, Exception)
        self.assertEqual(r1.status, "ok")
        r2 = host.eval_line("x ~= x + 7")
        self.assertNotIsInstance(r2, Exception)
        r3 = host.eval_line("qal x")
        self.assertNotIsInstance(r3, Exception)
        self.assertIn("qal 12", r3.stdout)

    def test_shell_command_output_is_captured(self):
        host = self._boot()
        value, fault = host.call("agora_help", [])
        self.assertIsNone(fault)
        self.assertEqual(value, 0)
        self.assertIn("qal write <name> <body>", host.last_output)

    def test_jit_undefined_reports_error(self):
        host = self._boot()
        r = host.eval_line("qal unknown_symbol")
        self.assertIsInstance(r, Exception)


if __name__ == "__main__":
    unittest.main()
