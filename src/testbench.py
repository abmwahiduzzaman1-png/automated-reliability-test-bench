"""Automated reliability test bench framework (demo).

Clean-room demo code with a simulated instrument. The structure mirrors a
real bench: an impedance analyser behind an interface, a JSON test plan,
short-open-load (SOL) compensation of fixture parasitics, four-terminal
impedance sweeps and reference-based pass/fail evaluation.
"""

from __future__ import annotations

import cmath
import csv
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


class ImpedanceAnalyser(Protocol):
    """Interface every analyser driver implements.

    In the lab this wraps a PyVISA/GPIB session (e.g. an MFIA or LCR meter);
    here a simulated device implements the same contract.
    """

    def measure(self, frequency_hz: float) -> complex:
        """Return measured impedance (ohm) at one frequency."""
        ...


class SimulatedAnalyser:
    """A DUT plus fixture parasitics, so SOL compensation has work to do.

    DUT model: series R-L (a bond-wire-like path). Fixture: series contact
    resistance/inductance and shunt capacitance - exactly what short, open
    and load standards are meant to remove.
    """

    def __init__(self, r_dut: float = 0.42, l_dut: float = 38e-9,
                 seed: int = 7) -> None:
        self.r_dut = r_dut
        self.l_dut = l_dut
        self.r_fixture = 0.055          # ohm, contact + leads
        self.l_fixture = 12e-9          # H
        self.c_fixture = 18e-12         # F, shunt to ground
        self._rng = random.Random(seed)
        self._standard: complex | None = None  # set when measuring a standard

    def connect_standard(self, impedance: complex | None) -> None:
        """Attach a calibration standard instead of the DUT (None = DUT)."""
        self._standard = impedance

    def _true_impedance(self, f: float) -> complex:
        if self._standard is not None:
            return self._standard
        return complex(self.r_dut, 2 * math.pi * f * self.l_dut)

    def measure(self, frequency_hz: float) -> complex:
        w = 2 * math.pi * frequency_hz
        z_true = self._true_impedance(frequency_hz)
        z_series = z_true + complex(self.r_fixture, w * self.l_fixture)
        y_shunt = complex(0.0, w * self.c_fixture)
        z_meas = z_series / (1 + y_shunt * z_series)
        noise = complex(self._rng.gauss(0, 2e-4), self._rng.gauss(0, 2e-4))
        return z_meas + noise


@dataclass
class SolCompensation:
    """One-port SOL error correction.

    With measured short (Zs), open (Zo) and load (Zl_meas, known Zl_true):
        Z_corrected = Zl_true * (Z_meas - Zs) / (Zl_meas - Zs)
                      * (Zo - Zl_meas) / (Zo - Z_meas)   ... standard form
    For the small parasitics here the full bilinear form is used.
    """

    z_short: complex
    z_open: complex
    z_load_meas: complex
    z_load_true: complex

    def correct(self, z_meas: complex) -> complex:
        a = (z_meas - self.z_short) / (self.z_load_meas - self.z_short)
        b = (self.z_open - self.z_load_meas) / (self.z_open - z_meas)
        return self.z_load_true * a * b


def calibrate(analyser: SimulatedAnalyser, frequency_hz: float,
              z_load_true: complex = 100 + 0j) -> SolCompensation:
    """Measure the three standards at one frequency."""
    analyser.connect_standard(0j)                 # short
    z_short = analyser.measure(frequency_hz)
    analyser.connect_standard(complex(1e12, 0))   # open (near-infinite)
    z_open = analyser.measure(frequency_hz)
    analyser.connect_standard(z_load_true)        # known load
    z_load_meas = analyser.measure(frequency_hz)
    analyser.connect_standard(None)               # back to the DUT
    return SolCompensation(z_short, z_open, z_load_meas, z_load_true)


@dataclass
class SweepPoint:
    frequency_hz: float
    z_measured: complex
    z_corrected: complex
    deviation_pct: float
    passed: bool


@dataclass
class TestPlan:
    dut_id: str
    frequencies_hz: list[float]
    reference_r_ohm: float
    reference_l_h: float
    limit_pct: float = 5.0

    @classmethod
    def from_json(cls, path: str | Path) -> "TestPlan":
        data = json.loads(Path(path).read_text())
        if "frequencies_hz" not in data:  # allow log-spaced definition
            start, stop, points = (data["f_start_hz"], data["f_stop_hz"],
                                   data["points"])
            ratio = (stop / start) ** (1 / (points - 1))
            data["frequencies_hz"] = [start * ratio ** i
                                      for i in range(points)]
        return cls(
            dut_id=data["dut_id"],
            frequencies_hz=data["frequencies_hz"],
            reference_r_ohm=data["reference"]["r_ohm"],
            reference_l_h=data["reference"]["l_h"],
            limit_pct=data.get("limit_pct", 5.0),
        )

    def reference_impedance(self, f: float) -> complex:
        return complex(self.reference_r_ohm, 2 * math.pi * f * self.reference_l_h)


@dataclass
class RunResult:
    plan: TestPlan
    points: list[SweepPoint] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(p.passed for p in self.points)

    @property
    def max_deviation_pct(self) -> float:
        return max(p.deviation_pct for p in self.points)

    def write_csv(self, path: str | Path) -> None:
        with open(path, "w", newline="") as fh:
            writer = csv.writer(fh)
            writer.writerow(["dut_id", "frequency_hz", "z_real_ohm",
                             "z_imag_ohm", "abs_z_ohm", "phase_deg",
                             "deviation_pct", "passed"])
            for p in self.points:
                writer.writerow([
                    self.plan.dut_id, f"{p.frequency_hz:.1f}",
                    f"{p.z_corrected.real:.6f}", f"{p.z_corrected.imag:.6f}",
                    f"{abs(p.z_corrected):.6f}",
                    f"{math.degrees(cmath.phase(p.z_corrected)):.3f}",
                    f"{p.deviation_pct:.3f}", p.passed,
                ])


def run_sweep(analyser: SimulatedAnalyser, plan: TestPlan) -> RunResult:
    """Calibrate per frequency, sweep the DUT, evaluate against reference."""
    result = RunResult(plan=plan)
    for f in plan.frequencies_hz:
        comp = calibrate(analyser, f)
        z_meas = analyser.measure(f)
        z_corr = comp.correct(z_meas)
        z_ref = plan.reference_impedance(f)
        deviation = abs(abs(z_corr) - abs(z_ref)) / abs(z_ref) * 100
        result.points.append(SweepPoint(
            frequency_hz=f, z_measured=z_meas, z_corrected=z_corr,
            deviation_pct=deviation, passed=deviation <= plan.limit_pct,
        ))
    return result
