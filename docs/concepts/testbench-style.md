<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Testbench project style

This is the recommended project layout, not a required class hierarchy. Put one
testbench family in `simulation/<name>/`, where `<name>` identifies an interface
or integration level.

```text
simulation/<name>/
  __init__.py
  config.py
  layout.py
  functional_model.py
  behavior_model.py
  scoreboard.py
  env.py
  test_pyuvm.py
  run_test.py
  coverage.py       # when coverage is enabled
```

Omit a layer that adds no useful boundary. Add focused files such as
`sequences.py`, `registers.py` or `memory.py` when one existing file would
otherwise gain a second responsibility.

## Dependency direction

```text
run_test.py  -> config.py
test_pyuvm.py -> env.py -> scoreboard.py -> behavior_model.py
                              |                  |
                              +-> layout.py      +-> functional_model.py
                                      ^
                                  config.py
```

Lower layers must not import higher layers. In particular, a functional model
must not import cocotb, pyuvm, agents, a scoreboard or a DUT handle.

## File ownership

| File | Responsibility |
| --- | --- |
| `config.py` | Immutable serialisable input values, HDL parameter metadata, parameter presets and intrinsic validation. |
| `layout.py` | Immutable derived formats, masks, dimensions and numeric ranges. |
| `functional_model.py` | Pure domain-value transformations. |
| `behavior_model.py` | Registers, modes, history and reset-visible state. Optional for a genuinely stateless component. |
| `scoreboard.py` | Packet/transaction adaptation and expectation creation. |
| `env.py` | Buses, BFMs, agents, models, connections and task lifecycle. |
| `test_pyuvm.py` | Contract-focused scenarios and common test lifecycle. |
| `run_test.py` | DUT, simulator, sources and resolved configuration. |
| `coverage.py` | Component-specific bins and sampling methods. |

In every `run_test.py`, `PROJECT_ROOT` is the directory containing that runner:

```python
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
```

Source and component paths are relative to `PROJECT_ROOT`; simulator builds,
logs and temporary generated files therefore remain with their owning test.

## Configuration rule

Resolve the configuration once before compiling or generating the DUT. Pass HDL
fields through `to_parameters()` and the complete resolved object through the
runtime environment. Restore it in cocotb with `load_test_config(TestConfig)`.

Never create a fallback `TestConfig()` in the running testbench. A fallback can
make Python interpret a different layout from the compiled HDL.

Keep optional named configurations in a project-local `PARAMETER_PRESETS`
mapping and pass it to the runner through `parameter_presets=`. The mapping
must contain `default`. Select another preset only for an ordinary run with
`--param-preset NAME`; matrix runs derive configurations from matrix domains.

## Lifecycle rule

For a pyuvm test (see the [introduction](pyuvm.md)), raise an objection, reset
the environment, run the scenario, drain all expectations and stop background
tasks in `finally`:

```python
async def run_phase(self):
    self.raise_objection()
    try:
        await self.env.reset()
        await self.body()
        await self.env.drain()
    finally:
        try:
            self.env.stop_tasks()
        finally:
            self.drop_objection()
```

## Review checklist

- Configuration inputs and derived layout are not mixed.
- Pure models can run in ordinary Python tests.
- Stateful models have an explicit reset contract.
- A scoreboard adapts protocols but does not implement the algorithm.
- One independent output stream has one expectation queue.
- Register writes reach the model in monitor acceptance order.
- Every started clock, BFM and monitor is stopped after success or failure.
- Test names describe contracts: reset, boundaries, concurrency and timing.
- The runner contains no stimulus or expected-result calculation.

The [repository walkthrough](../tutorial/index.md) explains the smaller
`examples/adder_coverage` testbench. Add these boundaries as their responsibilities become useful. The
[module map](architecture.md) shows how the library packages support them.
