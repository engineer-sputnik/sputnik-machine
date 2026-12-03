// S2-path substrate: 8x8 cells, 5-bit state (mark3 + parent2).
// Universal executor over (own state, 4 directional feature bits, phase).
// Rule = 1024 x 5 bits table (data). Features are substrate mechanics:
//   phase 0: f_d = neighbour mark in {reached, path, src-reached, src-path}
//   phase 1: f_d = neighbour mark == path AND neighbour parent == opp(d)
// Phase switches at generation T (data). B is seeded as path at the boundary
// only if it was reached; the source joins the path only when pointed to.
module sub2p_core #(
    parameter RULE_FILE = "artifacts/substrate/rules2p.mem",
    parameter INIT_FILE = "artifacts/substrate/init2p.mem",
    parameter SPEED_FILE = "artifacts/substrate/speed.mem",
    parameter T_FILE = "artifacts/substrate/tswitch.mem",
    parameter B_FILE = "artifacts/substrate/bpos.mem"
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        run,
    input  wire        step,
    input  wire [15:0] stop_after,
    output wire [319:0] state_o,
    output wire [15:0] gencnt,
    output wire        gen_pulse,
    output wire        idle
);
    localparam N = 8;
    reg [4:0] rule2 [0:1023];
    reg [4:0] init_mem [0:63];
    reg [23:0] speed_mem [0:0];
    reg [15:0] t_mem [0:0];
    reg [5:0] b_mem [0:0];
    initial begin
        $readmemh(RULE_FILE, rule2);
        $readmemh(INIT_FILE, init_mem);
        $readmemh(SPEED_FILE, speed_mem);
        $readmemh(T_FILE, t_mem);
        $readmemh(B_FILE, b_mem);
    end

    reg [4:0] cells [0:63];
    reg [4:0] ncells [0:63];
    reg [23:0] presc = 0;
    reg [15:0] gen_r = 0;
    reg gp = 0;
    localparam S_LOAD = 2'd0, S_IDLE = 2'd1, S_CALC = 2'd2, S_COPY = 2'd3;
    reg [1:0] st = S_LOAD;
    reg [6:0] i = 0;

    wire phase = (gen_r >= t_mem[0]);
    wire [6:0] r = i[6:3];
    wire [6:0] c = i[2:0];
    wire [4:0] s = cells[i];
    wire [4:0] nup    = (r == 0)     ? 5'd12 : cells[i - N];  // obstacle mark3
    wire [4:0] ndown  = (r == N - 1) ? 5'd12 : cells[i + N];
    wire [4:0] nleft  = (c == 0)     ? 5'd12 : cells[i - 1];
    wire [4:0] nright = (c == N - 1) ? 5'd12 : cells[i + 1];
    wire [2:0] mup = nup[4:2], mdown = ndown[4:2];
    wire [2:0] mleft = nleft[4:2], mright = nright[4:2];
    wire f_up    = phase ? ((mup == 3'd2)    && (nup[1:0] == 2'd1))
                         : (mup == 1 || mup == 2 || mup == 4 || mup == 5);
    wire f_down  = phase ? ((mdown == 3'd2)  && (ndown[1:0] == 2'd0))
                         : (mdown == 1 || mdown == 2 || mdown == 4 || mdown == 5);
    wire f_left  = phase ? ((mleft == 3'd2)  && (nleft[1:0] == 2'd3))
                         : (mleft == 1 || mleft == 2 || mleft == 4 || mleft == 5);
    wire f_right = phase ? ((mright == 3'd2) && (nright[1:0] == 2'd2))
                         : (mright == 1 || mright == 2 || mright == 4 || mright == 5);
    wire [3:0] f = {f_right, f_left, f_down, f_up};
    wire [9:0] addr = {phase, s, f};

    genvar gi;
    generate for (gi = 0; gi < 64; gi = gi + 1) begin : so
        assign state_o[gi*5 +: 5] = cells[gi];
    end endgenerate

    always @(posedge clk) begin
        gp <= 0;
        if (reset) begin
            st <= S_LOAD; i <= 0; presc <= 0; gen_r <= 0;
        end else case (st)
            S_LOAD: begin
                cells[i] <= init_mem[i];
                if (i == 63) begin i <= 0; st <= S_IDLE; end
                else i <= i + 1;
            end
            S_IDLE: begin
                if (gen_r == t_mem[0] && cells[b_mem[0]][4:2] == 3'd1)
                    cells[b_mem[0]] <= {3'd2, cells[b_mem[0]][1:0]};
                if (stop_after != 0 && gen_r >= stop_after) presc <= 0;
                else if (step) begin presc <= 0; i <= 0; st <= S_CALC; end
                else if (run) begin
                    if (presc >= speed_mem[0] - 1) begin
                        presc <= 0; i <= 0; st <= S_CALC;
                    end else presc <= presc + 1;
                end
            end
            S_CALC: begin
                ncells[i] <= rule2[addr];
                if (i == 63) begin i <= 0; st <= S_COPY; end
                else i <= i + 1;
            end
            S_COPY: begin
                cells[i] <= ncells[i];
                if (i == 63) begin
                    i <= 0; st <= S_IDLE; gen_r <= gen_r + 1; gp <= 1;
                end else i <= i + 1;
            end
        endcase
    end
    assign gencnt = gen_r;
    assign gen_pulse = gp;
    assign idle = (st == S_IDLE);
endmodule
