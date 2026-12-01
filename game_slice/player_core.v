// E2 gameplay slice: player physics + solid-tile collision, one oracle step
// per tick. H-B baseline (behavior as fixed FSM); H-A comparison comes later.
// Semantics: game/oracle.py (fixed-point 1/256 px, 1-px collision stepping).
// Geometry of the baseline map is compiled in (48x15 tiles, 16 px).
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
    localparam signed [15:0] RUN   = 16'sd512;     // 2 px/frame
    localparam signed [15:0] JUMP  = -16'sd1536;   // -6 px/frame
    localparam signed [15:0] GRAV  = 16'sd64;      // 0.25 px/frame^2
    localparam signed [15:0] MAXF  = 16'sd1536;    // 6 px/frame
    localparam signed [19:0] WORLD_W = 20'sd196608; // 48*16*256
    localparam signed [19:0] WORLD_H = 20'sd61440;  // 15*16*256
    localparam signed [19:0] PW = 20'sd3072;        // 12 px
    localparam signed [19:0] PH = 20'sd3584;        // 14 px

    // solid(cx, cy) for the baseline map
    function solid(input signed [7:0] cx, input signed [7:0] cy);
        begin
            solid = ((cy >= 13) && !(cx >= 18 && cx <= 21))
                 || (cy == 9  && cx >= 9  && cx <= 13)
                 || (cy == 8  && cx >= 27 && cx <= 31)
                 || (cy == 11 && cx >= 35 && cx <= 37);
        end
    endfunction

    // collision of player box at (px, py); spans <= 2x2 tiles -> 4 corners
    function collides(input signed [19:0] px, input signed [19:0] py);
        reg signed [7:0] l, r, t, b;
        begin
            if (px < 0 || px + PW > WORLD_W || py < 0)
                collides = 1'b1;
            else begin
                l = px >>> 12;
                r = (px + PW - 1) >>> 12;
                t = py >>> 12;
                b = (py + PH - 1) >>> 12;
                if (b > 14) b = 14;
                if (t > 14)
                    collides = 1'b0;   // below map: empty tile range (oracle)
                else
                    collides = solid(l, t) || solid(r, t)
                            || solid(l, b) || solid(r, b);
            end
        end
    endfunction

    localparam S_IDLE = 2'd0, S_H = 2'd1, S_V = 2'd2, S_FIN = 2'd3;
    reg [1:0] state = S_IDLE;
    reg signed [15:0] vx_n, vy_n, rem;
    reg dir;             // 1 = negative direction
    reg hit_x, hit_y;
    reg signed [19:0] cand;
    reg signed [15:0] step;

    assign dead = (y > WORLD_H);
    wire signed [19:0] px = x >>> 8;
    assign camera_x = (px < 160) ? 16'd0 :
                      (px > 608) ? 16'd448 : (px - 160);

    always @(posedge clk) begin
        done <= 1'b0;
        if (reset) begin
            state <= S_IDLE;
            x <= X_INIT; y <= Y_INIT;
            vx <= 0; vy <= 0; on_ground <= 1'b1;
            hit_x <= 0; hit_y <= 0;
        end else case (state)
            S_IDLE: if (tick) begin
                vx_n <= btn_right ^ btn_left ?
                        (btn_left ? -RUN : RUN) : 16'sd0;
                // opposite buttons cancel (oracle: right - left)
                if (btn_left && btn_right) vx_n <= 0;
                vy_n <= ((btn_jump && on_ground) ? JUMP : vy) + GRAV;
                if (((btn_jump && on_ground) ? JUMP : vy) + GRAV > MAXF)
                    vy_n <= MAXF;
                rem <= (btn_right ^ btn_left) ? RUN : 16'sd0;
                dir <= btn_left && !btn_right;
                hit_x <= 1'b0; hit_y <= 1'b0;
                state <= S_H;
            end
            S_H: begin
                if (rem == 0) begin
                    rem <= (vy_n < 0) ? -vy_n : vy_n;
                    dir <= (vy_n < 0);
                    state <= S_V;
                end else begin
                    step = (rem > 256) ? 16'sd256 : rem;
                    cand = dir ? x - step : x + step;
                    if (collides(cand, y)) begin
                        hit_x <= 1'b1;
                        rem <= (vy_n < 0) ? -vy_n : vy_n;
                        dir <= (vy_n < 0);
                        state <= S_V;
                    end else begin
                        x <= cand;
                        rem <= rem - step;
                    end
                end
            end
            S_V: begin
                if (rem == 0) begin
                    state <= S_FIN;
                end else begin
                    step = (rem > 256) ? 16'sd256 : rem;
                    cand = dir ? y - step : y + step;
                    if (collides(x, cand)) begin
                        hit_y <= 1'b1;
                        state <= S_FIN;
                    end else begin
                        y <= cand;
                        rem <= rem - step;
                    end
                end
            end
            S_FIN: begin
                vx <= hit_x ? 16'sd0 : vx_n;
                vy <= hit_y ? 16'sd0 : vy_n;
                on_ground <= hit_y && (vy_n > 0);
                done <= 1'b1;
                state <= S_IDLE;
            end
        endcase
    end
endmodule
