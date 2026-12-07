// EXP-0043: network of table transformations with state latching.
// HDL only reads ROMs, wires fields, selects and latches state. All game rules
// (gravity, motion, collision, scoring, restart) live in the data tables.
module flappy_core #(
    parameter E_FILE = "artifacts/flappy/E.mem",
    parameter V_FILE = "artifacts/flappy/V.mem",
    parameter M_FILE = "artifacts/flappy/M.mem",
    parameter W_FILE = "artifacts/flappy/W.mem",
    parameter A_FILE = "artifacts/flappy/A.mem",
    parameter K_FILE = "artifacts/flappy/K.mem",
    parameter I_FILE = "artifacts/flappy/I.mem",
    parameter TICK = 450000
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        btn,          // normalized: 1 = pressed
    output reg  [8:0]  q,
    output reg  [7:0]  y,
    output reg  [4:0]  v,
    output reg  [15:0] score,
    output reg         dead,
    output reg         held,
    output wire [63:0] wrow,         // W[q] for renderer
    output wire        tick,
    output wire        done,
    output wire        ttgl,
    // EXP-0045: V table as two banks (active / loading). Behaviour changes by data only.
    input  wire        ld_we,        // write ld_data into the INACTIVE bank at ld_addr
    input  wire [5:0]  ld_addr,
    input  wire [4:0]  ld_data,
    input  wire        apply,        // pulse: at the next tick boundary swap banks + reset state
    output wire        bank,         // active bank index
    input  wire [5:0]  probe_addr,   // checksum probe reads the ACTIVE bank
    output wire [4:0]  v_probe
);
    reg [0:0] E [0:3];
    reg [4:0] V0 [0:63];
    reg [4:0] V1 [0:63];
    reg [8:0] M [0:8191];
    reg [63:0] W [0:511];
    reg [0:0] A [0:1023];
    reg [3:0] K [0:15];
    reg [8:0] I [0:511];
    initial begin
        $readmemh(E_FILE, E); $readmemh(V_FILE, V0); $readmemh(V_FILE, V1); $readmemh(M_FILE, M);
        $readmemh(W_FILE, W); $readmemh(A_FILE, A); $readmemh(K_FILE, K);
        $readmemh(I_FILE, I);
    end

    // ---- V banks: both start with the built-in table; loader writes the inactive bank ----
    reg bank_r = 0;
    reg apply_p = 0;
    assign bank = bank_r;
    assign v_probe = bank_r ? V1[probe_addr] : V0[probe_addr];
    always @(posedge clk) begin
        if (ld_we) begin
            if (bank_r) V0[ld_addr] <= ld_data;
            else        V1[ld_addr] <= ld_data;
        end
    end

    reg [20:0] presc = 0;   // 21 bit: TICK up to 1350000 (20 Hz)
    reg tk = 0;
    reg dn = 0;
    reg tt = 0;
    reg b_r = 0;
    reg [0:0] e_r; reg [8:0] qn_r; reg [63:0] row_r;
    reg [4:0] vn_r; reg [8:0] m_r; reg [0:0] coll_r; reg [3:0] mode_r;
    reg [8:0] r0_r, r1_r;
    localparam S_IDLE=0, S_E=1, S_W=2, S_M=3, S_A=4, S_K=5, S_I0=6, S_I1=7, S_L=8;
    reg [3:0] st = S_IDLE;

    wire [63:0] w_q = W[q];
    wire [4:0] v_act = bank_r ? V1[{v, e_r}] : V0[{v, e_r}];
    assign wrow = w_q;
    assign tick = tk;
    assign done = dn;
    assign ttgl = tt;
    wire [7:0] yn_w = m_r[7:0];
    wire [1:0] kind_w = row_r[10:9];
    wire a_bit = A[{kind_w, yn_w}];
    wire [15:0] cand_score = {r1_r[7:0], r0_r[7:0]};

    always @(posedge clk) begin
        tk <= 0; dn <= 0;
        if (reset) begin
            q<=0; y<=120; v<=8; score<=0; dead<=0; held<=0;
            presc<=0; st<=S_IDLE; dn<=0; tt<=0; bank_r<=0; apply_p<=0;
        end else begin
            if (apply) apply_p <= 1;
            case (st)
            S_IDLE: begin
                // activation is atomic: only between ticks, never inside a step
                if (apply_p) begin
                    apply_p<=0; bank_r<=~bank_r;
                    q<=0; y<=120; v<=8; score<=0; dead<=0; held<=btn; presc<=0; tt<=~tt;
                end
                else if (presc >= TICK-1) begin
                    presc<=0; b_r<=btn; tk<=1; st<=S_E;
                end else presc<=presc+1;
            end
            S_E: begin
                e_r <= E[{held, b_r}];
                qn_r <= w_q[8:0];
                st<=S_W;
            end
            S_W: begin
                row_r <= W[qn_r];
                vn_r <= v_act;
                st<=S_M;
            end
            S_M: begin
                m_r <= M[{y, vn_r}];
                st<=S_A;
            end
            S_A: begin
                coll_r <= m_r[8] | ~a_bit;
                st<=S_K;
            end
            S_K: begin
                mode_r <= K[{dead, e_r, coll_r, row_r[11]}];
                st<=S_I0;
            end
            S_I0: begin
                r0_r <= I[{score[7:0], mode_r[3]}];
                st<=S_I1;
            end
            S_I1: begin
                r1_r <= I[{score[15:8], r0_r[8]}];
                st<=S_L;
            end
            S_L: begin
                case (mode_r[1:0])
                2'd0: begin q<=qn_r; y<=yn_w; v<=vn_r; score<=cand_score; dead<=mode_r[2]; end
                2'd1: begin /* hold */ end
                2'd2: begin q<=0; y<=120; v<=8; score<=0; dead<=0; end
                endcase
                held <= b_r;
                dn<=1; tt<=~tt;
                st<=S_IDLE;
            end
            endcase
        end
    end
endmodule
