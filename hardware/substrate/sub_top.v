// S1 substrate on the board: LEDs only. No behaviour lives here.
module sub_top (
    input  wire clk,      // pin 52, 27 MHz
    input  wire reset_n,  // pin 4 (S2), unused logically; kept for restart
    output wire led1,     // pin 11  (active high, measured)
    output wire led2,     // pin 13
    output wire led3,     // pin 14
    output wire led4,     // pin 15
    output wire led5,     // pin 16
    output wire led6      // pin 10  (INVERTED pin, see LED_FACTS.md)
);
    wire [5:0] lit;
    wire [3:0] gencnt;
    wire gp;
    sub_core dut (
        .clk(clk), .reset(~reset_n), .led(lit),
        .gencnt(gencnt), .gen_pulse(gp)
    );
    assign led1 = lit[0];
    assign led2 = lit[1];
    assign led3 = lit[2];
    assign led4 = lit[3];
    assign led5 = lit[4];
    assign led6 = ~lit[5];      // pin 10 drives its LED inverted (measured)
endmodule
