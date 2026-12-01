// DVI TMDS 8b/10b encoder, derived from the transition-minimization /
// DC-balancing rules; independently cross-checked against tools/tmds_ref.py.
// de=0 emits DVI control codes {c1,c0}.
//
// 4-stage ce pipeline (EXP-0008: 126 MHz timing):
//   A0: ones-count of d -> use_xnor; register d
//   A1: prefix-XOR tree (log depth) -> qm; register
//   B : ones-count of qm; register
//   C : disparity branch + symbol output
// With ce spacing 5 clk/pixel only one symbol is in flight; with ce=1 (TB)
// stage C of symbol N+1 sees cnt updated by symbol N (no hazard).
module tmds_enc (
    input  wire       clk,      // pixel clock (or faster clock with ce)
    input  wire       ce,       // pixel-rate clock enable
    input  wire       reset,
    input  wire       de,
    input  wire [1:0] ctrl,     // {c1,c0} during blanking
    input  wire [7:0] d,
    output reg  [9:0] q
);
    function [3:0] pc8(input [7:0] v);
        begin
            pc8 = v[0] + v[1] + v[2] + v[3] + v[4] + v[5] + v[6] + v[7];
        end
    endfunction

    // ---- A0 ----
    wire [3:0] n1 = pc8(d);
    wire use_xnor = (n1 > 4) || (n1 == 4 && !d[0]);
    reg [7:0] d_r; reg ux_r, de_a; reg [1:0] ctrl_a;
    always @(posedge clk) if (ce) begin
        d_r <= d; ux_r <= use_xnor; ctrl_a <= ctrl;
    end
    // de chain has explicit reset: after reset, stage C must see de=0
    // (control symbols, cnt held) until real pixels fill the pipeline.
    always @(posedge clk)
        if (reset) de_a <= 0; else if (ce) de_a <= de;

    // ---- A1: prefix XOR, balanced tree (depth 3) ----
    wire [7:0] p;
    assign p[0] = d_r[0];
    assign p[1] = d_r[0] ^ d_r[1];
    assign p[2] = p[1] ^ d_r[2];
    assign p[3] = p[1] ^ (d_r[2] ^ d_r[3]);
    assign p[4] = p[3] ^ d_r[4];
    assign p[5] = p[3] ^ (d_r[4] ^ d_r[5]);
    assign p[6] = p[3] ^ ((d_r[4] ^ d_r[5]) ^ d_r[6]);
    assign p[7] = p[3] ^ ((d_r[4] ^ d_r[5]) ^ (d_r[6] ^ d_r[7]));
    // XNOR-chain variant equals prefix XOR with odd bits inverted
    wire [7:0] qm_lo = p ^ (ux_r ? 8'b10101010 : 8'b0);
    reg [8:0] qm_r; reg de_b; reg [1:0] ctrl_b;
    always @(posedge clk) if (ce) begin
        qm_r <= {~ux_r, qm_lo}; ctrl_b <= ctrl_a;
    end
    always @(posedge clk)
        if (reset) de_b <= 0; else if (ce) de_b <= de_a;

    // ---- B ----
    reg signed [5:0] diff_r; reg [8:0] qm_b; reg de_c; reg [1:0] ctrl_c;
    wire [3:0] n1q_w = pc8(qm_r[7:0]);
    always @(posedge clk) if (ce) begin
        diff_r <= $signed({1'b0, n1q_w, 1'b0}) - 6'sd8;  // n1q - n0q
        qm_b <= qm_r; ctrl_c <= ctrl_b;
    end
    always @(posedge clk)
        if (reset) de_c <= 0; else if (ce) de_c <= de_b;

    // ---- C ----
    // Symbol output at ce; disparity counter update deferred 2 sclk cycles
    // (EXP-0008 timing). Safe because ce spacing is 5 sclk/pixel: the next
    // symbol's branch decision sees the updated cnt. TB must use ce spacing.
    reg signed [7:0] cnt = 0;
    reg signed [7:0] dlt = 0;
    reg cupd = 0, cupd_d = 0;
    wire b1 = (cnt == 0) || (diff_r == 0);
    wire b2 = (cnt > 0 && diff_r > 0) || (cnt < 0 && diff_r < 0);
    always @(posedge clk) begin
        if (reset) begin
            cnt <= 0; cupd <= 0; cupd_d <= 0;
            q   <= 10'b1101010100;
        end else begin
            cupd_d <= cupd;
            if (cupd_d) cnt <= cnt + dlt;
            if (ce) begin
                cupd <= de_c;
                if (!de_c) begin
                    case (ctrl_c)
                        2'b00: q <= 10'b1101010100;
                        2'b01: q <= 10'b0010101011;
                        2'b10: q <= 10'b0101010100;
                        2'b11: q <= 10'b1010101011;
                    endcase
                end else if (b1) begin
                    q <= {~qm_b[8], qm_b[8], qm_b[8] ? qm_b[7:0] : ~qm_b[7:0]};
                    dlt <= qm_b[8] ? diff_r : -diff_r;
                end else if (b2) begin
                    q <= {1'b1, qm_b[8], ~qm_b[7:0]};
                    dlt <= (qm_b[8] ? 8'sd2 : 8'sd0) - diff_r;
                end else begin
                    q <= {1'b0, qm_b[8], qm_b[7:0]};
                    dlt <= diff_r - (qm_b[8] ? 8'sd0 : 8'sd2);
                end
            end else cupd <= 0;
        end
    end
endmodule
