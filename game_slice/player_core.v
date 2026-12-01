// E2 gameplay slice: player physics + solid-tile collision, one oracle step
// per tick. H-B baseline (behavior as fixed FSM); H-A comparison comes later.
// Semantics: game/oracle.py (fixed-point 1/256 px, 1-px collision stepping).
//
// Collision step is 2 cycles (EXP-0008 timing fixes at 126 MHz):
//   cycle A: candidate coordinate + tile indices (parallel adders from regs)
//   cycle B: 4 corner solid() lookups on registered indices; commit or hit
// x_pw/y_ph keep x+PW-1 / y+PH-1 so cycle A never chains two adders.
module player_core (
    input  wire        clk,
    input  wire        reset,
    input  wire        tick,        // one pulse per game frame (60 Hz)
    input  wire        btn_left,
    input  wire        btn_right,
    input  wire        btn_jump,
    output reg  signed [19:0] x,
    output reg  signed [19:0] y,
    output reg  signed [15:0] vx,
    output reg  signed [15:0] vy,
    output reg         on_ground,
    output wire [15:0] camera_x,    // pixels, clamped [0, 448]
    output wire        dead,        // fell below map (slice-level flag)
    output reg         done         // one pulse when frame step finished
);
    localparam signed [19:0] X_INIT = 20'sd8192;   // 2 tiles
    localparam signed [19:0] Y_INIT = 20'sd49664;  // row 13 top - 14 px
    localparam signed [15:0] RUN   = 16'sd768;     // E-C/1: 3 px/frame
    localparam signed [15:0] JUMP  = -16'sd2048;   // E-C/2: -8 px/frame
    localparam signed [15:0] GRAV  = 16'sd64;      // 0.25 px/frame^2
    localparam signed [15:0] MAXF  = 16'sd1536;    // 6 px/frame
    localparam signed [19:0] WORLD_W = 20'sd196608; // 48*16*256
    localparam signed [19:0] WORLD_H = 20'sd61440;  // 15*16*256
    localparam signed [19:0] PW = 20'sd3072;        // 12 px
    localparam signed [19:0] PH = 20'sd3584;        // 14 px

    // solid(cx, cy): shared map geometry, single source with the renderer
