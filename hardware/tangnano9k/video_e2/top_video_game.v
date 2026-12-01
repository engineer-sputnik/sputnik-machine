// First controllable game slice on the board: proven video path (D-0010:
// single 126 MHz domain + ODDR pairs) + game_scene (tiles, player, input).
// Controls: onboard S1 = RIGHT, S2 = JUMP; panel LEFT/RIGHT/JUMP on 83/82/81
// (active low, internal pull-ups; panel may be absent).
module top_video_game (
    input  wire clk,          // pin 52, 27 MHz
    input  wire s1_n,         // pin 3
    input  wire s2_n,         // pin 4
    input  wire pad_left_n,   // pin 83
    input  wire pad_right_n,  // pin 82
    input  wire pad_jump_n,   // pin 81
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n,
    output wire led_lock, led_frame, led_pclk, led_hb
);
    wire sclk, lock;
    rPLL #(
        .FCLKIN("27.0"), .IDIV_SEL(2), .FBDIV_SEL(13), .ODIV_SEL(4),
        .DYN_SDIV_SEL(2), .CLKOUTD_SRC("CLKOUT"),
        .CLKFB_SEL("internal"), .DEVICE("GW1NR-9C")
    ) pll (
        .CLKOUT(sclk), .CLKOUTP(), .CLKOUTD(gclk), .CLKOUTD3(),
        .LOCK(lock), .CLKIN(clk), .CLKFB(1'b0),
        .RESET(1'b0), .RESET_P(1'b0),
        .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
        .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0)
    );
    wire reset = ~lock;

    // game logic clock = rPLL CLKOUTD = sclk/2 = 63 MHz (EXP-0010);
    // dedicated PLL clock output routes to all spines (CLKDIV2 failed routing)
    wire gclk;

    reg [2:0] ph = 0;
    always @(posedge sclk)
        if (reset) ph <= 0;
        else ph <= (ph == 3'd4) ? 3'd0 : ph + 3'd1;
    wire ce = (ph == 3'd4);
    wire load = (ph == 3'd0);

    wire [7:0] r, g, b;
    wire de, hs, vs;
    wire [15:0] frame;
    game_scene #(.SIM(0)) scene (
        .clk(sclk), .gclk(gclk), .ce(ce), .reset(reset),
        .s1_n(s1_n), .s2_n(s2_n),
        .pad_left_n(pad_left_n), .pad_right_n(pad_right_n), .pad_jump_n(pad_jump_n),
        .r(r), .g(g), .b(b), .de(de), .hsync(hs), .vsync(vs), .frame(frame),
        .px(), .py(), .pvx(), .pvy(), .pground(), .pdead(), .cam()
    );
    // input diagnostics on LEDs (active low): see what the FPGA sees
    wire dbg_right, dbg_left, dbg_jump;
    assign dbg_right = scene.btn_right;
    assign dbg_left  = scene.btn_left;
    assign dbg_jump  = scene.btn_jump;

    wire [9:0] t_blue, t_green, t_red;
    tmds_enc enc_b (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl({~vs, ~hs}), .d(b), .q(t_blue));
    tmds_enc enc_g (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl(2'b00),      .d(g), .q(t_green));
    tmds_enc enc_r (.clk(sclk), .ce(ce), .reset(reset), .de(de), .ctrl(2'b00),      .d(r), .q(t_red));

    reg [9:0] sh_b = 0, sh_g = 0, sh_r = 0, sh_c = 0;
    always @(posedge sclk) begin
        if (reset) begin
            sh_b <= 0; sh_g <= 0; sh_r <= 0; sh_c <= 0;
        end else if (load) begin
            sh_b <= t_blue; sh_g <= t_green; sh_r <= t_red;
            sh_c <= 10'b1111100000;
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

    reg [23:0] hb_cnt = 0;
    always @(posedge clk) hb_cnt <= hb_cnt + 1;
    reg [22:0] pc_cnt = 0;
    always @(posedge sclk) if (ce) pc_cnt <= pc_cnt + 1;
    // LEDs are active-HIGH on pins 11..16 (measured, LED_FACTS.md).
    // Pin 10 (LED1) inverts and is left unused.
    assign led_lock  = lock;           // pin 11: lit = PLL locked
    assign led_frame = dbg_right;      // pin 13: lit = RIGHT seen
    assign led_pclk  = dbg_left;       // pin 14: lit = LEFT seen
    assign led_hb    = dbg_jump;       // pin 15: lit = JUMP seen
endmodule
