# Automated Reliability Test Bench

A JSON-driven framework for automated device reliability testing: instrument
abstraction, four-terminal (Kelvin) impedance sweeps, short-open-load (SOL)
compensation, and reference-based pass/fail reporting.

This is clean-room demo code with synthetic data, written for my GitHub
profile. It mirrors the architecture of the automated reliability bench I
built for my master's thesis at Fraunhofer EMFT (*Advanced Degradation
Modeling of Cu Wire in Packages Employing an Integrated Evaluation
Platform*), where a Zurich Instruments MFIA impedance analyser, a Keithley
switching matrix and a Keithley DMM6500 were controlled from Python with
JSON test definitions, followed by 100-hour environmental stress testing.
No employer code or data is included.

## Why this design

- **Instruments behind an interface.** The sequencer talks to an
  `ImpedanceAnalyser` protocol. In the lab that is a PyVISA/GPIB driver; in
  this demo it is a simulated device, so the whole flow runs anywhere.
- **Tests defined as data.** Frequencies, limits and DUT metadata live in a
  JSON file, so a new test plan needs no code change and every run is
  traceable to the exact plan that produced it.
- **Calibration before measurement.** Short, open and load standards are
  measured first and used to compensate fixture parasitics - the step that
  decides whether milliohm-level changes are real or fixture artefacts.
- **Verdicts, not just numbers.** Every sweep point is compared against
  reference limits and the run ends with a clear pass/fail summary.

## Run the demo

```bash
python3 examples/run_demo.py
python3 -m pytest tests/ -q   # or: python3 -m unittest discover tests
```

Example output:

```text
SOL compensation applied (short / open / 100 ohm load)
Swept 25 frequencies, 100 Hz - 1 MHz, four-terminal
Max |Z| deviation vs reference: 0.25 %
Verdict: PASS (25/25 points within +/-5 %)
Results written to results.csv
```

## Layout

```text
src/testbench.py     sequencer, SOL compensation, pass/fail evaluation
examples/plan.json   example JSON test plan
examples/run_demo.py end-to-end demo with a simulated analyser
tests/               unit tests for compensation and evaluation
```

## Skills shown

Python test automation, instrument control architecture (PyVISA/GPIB
pattern), four-terminal impedance measurement, SOL calibration/compensation,
JSON test definitions, traceable result logging.
