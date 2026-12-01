// Integrated game scene: raster counters + tile/sprite renderer + player
// physics + debounced input + 60 Hz tick from raster frame wrap.
// All logic in one clock domain (sclk 126 MHz) with pixel-rate enable ce.
// Player state updates once per frame at the frame-wrap edge (vertical
// blanking): the FSM finishes in ~15 sclk cycles, long before the first
// active line -> no visible intermediate states within a frame.
//
// SIM=1 shrinks raster and debounce prescaler for fast testbench runs;
// player semantics and pipeline structure are identical.
module game_scene #(
    parameter SIM = 0
) (
    input  wire        clk,         // 126 MHz (video)
    input  wire        gclk,        // 63 MHz (game logic; EXP-0010: slow logic
                                    // does not need the serializer clock)
    input  wire        ce,          // pixel-rate enable (clk/5)
    input  wire        reset,
    // raw button inputs, active low, asynchronous (synchronized here)
    input  wire        s1_n,        // onboard S1 (pin 3)  = RIGHT
    input  wire        s2_n,        // onboard S2 (pin 4)  = JUMP
    input  wire        pad_left_n,  // panel LEFT  (pin 83)
    input  wire        pad_right_n, // panel RIGHT (pin 82)
    input  wire        pad_jump_n,  // panel JUMP  (pin 81)
    // deterministic replay: override debounced buttons (EXP-0010)
    input  wire        replay_mode,
    input  wire [2:0]  replay_btn,  // {jump, right, left}
    output wire        pdone_out,   // player frame-step finished
    output reg  [7:0]  r, g, b,     // pixel color, aligned with de/hs/vs
    output reg         de, hsync, vsync,
    output wire [15:0] frame,
    // observation ports (TB / future debug)
    output wire signed [19:0] px, py,
    output wire signed [15:0] pvx, pvy,
    output wire        pground, pdead,
    output wire [15:0] cam
);
    localparam H_TOTAL = SIM ? 40  : 800;
    localparam V_TOTAL = SIM ? 8   : 525;
    localparam H_ACT   = SIM ? 32  : 640;
    localparam V_ACT   = SIM ? 6   : 480;
    localparam HS_BEG  = SIM ? 33  : 656;
    localparam HS_END  = SIM ? 38  : 752;
    localparam VS_BEG  = SIM ? 6   : 490;
    localparam VS_END  = SIM ? 8   : 492;
    localparam DB_MAX  = SIM ? 127 : 125999;   // ~1 ms sample period

    // ---------------- raster counters ----------------
    reg [9:0] h = 0, v = 0;
    reg [15:0] frame_r = 0;
    // registered end flags (EXP-0008: comparison+adder chains failed 126 MHz)
    reg last_h = 0, last_v = 0;
    wire tick = ce && last_h && last_v;        // one sclk pulse per frame
    always @(posedge clk) if (ce) begin
        last_h <= (h == H_TOTAL - 2);
        h <= last_h ? 0 : h + 1;
        if (last_h) begin
            if (last_v) begin
                v <= 0; last_v <= 0; frame_r <= frame_r + 1;
            end else begin
                v <= v + 1;
                last_v <= (v == V_TOTAL - 2);
            end
        end
    end
    assign frame = frame_r;

    // ---------------- input sync + debounce ----------------
    reg [1:0] sync_s1, sync_s2, sync_l, sync_r, sync_j;
    always @(posedge clk) begin
        sync_s1 <= {sync_s1[0], s1_n};
        sync_s2 <= {sync_s2[0], s2_n};
        sync_l  <= {sync_l[0],  pad_left_n};
        sync_r  <= {sync_r[0],  pad_right_n};
        sync_j  <= {sync_j[0],  pad_jump_n};
    end
    reg [16:0] db_div = 0;
    reg ms_tick = 0;   // registered terminal flag (timing)
    always @(posedge clk) begin
        ms_tick <= (db_div == DB_MAX - 1);
        db_div <= ms_tick ? 0 : db_div + 1;
    end

    reg [3:0] h_s1 = 4'hF, h_s2 = 4'hF, h_l = 4'hF, h_r = 4'hF, h_j = 4'hF;
    reg st_s1 = 0, st_s2 = 0, st_l = 0, st_r = 0, st_j = 0;
    always @(posedge clk) if (ms_tick) begin
        h_s1 <= {h_s1[2:0], sync_s1[1]};
        h_s2 <= {h_s2[2:0], sync_s2[1]};
        h_l  <= {h_l[2:0],  sync_l[1]};
        h_r  <= {h_r[2:0],  sync_r[1]};
        h_j  <= {h_j[2:0],  sync_j[1]};
        if (h_s1 == 4'h0) st_s1 <= 1; else if (h_s1 == 4'hF) st_s1 <= 0;
        if (h_s2 == 4'h0) st_s2 <= 1; else if (h_s2 == 4'hF) st_s2 <= 0;
        if (h_l  == 4'h0) st_l  <= 1; else if (h_l  == 4'hF) st_l  <= 0;
        if (h_r  == 4'h0) st_r  <= 1; else if (h_r  == 4'hF) st_r  <= 0;
        if (h_j  == 4'h0) st_j  <= 1; else if (h_j  == 4'hF) st_j  <= 0;
    end
    wire btn_right = replay_mode ? replay_btn[1] : (st_s1 | st_r);
    wire btn_jump  = replay_mode ? replay_btn[2] : (st_s2 | st_j);
    wire btn_left  = replay_mode ? replay_btn[0] : st_l;

    // ---------------- player ----------------
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy;
    wire og, dead, pdone;
    wire [15:0] camera;

    // --- CDC sclk -> gclk: tick (toggle), buttons (quasi-static, 2FF) ---
    reg tick_tgl = 0;
    always @(posedge clk) if (tick) tick_tgl <= ~tick_tgl;
    reg [1:0] tsync = 0; reg tprev = 0;
    always @(posedge gclk) begin
        tsync <= {tsync[0], tick_tgl};
        tprev <= tsync[1];
    end
    wire tick_p = (tsync[1] != tprev);
    reg [1:0] bl_s = 0, br_s = 0, bj_s = 0;
    always @(posedge gclk) begin
        bl_s <= {bl_s[0], btn_left};
        br_s <= {br_s[0], btn_right};
        bj_s <= {bj_s[0], btn_jump};
    end
    // respawn in gclk domain (dead derives from gclk registers)
    reg pre_reset_g = 0;
    always @(posedge gclk) pre_reset_g <= dead && !pre_reset_g;

    player_core player (
        .clk(gclk), .reset(reset | pre_reset_g), .tick(tick_p),
        .btn_left(bl_s[1]), .btn_right(br_s[1]), .btn_jump(bj_s[1]),
        .x(x), .y(y), .vx(vx), .vy(vy), .on_ground(og),
        .camera_x(camera), .dead(dead), .done(pdone)
    );

    // --- CDC gclk -> sclk: pdone (toggle) ---
    reg done_tgl = 0;
    always @(posedge gclk) if (pdone) done_tgl <= ~done_tgl;
    reg [1:0] dsync = 0; reg dprev = 0;
    always @(posedge clk) begin
        dsync <= {dsync[0], done_tgl};
        dprev <= dsync[1];
    end
    assign pdone_out = (dsync[1] != dprev);
    assign px = x; assign py = y; assign pvx = vx; assign pvy = vy;
    assign pground = og; assign pdead = dead; assign cam = camera;

