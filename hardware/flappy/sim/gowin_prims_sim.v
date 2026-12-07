`timescale 1ns/1ps
// Simulation-only stand-ins for the two Gowin primitives used by the video top.
// Behavioural, not timing-faithful: only the 27 MHz domain (core, loader, UART) is
// under test; CLKOUT = CLKIN so the raster simply runs slow.
module rPLL #(parameter FCLKIN="27.0", parameter IDIV_SEL=2, parameter FBDIV_SEL=13,
              parameter ODIV_SEL=4, parameter CLKFB_SEL="internal", parameter DEVICE="GW1NR-9C")
  (output reg LOCK, output wire CLKOUT, output wire CLKOUTP, output wire CLKOUTD,
   output wire CLKOUTD3, input CLKIN, input CLKFB, input RESET, input RESET_P,
   input [5:0] FBDSEL, input [5:0] IDSEL, input [5:0] ODSEL, input [3:0] PSDA,
   input [3:0] FDLY, input [3:0] DUTYDA);
    initial begin LOCK = 0; #300 LOCK = 1; end
    assign CLKOUT = CLKIN; assign CLKOUTP = 1'b0; assign CLKOUTD = 1'b0; assign CLKOUTD3 = 1'b0;
endmodule
module ODDR (input D0, input D1, input TX, input CLK, output reg Q0, output Q1);
    always @(posedge CLK) Q0 <= D0;
    always @(negedge CLK) Q0 <= D1;
    assign Q1 = 1'b0;
endmodule