`include "map_geom.vh"

    localparam S_IDLE = 4'd0, S_H = 4'd1, S_H2 = 4'd2,
               S_V = 4'd3, S_V2 = 4'd4, S_FIN = 4'd5, S_IDLE2 = 4'd6,
               S_H3 = 4'd7, S_V3 = 4'd8;
    reg [3:0] state = S_IDLE;
    reg c00, c01, c10, c11, oob_r, below_r;
    reg signed [15:0] vx_n, vy_n, vy_b, rem, step_r;
    reg airj = 1'b1;                 // change E-C/3: double jump
    reg dir;             // 1 = negative direction
    reg hit_x, hit_y;
    reg signed [19:0] cand, x_pw, y_ph;
    reg signed [7:0] cl, cr, ct, cb;
    reg oob, below;
    reg signed [15:0] step;
    reg signed [19:0] cand_t, cand2_t;
    reg hit;

    assign dead = (y > WORLD_H);
    wire signed [19:0] px = x >>> 8;
    assign camera_x = (px < 160) ? 16'd0 :
                      (px > 608) ? 16'd448 : (px - 160);

    always @(posedge clk) begin
        done <= 1'b0;
        if (reset) begin
            state <= S_IDLE;
            airj <= 1'b1;
            x <= X_INIT; y <= Y_INIT;
            x_pw <= X_INIT + PW - 1; y_ph <= Y_INIT + PH - 1;
            vx <= 0; vy <= 0; on_ground <= 1'b1;
            hit_x <= 0; hit_y <= 0;
        end else case (state)
            S_IDLE: if (tick) begin
                vx_n <= (btn_left ^ btn_right) ?
                        (btn_left ? -RUN : RUN) : 16'sd0;
                if (btn_jump && (on_ground || airj)) begin
                    vy_b <= JUMP;
                    airj <= on_ground;
                end else
                    vy_b <= vy;
                rem <= (btn_left ^ btn_right) ? RUN : 16'sd0;
                dir <= btn_left && !btn_right;
                hit_x <= 1'b0; hit_y <= 1'b0;
                state <= S_IDLE2;
            end
            S_IDLE2: begin
                vy_n <= (vy_b + GRAV > MAXF) ? MAXF : vy_b + GRAV;
                state <= S_H;
            end
            S_H: begin
                if (rem == 0) begin
                    rem <= (vy_n < 0) ? -vy_n : vy_n;
                    dir <= (vy_n < 0);
                    state <= S_V;
                end else begin
                    step = (rem > 256) ? 16'sd256 : rem;
                    step_r <= step;
                    cand_t  = dir ? x - step : x + step;
                    cand2_t = dir ? x_pw - step : x_pw + step;
                    cand <= cand_t;
                    cl <= cand_t >>> 12;
                    cr <= cand2_t >>> 12;
                    ct <= y >>> 12;
                    cb <= (y_ph >>> 12 > 14) ? 8'sd14 : (y_ph >>> 12);
                    oob <= (cand_t < 0) || (cand2_t >= WORLD_W) || (y < 0);
                    below <= (y >>> 12) > 14;
                    state <= S_H2;
                end
            end
            S_H2: begin
                c00 <= solid(cl, ct); c01 <= solid(cr, ct);
                c10 <= solid(cl, cb); c11 <= solid(cr, cb);
                oob_r <= oob; below_r <= below;
                state <= S_H3;
            end
            S_H3: begin
                hit = oob_r || (!below_r && (c00 || c01 || c10 || c11));
                if (hit) begin
                    hit_x <= 1'b1;
                    rem <= (vy_n < 0) ? -vy_n : vy_n;
                    dir <= (vy_n < 0);
                    state <= S_V;
                end else begin
                    x <= cand;
                    x_pw <= cand + PW - 1;
                    rem <= rem - step_r;
                    state <= S_H;
                end
            end
            S_V: begin
                if (rem == 0) begin
                    state <= S_FIN;
                end else begin
                    step = (rem > 256) ? 16'sd256 : rem;
                    step_r <= step;
                    cand_t  = dir ? y - step : y + step;
                    cand2_t = dir ? y_ph - step : y_ph + step;
                    cand <= cand_t;
                    ct <= cand_t >>> 12;
                    cb <= (cand2_t >>> 12 > 14) ? 8'sd14 : (cand2_t >>> 12);
                    cl <= x >>> 12;
                    cr <= x_pw >>> 12;
                    oob <= (cand_t < 0);
                    below <= (cand_t >>> 12) > 14;
                    state <= S_V2;
                end
            end
            S_V2: begin
                c00 <= solid(cl, ct); c01 <= solid(cr, ct);
                c10 <= solid(cl, cb); c11 <= solid(cr, cb);
                oob_r <= oob; below_r <= below;
                state <= S_V3;
            end
            S_V3: begin
                hit = oob_r || (!below_r && (c00 || c01 || c10 || c11));
                if (hit) begin
                    hit_y <= 1'b1;
                    state <= S_FIN;
                end else begin
                    y <= cand;
                    y_ph <= cand + PH - 1;
                    rem <= rem - step_r;
                    state <= S_V;
                end
            end
            S_FIN: begin
                vx <= hit_x ? 16'sd0 : vx_n;
                vy <= hit_y ? 16'sd0 : vy_n;
                on_ground <= hit_y && (vy_n > 0);
                if (hit_y && vy_n > 0) airj <= 1'b1;
                done <= 1'b1;
                state <= S_IDLE;
            end
        endcase
    end
endmodule
