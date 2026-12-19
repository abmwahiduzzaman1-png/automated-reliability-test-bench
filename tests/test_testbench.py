import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from testbench import SimulatedAnalyser, TestPlan, calibrate, run_sweep  # noqa: E402


class TestSolCompensation(unittest.TestCase):
    def test_compensation_recovers_dut(self):
        analyser = SimulatedAnalyser()
        comp = calibrate(analyser, 100_000)
        z_corr = comp.correct(analyser.measure(100_000))
        # True DUT: 0.42 ohm + jw*38nH at 100 kHz
        self.assertAlmostEqual(z_corr.real, 0.42, delta=0.01)
        self.assertAlmostEqual(z_corr.imag, 0.0239, delta=0.01)

    def test_uncompensated_is_worse(self):
        analyser = SimulatedAnalyser()
        z_raw = analyser.measure(100_000)
        self.assertGreater(abs(z_raw.real - 0.42), 0.03)  # fixture R visible


class TestSweep(unittest.TestCase):
    def test_demo_plan_passes(self):
        plan = TestPlan.from_json(
            Path(__file__).resolve().parents[1] / "examples" / "plan.json")
        result = run_sweep(SimulatedAnalyser(), plan)
        self.assertEqual(len(result.points), 25)
        self.assertTrue(result.passed)
        self.assertLess(result.max_deviation_pct, plan.limit_pct)


if __name__ == "__main__":
    unittest.main()