`include "map_geom.vh"

    // ---------------- renderer (2 ce stages, uniform for rgb/de/sync) ----------------
    wire de_c = (h < H_ACT) && (v < V_ACT);
    wire hs_c = (h >= HS_BEG) && (h < HS_END);
    wire vs_c = (v >= VS_BEG) && (v < VS_END);

    reg [8:0] lx1; reg [8:0] ly1; reg [9:0] wx1;
    reg de1, hs1, vs1;
    reg [15:0] cam_r = 0;   // camera changes only in vblank; 1-ce delay is safe
    reg [9:0] sx0 = 0, sx1 = 0, sy0 = 0, sy1 = 0;  // sprite bounds, stage 1
    reg [9:0] sxm = 0, sym = 0;                    // last sprite pixel
    always @(posedge clk) if (ce) begin
        sx0 <= x[17:8]; sx1 <= x[17:8] + 10'd12; sxm <= x[17:8] + 10'd11;
        sy0 <= y[17:8]; sy1 <= y[17:8] + 10'd14; sym <= y[17:8] + 10'd13;
        cam_r <= camera;
        lx1 <= h[9:1];
        ly1 <= v[9:1];
        wx1 <= {1'b0, h[9:1]} + cam_r;
        de1 <= de_c; hs1 <= hs_c; vs1 <= vs_c;
    end

    wire sprite = (wx1 >= sx0) && (wx1 < sx1) &&
                  (ly1 >= sy0) && (ly1 < sy1);
    wire sprite_edge = (wx1 == sx0) || (wx1 == sxm) ||
                       (ly1 == sy0) || (ly1 == sym);

    // stage 2a: register tile coords + sprite decisions
    reg signed [7:0] cx_r = 0, cy_r = 0;
    reg [3:0] ty_r = 0;
    reg spr_r = 0, edge_r = 0;
    reg de2, hs2, vs2;
    always @(posedge clk) if (ce) begin
        cx_r <= wx1[9:4];
        cy_r <= ly1[8:4];
        ty_r <= ly1[3:0];
        spr_r <= sprite; edge_r <= sprite_edge;
        de2 <= de1; hs2 <= hs1; vs2 <= vs1;
    end
    // stage 2b: tile lookup on registered coords
    reg sol_r = 0, gnd_r = 0, top_r = 0;
    reg de3, hs3, vs3;
    always @(posedge clk) if (ce) begin
        sol_r <= solid(cx_r, cy_r);
        gnd_r <= (cy_r >= 13);
        top_r <= (ty_r == 0);
        de3 <= de2; hs3 <= hs2; vs3 <= vs2;
    end


    // stage 2c: colour mux only
    always @(posedge clk) if (ce) begin
        de <= de3; hsync <= hs3; vsync <= vs3;
        if (spr_r) begin
            r <= edge_r ? 8'h80 : 8'hFF;
            g <= edge_r ? 8'h30 : 8'h80;
            b <= 8'h00;
        end else if (sol_r) begin
            if (gnd_r) begin
                r <= top_r ? 8'hC0 : 8'h90;
                g <= top_r ? 8'h80 : 8'h50;
                b <= top_r ? 8'h40 : 8'h20;
            end else begin
                r <= top_r ? 8'h70 : 8'h40;
                g <= top_r ? 8'hD0 : 8'hA0;
                b <= top_r ? 8'h90 : 8'h60;
            end
        end else begin
            r <= 8'h18; g <= 8'h28; b <= 8'h50;   // sky
        end
    end
endmodule
