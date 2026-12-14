import contextlib
import io
import os
import pathlib
import sys
import tempfile
import unittest

SIM = pathlib.Path(__file__).resolve().parents[1] / "simulator"
if str(SIM) not in sys.path:
    sys.path.insert(0, str(SIM))

from kernel_host import KernelHost  # noqa: E402
from pneuma_sim import run_script  # noqa: E402


class FramePersistenceTest(unittest.TestCase):
    def test_frame_survives_between_lines(self):
        host = KernelHost()
        host.boot()
        host.eval_line("sir superego")
        result = host.eval_line("qal 7 / 2")
        self.assertEqual(result.status, "fault")
        self.assertEqual(result.fault_kind, "inqisam")
        result = host.eval_line("qal 8 / 2")
        self.assertEqual(result.status, "ok")
        self.assertIn("qal 4", result.stdout)

    def test_ego_restores_signed_division(self):
        host = KernelHost()
        host.boot()
        host.eval_line("sir superego")
        host.eval_line("sir ego")
        result = host.eval_line("qal 7 / 2")
        self.assertEqual(result.status, "ok")
        self.assertIn("qal 3", result.stdout)

    def test_boot_starts_in_ego(self):
        host = KernelHost()
        host.boot()
        self.assertEqual(host.frame, "ego")
        result = host.eval_line("qal 7 / 2")
        self.assertEqual(result.status, "ok")


class ByteOrderMarkTest(unittest.TestCase):
    def test_line_with_bom_is_accepted(self):
        host = KernelHost()
        host.boot()
        result = host.eval_line("\ufeffkan bom pathos int = 4")
        self.assertEqual(result.status, "ok")

    def test_script_file_with_bom_runs(self):
        host = KernelHost()
        host.boot()
        handle, path = tempfile.mkstemp(suffix=".txt")
        os.close(handle)
        try:
            pathlib.Path(path).write_text(
                "\ufeffsir superego\nqal 7 / 2\nexit\n",
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit), contextlib.redirect_stdout(io.StringIO()):
                run_script(host, path)
        finally:
            os.unlink(path)
        self.assertEqual(len(host.last_output), 2)
        self.assertEqual(host.last_output[1].split(" ")[0], "fault")


if __name__ == "__main__":
    unittest.main()
