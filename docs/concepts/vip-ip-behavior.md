<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# VIP IP behavior

This is the common target behavior for IPs that process Avalon-ST Video
packets. Use the diagram and equivalent pseudocode as the contract for RTL
and reference models. The library does not implement this FSM automatically.

## Processing flow

`GO` requests processing; `STATUS` marks the active processing interval.
The optional admission path waits for pending input and GO before setting
STATUS. USER and CONTROL keep the IP active; VIDEO completion ends the interval.

![VIP IP processing flow with optional GO/STATUS control](../media/vip-ip-behavior.drawio::Page-1)

| Common GO/STATUS control | After reset and after the last VIDEO line |
| --- | --- |
| Enabled | Enter `SET_STATUS_0`, wait for input and GO, then set STATUS to 1. |
| Disabled | Enter `WAIT_INPUT_ACTIVE` directly. |

An IP can have its own control registers even when common GO/STATUS control
is disabled. Reset restarts the applicable path from any state.

??? note "FSM pseudocode (GOTO)"

    This is the flow with common GO/STATUS control enabled. Without it, replace
    `RESET → START` and `CHECK_LAST_LINE → SET_STATUS_0` (when `LastLine`) with
    transitions to `WAIT_INPUT_ACTIVE`. The other transitions stay the same.

    ```text
    RESET:
        GOTO START

    START:
        GOTO SET_STATUS_0

    SET_STATUS_0:
        STATUS = 0
        GOTO WAIT_INPUT_IDLE

    WAIT_INPUT_IDLE:
        IF PendingInputVideo:
            GOTO WAIT_GO
        ELSE:
            GOTO WAIT_INPUT_IDLE

    WAIT_GO:
        IF GO == 1:
            GOTO SET_STATUS_1
        ELSE:
            GOTO WAIT_GO

    SET_STATUS_1:
        STATUS = 1
        GOTO WAIT_INPUT_ACTIVE

    WAIT_INPUT_ACTIVE:
        IF PendingInputVideo:
            GOTO EVALUATE_INPUT
        ELSE:
            GOTO WAIT_INPUT_ACTIVE

    EVALUATE_INPUT:
        CASE PacketType:
            USER:    GOTO USER_PACKET
            CONTROL: GOTO CONTROL_PACKET
            VIDEO:   GOTO PROCESS_LINE

    USER_PACKET:
        ServiceOrDiscardUserPacket()
        GOTO WAIT_INPUT_ACTIVE

    CONTROL_PACKET:
        UpdateFrameInformation()
        GOTO WAIT_INPUT_ACTIVE

    PROCESS_LINE:
        ProcessInputLineAndGenerateOutputLine()
        GOTO CHECK_LAST_LINE

    CHECK_LAST_LINE:
        IF LastLine:
            GOTO SET_STATUS_0
        ELSE:
            GOTO WAIT_NEXT_LINE

    WAIT_NEXT_LINE:
        WaitForNextLine()
        GOTO PROCESS_LINE
    ```

`PendingInputVideo` means input is available; packet type is determined later
and can be USER, CONTROL, or VIDEO. The FSM specifies ordering, not clocks per
state. Each IP must define input availability and last-line completion,
including backpressure and malformed-frame recovery, before exact timing can
be checked.

## What to check

- GO alone must not set STATUS without pending input.
- Clearing GO during active processing must not interrupt the current frame.
- Frame completion clears STATUS even if GO remains 1.
- Waiting for GO is a stall, not `VIPResult.drop()`.

For VIDEO before CONTROL and malformed payloads, follow the separate
[packet prediction rules](modeling.md#malformed-input-and-partial-predictions).

## Model responsibilities

| Model | Responsibility |
| --- | --- |
| Functional model | Pixel and line calculations. |
| Behavior model | Processing transitions, packet decisions, and when STATUS changes. |
| Register model | Register values, reset defaults, accepted writes, and read predictions. |

When a separate register model is used, it owns register values once: the
behavior model reads GO and updates STATUS through it. Software writes cannot
change read-only STATUS. The scoreboard routes events and compares predictions.

A complete-packet `process_video_packet()` callback is enough for payload
prediction, but not for GO/STATUS timing. The behavior model also needs input
availability, accepted register writes, frame completion, and reset events;
it should not access DUT signals or wait for clocks itself.
