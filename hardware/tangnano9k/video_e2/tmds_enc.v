// DVI TMDS 8b/10b encoder, derived from the transition-minimization /
// DC-balancing rules; independently cross-checked against tools/tmds_ref.py.
// de=0 emits DVI control codes {c1,c0}.
module tmds_enc (
    input  wire       clk,      // pixel clock (or faster clock with ce)
    input  wire       ce,       // pixel-rate clock enable
    input  wire       reset,
    input  wire       de,
    input  wire [1:0] ctrl,     // {c1,c0} during blanking
    input  wire [7:0] d,
    output reg  [9:0] q
);
    // stage 1: transition minimization
    wire [3:0] n1 = d[0]+d[1]+d[2]+d[3]+d[4]+d[5]+d[6]+d[7];
    wire use_xnor = (n1 > 4) || (n1 == 4 && !d[0]);
    wire [8:0] qm;
    assign qm[0] = d[0];
    genvar i;
    generate for (i = 1; i < 8; i = i + 1) begin : xm
        assign qm[i] = use_xnor ? ~(qm[i-1] ^ d[i]) : (qm[i-1] ^ d[i]);
    end endgenerate
    assign qm[8] = ~use_xnor;

    wire [3:0] n1q = qm[0]+qm[1]+qm[2]+qm[3]+qm[4]+qm[5]+qm[6]+qm[7];
    wire [3:0] n0q = 4'd8 - n1q;

    reg signed [7:0] cnt = 0;

    always @(posedge clk) begin
        if (reset) begin
            cnt <= 0;
            q   <= 10'b1101010100;
        end else if (!ce) begin
            // hold
        end else if (!de) begin
            case (ctrl)
                2'b00: q <= 10'b1101010100;
                2'b01: q <= 10'b0010101011;
                2'b10: q <= 10'b0101010100;
                2'b11: q <= 10'b1010101011;
            endcase
        end else if (cnt == 0 || n1q == n0q) begin
            q <= {~qm[8], qm[8], qm[8] ? qm[7:0] : ~qm[7:0]};
            cnt <= cnt + (qm[8] ? (n1q - n0q) : (n0q - n1q));
        end else if ((cnt > 0 && n1q > n0q) || (cnt < 0 && n0q > n1q)) begin
            q <= {1'b1, qm[8], ~qm[7:0]};
            cnt <= cnt + (qm[8] ? 8'sd2 : 8'sd0) + (n0q - n1q);
        end else begin
            q <= {1'b0, qm[8], qm[7:0]};
            cnt <= cnt - (qm[8] ? 8'sd0 : 8'sd2) + (n1q - n0q);
        end
    end
endmodule
