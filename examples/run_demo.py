"""End-to-end demo: SOL calibration, sweep, pass/fail, CSV log."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from testbench import SimulatedAnalyser, TestPlan, run_sweep  # noqa: E402

here = Path(__file__).resolve().parent
plan = TestPlan.from_json(here / "plan.json")
result = run_sweep(SimulatedAnalyser(), plan)
result.write_csv(here / "results.csv")

print("SOL compensation applied (short / open / 100 ohm load)")
print(f"Swept {len(result.points)} frequencies, "
      f"{plan.frequencies_hz[0]:.0f} Hz - {plan.frequencies_hz[-1] / 1e6:.0f} MHz, "
      "four-terminal")
print(f"Max |Z| deviation vs reference: {result.max_deviation_pct:.2f} %")
n_pass = sum(p.passed for p in result.points)
print(f"Verdict: {'PASS' if result.passed else 'FAIL'} "
      f"({n_pass}/{len(result.points)} points within +/-{plan.limit_pct:.0f} %)")
print("Results written to results.csv")
