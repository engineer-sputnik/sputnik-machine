// EXP-0010: deterministic on-chip replay of oracle stimuli + UART state
// packets. Video path unchanged (D-0010). Buttons ignored (replay_mode=1).
// UART: pin 17 (IOB2A, bank 2, 3.3 V) -> BL702 bridge -> /dev/ttyUSB*.
module top_replay (
    input  wire clk,          // pin 52, 27 MHz
    output wire uart_txd,     // pin 17
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n,
    output wire led_lock, led_run, led_done, led_hb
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
    wire pll_rst = ~lock;

    // game logic clock = rPLL CLKOUTD = sclk/2 = 63 MHz (EXP-0010);
    // dedicated PLL clock output routes to all spines (CLKDIV2 failed routing)
    wire gclk;

    reg [2:0] ph = 0;
    always @(posedge sclk)
        if (pll_rst) ph <= 0;
        else ph <= (ph == 3'd4) ? 3'd0 : ph + 3'd1;
    wire ce = (ph == 3'd4);
    wire load = (ph == 3'd0);

    wire [7:0] r, g, b;
    wire de, hs, vs;
    wire [15:0] frame;
    wire signed [19:0] px, py;
    wire signed [15:0] pvx, pvy;
    wire og, dead, pdone;
    wire [15:0] cam;
    wire [2:0] rbtn;
    wire seg_rst, running, all_done;

    game_scene #(.SIM(0)) scene (
        .clk(sclk), .gclk(gclk), .ce(ce), .reset(pll_rst | seg_rst),
        .s1_n(1'b1), .s2_n(1'b1),
        .pad_left_n(1'b1), .pad_right_n(1'b1), .pad_jump_n(1'b1),
        .replay_mode(1'b1), .replay_btn(rbtn), .pdone_out(pdone),
        .r(r), .g(g), .b(b), .de(de), .hsync(hs), .vsync(vs), .frame(frame),
        .px(px), .py(py), .pvx(pvx), .pvy(pvy),
        .pground(og), .pdead(dead), .cam(cam)
    );

    replay_ctrl rc (
        .clk(sclk), .reset(pll_rst), .pdone(pdone),
        .x(px), .y(py), .vx(pvx), .vy(pvy),
        .ground(og), .dead(dead), .cam(cam),
        .replay_btn(rbtn), .seg_rst(seg_rst),
        .uart_txd(uart_txd), .running(running), .all_done(all_done)
    );

    wire [9:0] t_blue, t_green, t_red;
    tmds_enc enc_b (.clk(sclk), .ce(ce), .reset(pll_rst), .de(de), .ctrl({~vs, ~hs}), .d(b), .q(t_blue));
    tmds_enc enc_g (.clk(sclk), .ce(ce), .reset(pll_rst), .de(de), .ctrl(2'b00),      .d(g), .q(t_green));
    tmds_enc enc_r (.clk(sclk), .ce(ce), .reset(pll_rst), .de(de), .ctrl(2'b00),      .d(r), .q(t_red));

    reg [9:0] sh_b = 0, sh_g = 0, sh_r = 0, sh_c = 0;
    always @(posedge sclk) begin
        if (pll_rst) begin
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
    assign led_lock = ~lock;
    assign led_run  = ~running;
    assign led_done = ~all_done;
    assign led_hb   = ~hb_cnt[23];
endmodule
