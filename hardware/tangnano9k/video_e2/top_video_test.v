// E2 video life-sign: DVI 640x480@60 test pattern over the board's HDMI
// connector (pseudo-TMDS via ELVDS_OBUF, pins verified from schematic).
// Clocking: 27 MHz -> rPLL (IDIV 3, FBDIV 14 -> CLKOUT 126; ODIV 4 -> VCO 504) -> 126 MHz
// serial (DDR x5 = 10 bits/pixel) -> CLKDIV /5 -> 25.2 MHz pixel clock.
module top_video_test (
    input  wire clk,          // pin 52, 27 MHz
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,   // blue  + syncs
    output wire tmds_d1_p,  tmds_d1_n,   // green
    output wire tmds_d2_p,  tmds_d2_n,   // red
    // diagnostic LEDs (bank 3, 1.8 V, active low)
    output wire led_lock,   // pin 10: lit = PLL locked
    output wire led_frame,  // pin 11: ~1.9 Hz blink = frames advancing
    output wire led_pclk,   // pin 13: ~3 Hz blink = pixel clock alive
    output wire led_hb      // pin 14: ~1.6 Hz blink = 27 MHz alive
);
    wire sclk, pclk, lock;
    wire clkfb;

    rPLL #(
        .FCLKIN("27.0"),
        .IDIV_SEL(2),        // /3  -> 9 MHz PFD
        .FBDIV_SEL(13),      // x14 -> 126 MHz CLKOUT
        .ODIV_SEL(4),        // VCO = 126*4 = 504 MHz (400..1200 allowed)
        .CLKFB_SEL("internal"),
        .DEVICE("GW1NR-9C")
    ) pll (
        .CLKOUT(sclk), .CLKOUTP(), .CLKOUTD(), .CLKOUTD3(),
        .LOCK(lock), .CLKIN(clk), .CLKFB(clkfb),
        .RESET(1'b0), .RESET_P(1'b0),
        .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
        .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0)
    );
    // internal feedback: CLKFB port unused, tie off
    assign clkfb = 1'b0;

    CLKDIV #(.DIV_MODE("5")) cdiv (
        .CLKOUT(pclk), .HCLKIN(sclk), .RESETN(1'b1), .CALIB(1'b0)
    );

    wire reset = ~lock;

    wire de, hs, vs;
    wire [7:0] r, g, b;
    wire [15:0] frame;
    video_timing vt (
        .pclk(pclk), .reset(reset), .de(de), .hsync(hs), .vsync(vs),
        .r(r), .g(g), .b(b), .frame(frame)
    );

    wire [9:0] t_blue, t_green, t_red;
    tmds_enc enc_b (.clk(pclk), .reset(reset), .de(de), .ctrl({~vs, ~hs}), .d(b), .q(t_blue));
    tmds_enc enc_g (.clk(pclk), .reset(reset), .de(de), .ctrl(2'b00),      .d(g), .q(t_green));
    tmds_enc enc_r (.clk(pclk), .reset(reset), .de(de), .ctrl(2'b00),      .d(r), .q(t_red));

    wire ser_b, ser_g, ser_r, ser_c;
    OSER10 os_b (.Q(ser_b), .D0(t_blue[0]), .D1(t_blue[1]), .D2(t_blue[2]),
        .D3(t_blue[3]), .D4(t_blue[4]), .D5(t_blue[5]), .D6(t_blue[6]),
        .D7(t_blue[7]), .D8(t_blue[8]), .D9(t_blue[9]),
        .FCLK(sclk), .PCLK(pclk), .RESET(reset));
    OSER10 os_g (.Q(ser_g), .D0(t_green[0]), .D1(t_green[1]), .D2(t_green[2]),
        .D3(t_green[3]), .D4(t_green[4]), .D5(t_green[5]), .D6(t_green[6]),
        .D7(t_green[7]), .D8(t_green[8]), .D9(t_green[9]),
        .FCLK(sclk), .PCLK(pclk), .RESET(reset));
    OSER10 os_r (.Q(ser_r), .D0(t_red[0]), .D1(t_red[1]), .D2(t_red[2]),
        .D3(t_red[3]), .D4(t_red[4]), .D5(t_red[5]), .D6(t_red[6]),
        .D7(t_red[7]), .D8(t_red[8]), .D9(t_red[9]),
        .FCLK(sclk), .PCLK(pclk), .RESET(reset));
    // pixel clock channel: 1111100000 repeating = pixel-rate square wave
    OSER10 os_c (.Q(ser_c), .D0(1'b0), .D1(1'b0), .D2(1'b0), .D3(1'b0),
        .D4(1'b0), .D5(1'b1), .D6(1'b1), .D7(1'b1), .D8(1'b1), .D9(1'b1),
        .FCLK(sclk), .PCLK(pclk), .RESET(reset));

    // --- diagnostics ---
    reg [23:0] hb_cnt = 0;
    always @(posedge clk) hb_cnt <= hb_cnt + 1;
    reg [22:0] pc_cnt = 0;
    always @(posedge pclk) pc_cnt <= pc_cnt + 1;
    assign led_lock  = ~lock;
    assign led_frame = ~frame[4];
    assign led_pclk  = ~pc_cnt[22];
    assign led_hb    = ~hb_cnt[23];

    ELVDS_OBUF ob_c (.I(ser_c), .O(tmds_clk_p), .OB(tmds_clk_n));
    ELVDS_OBUF ob_b (.I(ser_b), .O(tmds_d0_p),  .OB(tmds_d0_n));
    ELVDS_OBUF ob_g (.I(ser_g), .O(tmds_d1_p),  .OB(tmds_d1_n));
    ELVDS_OBUF ob_r (.I(ser_r), .O(tmds_d2_p),  .OB(tmds_d2_n));
endmodule
