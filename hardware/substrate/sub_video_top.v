// Universal state display for S1. No visual effects live here: every pixel is
// palette[state] of the cell that covers it. 8x8 grid, 80x60 pixels per cell.
// Video path is the proven one: rPLL 126 MHz, ODDR complementary pairs.
module sub_video_top #(
    parameter PALETTE_FILE = "hardware/substrate/palette.mem",
    parameter SIM = 0       // 1: take the video clock from sim_sclk (test only)
) (
    input  wire clk,        // pin 52, 27 MHz
    input  wire sim_sclk,   // only used when SIM=1
    input  wire reset_n,    // pin 4
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n
);
    // ---------------- substrate (27 MHz) ----------------
    wire [255:0] sflat;
    wire [4:0] led_unused;
    wire [3:0] gen_unused;
    wire gp;
    sub_core dut (
        .clk(clk), .reset(~reset_n), .led(led_unused), .state_o(sflat),
        .gencnt(gen_unused), .gen_pulse(gp)
    );

    // ---------------- video clock and pixel enable ----------------
    wire sclk_pll, lock;
    rPLL #(
        .FCLKIN("27.0"), .IDIV_SEL(2), .FBDIV_SEL(13), .ODIV_SEL(4),
        .CLKFB_SEL("internal"), .DEVICE("GW1NR-9C")
    ) pll (
        .CLKOUT(sclk_pll), .CLKOUTP(), .CLKOUTD(), .CLKOUTD3(),
        .LOCK(lock), .CLKIN(clk), .CLKFB(1'b0),
        .RESET(1'b0), .RESET_P(1'b0),
        .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0),
        .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0)
    );
    wire sclk = SIM ? sim_sclk : sclk_pll;
    wire vrst = (SIM == 0) ? ~lock : 1'b0;
    reg [2:0] ph = 0;
    always @(posedge sclk) ph <= vrst ? 3'd0 : ((ph == 3'd4) ? 3'd0 : ph + 3'd1);
    wire ce = (ph == 3'd4);
    wire load = (ph == 3'd0);

    // The cells are constant between generations (one generation every
    // millions of video clocks), so the display reads them directly. A torn
    // frame can only appear during the 64-cycle update window. No snapshot:
    // EXP-0018 showed that the cross-domain copy was the defect.
    wire [255:0] snap = sflat;

    // ---------------- raster ----------------
    reg [9:0] h = 0, v = 0;
    always @(posedge sclk) if (ce) begin
        if (h == 10'd799) begin
            h <= 0;
            v <= (v == 10'd524) ? 10'd0 : v + 10'd1;
        end else h <= h + 10'd1;
    end

    // stage 1: which cell covers this pixel
    reg [2:0] col1 = 0, row1 = 0;
    reg de1 = 0, hs1 = 0, vs1 = 0;
    always @(posedge sclk) if (ce) begin
        col1 <= (h < 80) ? 0 : (h < 160) ? 1 : (h < 240) ? 2 : (h < 320) ? 3 :
                (h < 400) ? 4 : (h < 480) ? 5 : (h < 560) ? 6 : 7;
        row1 <= (v < 60) ? 0 : (v < 120) ? 1 : (v < 180) ? 2 : (v < 240) ? 3 :
                (v < 300) ? 4 : (v < 360) ? 5 : (v < 420) ? 6 : 7;
        de1 <= (h < 640) && (v < 480);
        hs1 <= (h >= 656) && (h < 752);
        vs1 <= (v >= 490) && (v < 492);
    end

    // stage 2: state of that cell
    reg [3:0] st2 = 0;
    reg de2 = 0, hs2 = 0, vs2 = 0;
    wire [5:0] idx = {row1, col1};
    always @(posedge sclk) if (ce) begin
        st2 <= snap[{idx, 2'b00} +: 4];
        de2 <= de1; hs2 <= hs1; vs2 <= vs1;
    end

    // stage 3: colour from the data palette (16 x 24 bit)
    reg [23:0] pal [0:15];
    initial $readmemh(PALETTE_FILE, pal);
    reg [7:0] r3 = 0, g3 = 0, b3 = 0;
    reg de3 = 0, hs3 = 0, vs3 = 0;
    always @(posedge sclk) if (ce) begin
        r3 <= pal[st2][23:16]; g3 <= pal[st2][15:8]; b3 <= pal[st2][7:0];
        de3 <= de2; hs3 <= hs2; vs3 <= vs2;
    end

    // ---------------- TMDS ----------------
    wire [9:0] t_blue, t_green, t_red;
    tmds_enc enc_b (.clk(sclk), .ce(ce), .reset(vrst), .de(de3),
                    .ctrl({~vs3, ~hs3}), .d(b3), .q(t_blue));
    tmds_enc enc_g (.clk(sclk), .ce(ce), .reset(vrst), .de(de3),
                    .ctrl(2'b00), .d(g3), .q(t_green));
    tmds_enc enc_r (.clk(sclk), .ce(ce), .reset(vrst), .de(de3),
                    .ctrl(2'b00), .d(r3), .q(t_red));

    reg [9:0] sh_b = 0, sh_g = 0, sh_r = 0, sh_c = 0;
    always @(posedge sclk) begin
        if (vrst) begin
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
endmodule
