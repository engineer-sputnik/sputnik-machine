// E2 video life-sign, variant C: single 126 MHz domain + ODDR output pairs.
// Rationale (EXP-0004/0005): OSER10+CLKDIV build had all digital diagnostics
// alive but no image; OSER10 Q cannot fan out to fabric (packer assertion),
// and B-side pins cannot host a second OSER10. Variant C serializes in fabric
// (mod-5 phase, 2 bits/cycle) and emits complementary pairs via ODDR on both
// A- and B-side IOLOGIC — no hard serializer, no CLKDIV phase subtleties.
// 27 MHz -> rPLL (IDIV 3, FBDIV 14, ODIV 4; VCO 504) -> 126 MHz sclk.
// Pixel rate = sclk/5 = 25.2 MHz. DDR: 252 Mbit/s per pin.
module top_video_test (
    input  wire clk,          // pin 52, 27 MHz
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,   // blue  + syncs
    output wire tmds_d1_p,  tmds_d1_n,   // green
    output wire tmds_d2_p,  tmds_d2_n,   // red
    output wire led_lock,   // pin 10: lit = PLL locked
    output wire led_frame,  // pin 11: ~1.9 Hz blink = frames advancing
    output wire led_pclk,   // pin 13: ~3 Hz blink = pixel rate alive
    output wire led_hb      // pin 14: ~1.6 Hz blink = 27 MHz alive
);
    wire sclk, lock;
    rPLL #(
        .FCLKIN("27.0"),
        .IDIV_SEL(2),        // /3  -> 9 MHz PFD
        .FBDIV_SEL(13),      // x14 -> 126 MHz CLKOUT
        .ODIV_SEL(4),        // VCO = 126*4 = 504 MHz
        .CLKFB_SEL("internal"),
        .DEVICE("GW1NR-9C")
    ) pll (
        .CLKOUT(sclk), .CLKOUTP(), .CLKOUTD(), .CLKOUTD3(),
        .LOCK(lock), .CLKIN(clk), .CLKFB(1'b0),
        .RESET(1'b0), .RESET_P(1'b0),
        .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
        .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0)
    );

    wire reset = ~lock;

    // mod-5 pixel phase; ce marks the pixel boundary edge
    reg [2:0] ph = 0;
    always @(posedge sclk)
        if (reset) ph <= 0;
        else ph <= (ph == 3'd4) ? 3'd0 : ph + 3'd1;
    wire ce = (ph == 3'd4);       // pixel regs update on this edge
    wire load = (ph == 3'd0);     // shift reg loads on this edge (t fresh)

    wire de, hs, vs;
    wire [7:0] r, g, b;
    wire [15:0] frame;
    video_timing vt (
        .pclk(sclk), .ce(ce), .reset(reset), .de(de), .hsync(hs), .vsync(vs),
        .r(r), .g(g), .b(b), .frame(frame)
    );

    wire [9:0] t_blue, t_green, t_red;
    tmds_enc enc_b (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl({~vs, ~hs}), .d(b), .q(t_blue));
    tmds_enc enc_g (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl(2'b00),      .d(g), .q(t_green));
    tmds_enc enc_r (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl(2'b00),      .d(r), .q(t_red));

    // 2-bit-per-cycle shift; ODDR captures pre-edge values: bits 0,1 go out
    // on the edge after load, ..., bits 8,9 on the next load edge.
    reg [9:0] sh_b = 0, sh_g = 0, sh_r = 0, sh_c = 0;
    always @(posedge sclk) begin
        if (reset) begin
            sh_b <= 0; sh_g <= 0; sh_r <= 0; sh_c <= 0;
        end else if (load) begin
            sh_b <= t_blue; sh_g <= t_green; sh_r <= t_red;
            sh_c <= 10'b1111100000;   // pixel-rate clock pattern
        end else begin
            sh_b <= {2'b00, sh_b[9:2]};
            sh_g <= {2'b00, sh_g[9:2]};
            sh_r <= {2'b00, sh_r[9:2]};
            sh_c <= {2'b00, sh_c[9:2]};
        end
    end

    ODDR od_cp (.D0(sh_c[0]),  .D1(sh_c[1]),  .TX(1'b0), .CLK(sclk), .Q0(tmds_clk_p), .Q1());
    ODDR od_cn (.D0(~sh_c[0]), .D1(~sh_c[1]), .TX(1'b0), .CLK(sclk), .Q0(tmds_clk_n), .Q1());
    ODDR od_bp (.D0(sh_b[0]),  .D1(sh_b[1]),  .TX(1'b0), .CLK(sclk), .Q0(tmds_d0_p),  .Q1());
    ODDR od_bn (.D0(~sh_b[0]), .D1(~sh_b[1]), .TX(1'b0), .CLK(sclk), .Q0(tmds_d0_n),  .Q1());
    ODDR od_gp (.D0(sh_g[0]),  .D1(sh_g[1]),  .TX(1'b0), .CLK(sclk), .Q0(tmds_d1_p),  .Q1());
    ODDR od_gn (.D0(~sh_g[0]), .D1(~sh_g[1]), .TX(1'b0), .CLK(sclk), .Q0(tmds_d1_n),  .Q1());
    ODDR od_rp (.D0(sh_r[0]),  .D1(sh_r[1]),  .TX(1'b0), .CLK(sclk), .Q0(tmds_d2_p),  .Q1());
    ODDR od_rn (.D0(~sh_r[0]), .D1(~sh_r[1]), .TX(1'b0), .CLK(sclk), .Q0(tmds_d2_n),  .Q1());

    // --- diagnostics ---
    reg [23:0] hb_cnt = 0;
    always @(posedge clk) hb_cnt <= hb_cnt + 1;
    reg [22:0] pc_cnt = 0;
    always @(posedge sclk) if (ce) pc_cnt <= pc_cnt + 1;
    assign led_lock  = ~lock;
    assign led_frame = ~frame[4];
    assign led_pclk  = ~pc_cnt[22];
    assign led_hb    = ~hb_cnt[23];
endmodule
