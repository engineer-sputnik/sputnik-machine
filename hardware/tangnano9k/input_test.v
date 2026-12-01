// Pure input mapping test: 6 LEDs show synchronized raw pin levels.
// No game logic, no debounce. Press each button and note which LED reacts.
// LED1 = pin3 (schematic S1), LED2 = pin4 (schematic S2/JTAGSEL),
// LED3 = pin83 (pad LEFT), LED4 = pin82 (pad RIGHT), LED5 = pin81 (pad JUMP),
// LED6 = PLL lock (sanity). Active-low pins: lit = pin low = pressed.
module input_test (
    input  wire clk,
    input  wire p3, p4, p83, p82, p81,
    output wire led1, led2, led3, led4, led5, led6
);
    wire sclk, lock;
    rPLL #(
        .FCLKIN("27.0"), .IDIV_SEL(2), .FBDIV_SEL(13), .ODIV_SEL(4),
        .CLKFB_SEL("internal"), .DEVICE("GW1NR-9C")
    ) pll (
        .CLKOUT(sclk), .CLKOUTP(), .CLKOUTD(), .CLKOUTD3(),
        .LOCK(lock), .CLKIN(clk), .CLKFB(1'b0),
        .RESET(1'b0), .RESET_P(1'b0),
        .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
        .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0)
    );
    reg [1:0] s3, s4, s83, s82, s81;
    always @(posedge sclk) begin
        s3  <= {s3[0],  p3};
        s4  <= {s4[0],  p4};
        s83 <= {s83[0], p83};
        s82 <= {s82[0], p82};
        s81 <= {s81[0], p81};
    end
    assign led1 = ~s3[1];
    assign led2 = ~s4[1];
    assign led3 = ~s83[1];
    assign led4 = ~s82[1];
    assign led5 = ~s81[1];
    assign led6 = ~lock;
endmodule
