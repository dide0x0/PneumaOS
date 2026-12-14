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


class SchedulerTest(unittest.TestCase):
    def _boot(self):
        host = KernelHost()
        host.boot()
        return host

    def test_no_task_tick_returns_zero(self):
        host = self._boot()
        val, fault = host.call("sched_tick", [])
        self.assertIsNone(fault)
        self.assertEqual(val, 0)

    def test_spawn_and_ticks_until_reap(self):
        host = self._boot()
        val, fault = host.spawn(1, 3)
        self.assertIsNone(fault)
        self.assertEqual(val, 1)
        v1, f1 = host.call("sched_tick", [])
        self.assertIsNone(f1)
        self.assertEqual(v1, 1)
        v2, f2 = host.call("sched_tick", [])
        self.assertIsNone(f2)
        self.assertEqual(v2, 2)
        v3, f3 = host.call("sched_tick", [])
        self.assertIsNone(v3)
        self.assertEqual(f3.kind, "iflas")

    def test_respawn_after_reap(self):
        host = self._boot()
        host.spawn(1, 2)
        host.call("sched_tick", [])
        _, fault = host.call("sched_tick", [])
        self.assertEqual(fault.kind, "iflas")
        val, fault = host.spawn(2, 5)
        self.assertIsNone(fault)
        self.assertEqual(val, 1)
        v, f = host.call("sched_tick", [])
        self.assertIsNone(f)
        self.assertEqual(v, 1)


if __name__ == "__main__":
    unittest.main()
