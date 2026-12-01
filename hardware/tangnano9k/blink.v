// E1 minimal life-sign: heartbeat LED from the 27 MHz board oscillator.
// Bit 23 of a free-running counter toggles at ~1.6 Hz (27e6 / 2^24).
// No external connections; safe first image once pins are confirmed.
module blink (
    input  wire clk,      // 27 MHz oscillator (pin UNVERIFIED, see .cst)
    output wire led       // one user LED (pin UNVERIFIED, see .cst)
);
    reg [23:0] counter = 24'd0;
    always @(posedge clk)
        counter <= counter + 24'd1;
    // LEDs on Tang Nano 9K are assumed active-low; invert so "lit" = heartbeat.
    assign led = ~counter[23];
endmodule
