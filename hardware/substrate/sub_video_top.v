// Universal state display for S1. No visual effects live here: every pixel is
// palette[state] of the cell that covers it. 8x8 grid, 80x60 pixels per cell.
// Video path is the proven one: rPLL 126 MHz, ODDR complementary pairs.
module sub_video_top #(
    parameter PALETTE_FILE = "hardware/substrate/palette.mem"
) (
    input  wire clk,        // pin 52, 27 MHz
    input  wire uart_rxd,   // pin 18: commands S/G/R/D
    output wire uart_txd,   // pin 17: state readback
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n
);
    // Reset comes from the video PLL lock, exactly as in the builds that are
    // known to work. Pin 4 is JTAGSEL_N and is NOT a usable plain input here
    // (EXP-0018: taking reset from it left the substrate held in reset).
    wire sub_rst;
    wire [255:0] sflat;
    wire [4:0] led_unused;
    wire gp;
    wire [15:0] gen_now;
    reg [15:0] stop_mem [0:0];
    initial $readmemh("artifacts/substrate/stop.mem", stop_mem);
    reg run_mode = 1;
    reg step_pending = 0;
    reg step_dump = 0;      // request a readback for the stepped generation
    reg dump_req = 0;
    sub_core dut (
        .clk(clk), .reset(sub_rst), .run(run_mode), .step(step_pending),
        .stop_after(stop_mem[0]),
        .led(led_unused), .state_o(sflat),
        .gencnt(gen_now), .gen_pulse(gp), .idle(core_idle)
    );

    // ---------------- execution control + state readback (27 MHz) ----------
    // Commands: S=stop, G=one generation, R=run, D=dump now.
    // Readback frame: A5 gen_lo gen_hi + 32 bytes (two cells per byte).
    wire [7:0] rx_byte;
    wire rx_valid;
    uart_rx #(.DIV(234)) rx (.clk(clk), .rx(uart_rxd),
                             .data(rx_byte), .valid(rx_valid));
    reg [7:0] dbuf [0:34];
    reg [5:0] didx = 0;
    reg dbsy = 0;
    reg tx_busy_d1 = 0;
    wire tx_busy;
    reg tx_start = 0;
    uart_tx #(.DIV(234)) tx (.clk(clk), .start(tx_start), .data(dbuf[didx]),
                             .tx(uart_txd), .busy(tx_busy));
    integer bi;
    always @(posedge clk) begin
        tx_start <= 0;
        if (sub_rst) begin
            run_mode <= 1; step_pending <= 0;
            dbsy <= 0; didx <= 0; dump_req <= 0;
        end else begin
            if (!core_idle) step_pending <= 0;
        if (gp) step_dump <= 0;   // clear only after the core
                                                   // has left S_IDLE, else it
                                                   // sees the stale level and
                                                   // runs an extra generation
            if (rx_valid) case (rx_byte)
                8'h53: run_mode <= 0;                    // S
                8'h52: run_mode <= 1;                    // R
                8'h47: begin run_mode <= 0; step_pending <= 1; step_dump <= 1; end  // G
                8'h44: dump_req <= 1;                    // D
                default: ;
            endcase
            if (gp && (run_mode || step_dump)) dump_req <= 1;
            tx_busy_d1 <= tx_busy;
            if (!dbsy && dump_req) begin
                dump_req <= 0;
                dbuf[0] <= 8'hA5;
                dbuf[1] <= gen_now[7:0];
                dbuf[2] <= gen_now[15:8];
                for (bi = 0; bi < 32; bi = bi + 1)
                    dbuf[3 + bi] <= {sflat[bi*8 + 7 -: 4], sflat[bi*8 + 3 -: 4]};
                dbsy <= 1; didx <= 0; tx_start <= 1;   // byte 0 next cycle
            end else if (dbsy && tx_busy_d1 && !tx_busy) begin
                // previous byte finished: advance to the next one
                if (didx == 34) dbsy <= 0;
                else begin didx <= didx + 1; tx_start <= 1; end
            end
        end
    end

    // ---------------- video clock and pixel enable ----------------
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
    wire vrst = ~lock;
    assign sub_rst = vrst;
    reg [2:0] ph = 0;
    always @(posedge sclk) ph <= vrst ? 3'd0 : ((ph == 3'd4) ? 3'd0 : ph + 3'd1);
    wire ce = (ph == 3'd4);
    wire load = (ph == 3'd0);

    // Periodic snapshot in the video domain. Cells change once per generation
    // (millions of video clocks apart), so a copy taken every ~1 ms is always
    // settled; a torn copy can only occur during the 64-cycle cell update.
    // EXP-0018: a ONE-SHOT snapshot captured a partially loaded vector and
    // froze it forever; a periodic one cannot. Reading the cells directly
    // instead made the 27->126 MHz path too long to close timing.
    reg [255:0] snap = 0;
    reg [16:0] snap_cnt = 0;
    always @(posedge sclk) begin
        snap_cnt <= snap_cnt + 1;
        if (snap_cnt == 0) snap <= sflat;
    end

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

    // stage 2a: pick the row of eight cells (32 bits) — splits the deep
    // 64:1 multiplexer that failed timing at 126 MHz (EXP-0018)
    reg [31:0] rowbits = 0;
    reg [2:0] col2 = 0;
    reg de2a = 0, hs2a = 0, vs2a = 0;
    always @(posedge sclk) if (ce) begin
        rowbits <= snap[{row1, 5'b00000} +: 32];
        col2 <= col1;
        de2a <= de1; hs2a <= hs1; vs2a <= vs1;
    end
    // stage 2b: pick the cell inside that row
    reg [3:0] st2 = 0;
    reg de2 = 0, hs2 = 0, vs2 = 0;
    always @(posedge sclk) if (ce) begin
        st2 <= rowbits[{col2, 2'b00} +: 4];
        de2 <= de2a; hs2 <= hs2a; vs2 <= vs2a;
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
