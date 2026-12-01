// E1 minimal life-sign: heartbeat LED from the 27 MHz board oscillator.
// Bit 23 of a free-running counter toggles at ~1.6 Hz (27e6 / 2^24).
// No external connections; safe first image once pins are confirmed.
module blink (
    input  wire clk,      // 27 MHz XTAL_IN, pin 52 (schematic-verified)
    output wire led       // LED1, pin 10, bank 3 @1.8V (schematic-verified)
);
    reg [23:0] counter = 24'd0;
    always @(posedge clk)
        counter <= counter + 24'd1;
    // LED anodes toward VCCO3_1V8: active-low; invert so "lit" = heartbeat.
    // Even if polarity were reversed, blink remains observable (inverted duty).
    assign led = ~counter[23];
endmodule
