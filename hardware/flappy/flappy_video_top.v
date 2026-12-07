// EXP-0043: video top. Renderer displays W[q] geometry, character, score, state.
// It does NOT control game behaviour (all rules in flappy_core data tables).
// Proven video path: rPLL 126 MHz, ODDR complementary pairs. UART TX readback.
module flappy_video_top #(
    parameter TICK = 450000,
    parameter W_FILE = "artifacts/flappy/W.mem",
    parameter V_FILE = "artifacts/flappy/V.mem"
) (
    input  wire clk,          // pin 52, 27 MHz
    input  wire s1_n,         // pin 3, S1 button, active low
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n,
    output wire uart_txd,
    input  wire uart_rxd,     // pin 18 (EXP-0045 loader)
    output wire led_play,     // pin 11
    output wire led_dead      // pin 13
);
    // ---- button synchronise to 27 MHz game domain ----
    reg [2:0] bsync = 0;
    always @(posedge clk) bsync <= {bsync[1:0], s1_n};
    wire btn = ~bsync[2];

    // ---- game core (27 MHz) ----
    wire [8:0] q; wire [7:0] y; wire [4:0] v; wire [15:0] score;
    wire dead, held, done, tick, ttgl; wire [63:0] wrow;
    wire vrst;
    // EXP-0045 loader interface (declared before use)
    wire ld_we; wire [5:0] ld_addr; wire [4:0] ld_data; wire apply, bank;
    wire [5:0] probe_addr; wire [4:0] v_probe;
    wire [55:0] ldr_buf; wire ldr_req; wire resp_ack;
    flappy_core #(.TICK(TICK), .W_FILE(W_FILE), .V_FILE(V_FILE)) core (
        .clk(clk), .reset(vrst), .btn(btn),
        .q(q), .y(y), .v(v), .score(score), .dead(dead), .held(held),
        .wrow(wrow), .tick(tick), .done(done), .ttgl(ttgl),
        .ld_we(ld_we), .ld_addr(ld_addr), .ld_data(ld_data), .apply(apply), .bank(bank),
        .probe_addr(probe_addr), .v_probe(v_probe)
    );
    assign led_play = ~dead;
    assign led_dead = dead;
    reg [15:0] tcnt = 0;
    always @(posedge clk) if (vrst) tcnt<=0; else if (done) tcnt<=tcnt+1;

    // ---- EXP-0045: V loader (infrastructure) + shared UART TX in the proven 27 MHz domain ----
    flappy_vloader ldr (.clk(clk), .reset(vrst), .rx(uart_rxd),
        .ld_we(ld_we), .ld_addr(ld_addr), .ld_data(ld_data), .apply(apply), .bank(bank),
        .probe_addr(probe_addr), .v_probe(v_probe), .rbuf(ldr_buf), .rreq(ldr_req), .resp_ack(resp_ack), .busy());
    flappy_uart_io #(.DIV(234)) uio (.clk(clk), .reset(vrst), .tick_req(done),
        .tcnt(tcnt), .q(q), .y(y), .v(v), .score(score), .dead(dead), .held(held),
        .ldr_buf(ldr_buf), .ldr_req(ldr_req), .resp_ack(resp_ack), .tx(uart_txd));

    // ---- video clock ----
    wire sclk, lock;
    rPLL #(.FCLKIN("27.0"), .IDIV_SEL(2), .FBDIV_SEL(13), .ODIV_SEL(4),
           .CLKFB_SEL("internal"), .DEVICE("GW1NR-9C"))
    pll (.CLKOUT(sclk), .CLKOUTP(), .CLKOUTD(), .CLKOUTD3(), .LOCK(lock),
         .CLKIN(clk), .CLKFB(1'b0), .RESET(1'b0), .RESET_P(1'b0),
         .FBDSEL(6'd0), .IDSEL(6'd0), .ODSEL(6'd0), .PSDA(4'd0), .FDLY(4'd0), .DUTYDA(4'd0));
    assign vrst = ~lock;
    reg [2:0] ph = 0;
    always @(posedge sclk) ph <= vrst ? 3'd0 : ((ph==3'd4)?3'd0:ph+3'd1);
    wire ce = (ph==3'd4); wire load = (ph==3'd0);

    // ---- periodic snapshot of game state into video domain ----
    reg [63:0] sw = 0; reg [7:0] sy = 0; reg [15:0] ssc = 0; reg sd = 0;
    reg [4:0] sv = 0; reg sheld = 0; reg [15:0] stcnt = 0;
    // synchronise game-tick toggle into video domain; capture a STABLE state on its edge
    reg [2:0] tt_sync = 0;
    always @(posedge sclk) tt_sync <= {tt_sync[1:0], ttgl};
    wire cap = tt_sync[2] ^ tt_sync[1];
    always @(posedge sclk) begin
        if (cap) begin sw<=wrow; sy<=y; ssc<=score; sd<=dead; sv<=v; sheld<=held; stcnt<=tcnt; end
    end
    reg [9:0] h=0, vv=0;   // raster counters (declared before the frame-start use below)
    // front buffer: copied once per frame at top-left, so the renderer uses a single
    // consistent snapshot for the whole frame (no mid-frame tear).
    reg [63:0] fsw = 0; reg [7:0] fsy = 0; reg [15:0] fssc = 0; reg fsd = 0;
    always @(posedge sclk) if (ce && h == 10'd0 && vv == 10'd0) begin
        fsw<=sw; fsy<=sy; fssc<=ssc; fsd<=sd;
    end
    wire [8:0] o0x0 = fsw[20:12], o0x1 = fsw[29:21]; wire [7:0] o0g = fsw[37:30];
    wire [8:0] o1x0 = fsw[46:38], o1x1 = fsw[55:47]; wire [7:0] o1g = fsw[63:56];

    // ---- raster 640x480 ----
    always @(posedge sclk) if (ce) begin
        if (h==10'd799) begin h<=0; vv<=(vv==10'd524)?10'd0:vv+10'd1; end
        else h<=h+10'd1;
    end
    wire de0 = (h<640) && (vv<480);
    wire [8:0] gx = h[9:1];      // 0..319
    wire [7:0] gy = vv[8:1];     // 0..239
    // character [80,92) x [y,y+12)
    wire in_char = (gx>=80) && (gx<92) && (gy>=fsy) && (gy<fsy+12);
    // obstacle columns (red) except gap
    wire in_o0 = (gx>=o0x0) && (gx<o0x1) && (o0x1>o0x0);
    wire in_o1 = (gx>=o1x0) && (gx<o1x1) && (o1x1>o1x0);
    wire gap0 = (gy>=o0g) && (gy<o0g+72);
    wire gap1 = (gy>=o1g) && (gy<o1g+72);
    wire obs_pix = (in_o0 && !gap0) || (in_o1 && !gap1);
    wire floor_pix = (gy>=228);
    // score: draw ssc small squares top-left (one per point, wrap row)
    wire [8:0] sx = gx>>2;       // 4px cells
    wire score_pix = (gy>=8) && (gy<16) && (sx < (fssc>80?80:fssc));
    // pipeline stage 1: pixel membership (breaks the wide-comparator path)
    reg m_char,m_obs,m_floor,m_score,m_dead,m_border;
    reg de1,hs1,vs1;
    wire border_pix = (gx<6) || (gx>=314) || (gy<6) || (gy>=234);
    always @(posedge sclk) if (ce) begin
        m_char<=in_char; m_obs<=obs_pix; m_floor<=floor_pix; m_score<=score_pix; m_dead<=fsd; m_border<=border_pix;
        de1<=de0; hs1<=(h>=656)&&(h<752); vs1<=(vv>=490)&&(vv<492);
    end
    // stage 2: colour select
    reg [7:0] r2,g2,b2; reg de2,hs2,vs2;
    always @(posedge sclk) if (ce) begin
        de2<=de1; hs2<=hs1; vs2<=vs1;
        if (m_dead && m_border) begin r2<=8'hff; g2<=8'h00; b2<=8'h00; end
        else if (m_char) begin r2<=8'h20; g2<=8'hff; b2<=8'h40; end
        else if (m_obs) begin r2<=8'hff; g2<=8'h40; b2<=8'h40; end
        else if (m_floor) begin r2<=8'h80; g2<=8'h80; b2<=8'h80; end
        else if (m_score) begin r2<=8'hff; g2<=8'hff; b2<=8'h00; end
        else begin r2<=8'h10; g2<=8'h10; b2<=8'h20; end
    end
    // stage 3: output register
    reg [7:0] r3,g3,b3; reg de3,hs3,vs3;
    always @(posedge sclk) if (ce) begin
        r3<=r2; g3<=g2; b3<=b2; de3<=de2; hs3<=hs2; vs3<=vs2;
    end

    // ---- TMDS ----
    wire [9:0] t_blue,t_green,t_red;
    tmds_enc enc_b (.clk(sclk),.ce(ce),.reset(vrst),.de(de3),.ctrl({~vs3,~hs3}),.d(b3),.q(t_blue));
    tmds_enc enc_g (.clk(sclk),.ce(ce),.reset(vrst),.de(de3),.ctrl(2'b00),.d(g3),.q(t_green));
    tmds_enc enc_r (.clk(sclk),.ce(ce),.reset(vrst),.de(de3),.ctrl(2'b00),.d(r3),.q(t_red));
    reg [9:0] sh_b=0,sh_g=0,sh_r=0,sh_c=0;
    always @(posedge sclk) begin
        if (vrst) begin sh_b<=0;sh_g<=0;sh_r<=0;sh_c<=0; end
        else if (load) begin sh_b<=t_blue;sh_g<=t_green;sh_r<=t_red;sh_c<=10'b1111100000; end
        else begin sh_b<={2'b00,sh_b[9:2]};sh_g<={2'b00,sh_g[9:2]};sh_r<={2'b00,sh_r[9:2]};sh_c<={2'b00,sh_c[9:2]}; end
    end
    ODDR od_cp (.D0(sh_c[0]),.D1(sh_c[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_clk_p),.Q1());
    ODDR od_cn (.D0(~sh_c[0]),.D1(~sh_c[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_clk_n),.Q1());
    ODDR od_bp (.D0(sh_b[0]),.D1(sh_b[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d0_p),.Q1());
    ODDR od_bn (.D0(~sh_b[0]),.D1(~sh_b[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d0_n),.Q1());
    ODDR od_gp (.D0(sh_g[0]),.D1(sh_g[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d1_p),.Q1());
    ODDR od_gn (.D0(~sh_g[0]),.D1(~sh_g[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d1_n),.Q1());
    ODDR od_rp (.D0(sh_r[0]),.D1(sh_r[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d2_p),.Q1());
    ODDR od_rn (.D0(~sh_r[0]),.D1(~sh_r[1]),.TX(1'b0),.CLK(sclk),.Q0(tmds_d2_n),.Q1());
endmodule
