<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Build a complete testbench

This tutorial builds a small project you can run and change. The DUT is a
parameterized registered adder. We will separate the arithmetic model from
simulation timing, share one configuration between Python and HDL, and run
the same test at several widths.

Read the [quickstart](../getting-started/quickstart.md) first. Use an activated
environment with the package and Verilator installed. No Quartus installation
or pyuvm knowledge is needed.

## 1. State the contract

On every rising edge outside reset, the DUT samples `a` and `b`.
It produces their sum modulo `2**DATA_WIDTH` and a signed-overflow flag.
The active-low reset clears both outputs. A width must be at least two bits.

Signed overflow is different from an unsigned carry: adding two positive
signed values can produce a negative signed result even without a carry
beyond the word width.

## 2. Create the project

Create these files in a new directory. All file contents are given below.

```text
adder_lab/
  src/
    adder.sv
  simulation/
    config.py
    functional_model.py
    test_adder.py
    run_test.py
```

This small project uses local Python modules. A package hierarchy becomes
useful when several testbench families share code.

### `src/adder.sv`

The RTL below is included directly from the repository's parameterized example.

```systemverilog
--8<-- "examples/adder_coverage/src/adder.sv"
```

### `simulation/config.py`

`ComponentConfig` carries values to both the host runner and the Python
test inside simulation. `hdl_parameter` marks the field that must also reach
HDL elaboration. The frozen dataclass prevents accidental changes after resolution.

```python
from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    data_width: int = hdl_parameter(
        8, name="DATA_WIDTH", values=(4, 8, 12),
    )

    def __post_init__(self):
        if self.data_width < 2:
            raise ValueError("data_width must be at least 2")


PARAMETER_PRESETS = {
    "default": TestConfig,
    "wide": lambda: TestConfig(data_width=12),
}
```

The `values` tuple describes the configurations to explore later. It does
not change an ordinary run. Presets are named choices for individual runs.

### `simulation/functional_model.py`

A reference model expresses the contract without simulator handles or clocks.
Here we calculate signed overflow by checking the mathematical result against
the signed range, independently of the RTL's sign-bit expression.

```python
def predict_add(a, b, width):
    if width < 2:
        raise ValueError("width must be at least 2")
    modulus = 1 << width
    if not (0 <= a < modulus and 0 <= b < modulus):
        raise ValueError("operands must be raw words of the selected width")

    sign_bit = 1 << (width - 1)
    signed_a = a - modulus if a & sign_bit else a
    signed_b = b - modulus if b & sign_bit else b
    signed_sum = signed_a + signed_b
    overflow = not (-sign_bit <= signed_sum < sign_bit)
    return (a + b) & (modulus - 1), overflow


assert predict_add(10, 11, 8) == (21, False)
assert predict_add(127, 1, 8) == (128, True)
assert predict_add(255, 1, 8) == (0, False)
```

You can run this file with ordinary Python. Those three assertions check
ordinary addition, positive overflow, and `-1 + 1`.

### `simulation/test_adder.py`

The test owns simulation timing. It restores the configuration supplied by
the runner and uses it to choose valid operands at every width.

```python
from random import Random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from fpga_verification.sim import (
    exhaustive, load_test_config, parameter_matrix,
)
from config import TestConfig
from functional_model import predict_add


@parameter_matrix(vary=("data_width",), strategy=exhaustive())
@cocotb.test()
async def test_addition(dut):
    cfg = load_test_config(TestConfig)
    width = cfg.data_width
    assert len(dut.a) == width
    mask = (1 << width) - 1
    sign_bit = 1 << (width - 1)
    rng = Random(cocotb.RANDOM_SEED)

    dut.reset_n.value = 0
    dut.a.value = 0
    dut.b.value = 0
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    try:
        await ClockCycles(dut.clk, 2)
        await ReadOnly()
        assert int(dut.sum.value) == 0
        assert int(dut.overflow.value) == 0

        await FallingEdge(dut.clk)
        dut.reset_n.value = 1
        cases = [
            (0, 0),
            (sign_bit - 1, 1),
            (sign_bit, mask),
            (mask, 1),
            (mask, mask),
        ]
        cases.extend(
            (rng.randrange(mask + 1), rng.randrange(mask + 1))
            for _ in range(50)
        )
        for index, (a, b) in enumerate(cases):
            await FallingEdge(dut.clk)
            dut.a.value = a
            dut.b.value = b
            expected = predict_add(a, b, width)

            await RisingEdge(dut.clk)
            await ReadOnly()
            observed = (
                int(dut.sum.value),
                bool(int(dut.overflow.value)),
            )
            assert observed == expected, (
                f"case={index}, width={width}, a={a}, b={b}, "
                f"expected={expected}, observed={observed}"
            )

        # Reset after real activity as well as at startup.
        await FallingEdge(dut.clk)
        dut.reset_n.value = 0
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.sum.value) == 0
        assert int(dut.overflow.value) == 0
    finally:
        clock_task.cancel()
```

The `@cocotb.test()` decorator makes the coroutine discoverable. The
`@parameter_matrix` decorator adds exploration metadata; it is inactive in
an ordinary run. Decorator order matters: put matrix metadata above the
cocotb decorator as shown.

<!-- DIAGRAM: adder-timing — mark input writes at falling edges, sampling at
rising edges, and output comparison in ReadOnly; include active-low reset. -->

A passing comparison checks one sampled addition. This DUT has no handshake,
so every rising edge outside reset samples inputs. For a streaming interface,
[observe accepted transfers](../concepts/checking.md) before predicting results.

### `simulation/run_test.py`

The runner chooses the files and top-level names. It does not generate stimulus.

```python
from pathlib import Path

from fpga_verification.sim.runners import run_rtl_test
from config import PARAMETER_PRESETS


if __name__ == "__main__":
    run_rtl_test(
        project_root=Path(__file__).resolve().parent,
        sources=("../src",),
        python_paths=(".",),
        hdl_toplevel="adder",
        test_module="test_adder",
        parameter_presets=PARAMETER_PRESETS,
    )
```

## 3. Run one configuration

From `adder_lab/`:

```bash
cd simulation
python functional_model.py
SIM=verilator python run_test.py --seed 12345
python run_test.py --param-preset wide --seed 12345
```

The first simulation uses eight-bit operands. The preset run uses twelve bits.
Both Python and HDL receive the same resolved width. Do not construct a fresh
default `TestConfig()` inside the test: that would silently disagree with
the preset.

The test checks startup reset, five directed additions, fifty seeded random
additions, and reset after activity. It does not prove asynchronous reset
timing between edges or every possible operand pair.

## 4. Explore all declared widths

From the same directory:

```bash
python run_test.py --matrix --plan
python run_test.py --matrix --seed 12345
```

The plan selects three configurations: four, eight, and twelve bits.
Each requires a separate HDL build. Do not combine `--matrix` with
`--param-preset`; the matrix already chooses the configurations.

See [parameter matrices](../concepts/config-and-matrix.md) for legality rules,
larger domains, parallel workers, and saved results.

## 5. Extend the test deliberately

Add a separate reset-release test that proves useful work resumes after reset.
Then add cases around both signed limits. Keep these cases width-aware.

For coverage, work through the repository's
[parameterized adder example](../examples/index.md#configuration-and-coverage).
For more architecture, continue with
[choosing useful tests](../concepts/test-design.md) and
[separating responsibilities](../concepts/architecture.md).
