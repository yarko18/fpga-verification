// Copyright 2026 Yaroslav Mariukha
// SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

// 8-bit adder with overflow detection
module adder (
    input  wire       clk,
    input  wire       reset_n,

    input  wire [7:0] a,
    input  wire [7:0] b,
    output reg  [7:0] sum,
    output reg        overflow
);

    wire [7:0]  next_sum;
    wire        next_overflow;

    assign next_sum = a + b;
    assign next_overflow = (a[7] == b[7]) && (a[7] != next_sum[7]);

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            sum      <= '0;
            overflow <= 1'b0;
        end else begin
            sum      <= next_sum;
            overflow <= next_overflow;
        end
    end

endmodule
