// One flash, one question: LED polarity + output drive.
// LED1 driven to logic 1, LED2 driven to logic 0, LED3/LED4 blink in
// opposite phases (~clock alive, and invert-as-blinking reference).
module led_truth (
    input  wire clk,
    output wire led1,  // constant logic 1
    output wire led2,  // constant logic 0
    output wire led3,  // counter[23]      (blinks)
    output wire led4   // ~counter[23]     (blinks, opposite phase)
);
    reg [23:0] cnt = 0;
    always @(posedge clk) cnt <= cnt + 1;
    assign led1 = 1'b1;
    assign led2 = 1'b0;
    assign led3 = cnt[23];
    assign led4 = ~cnt[23];
endmodule
