// S2 substrate: 8x8 grid, 3 states (2 bits), 4 direct neighbours.
// Universal executor: next = rule2[self,up,down,left,right] (243 x 2 bits).
// Outside the grid counts as obstacle (2). Behaviour is the table = data.
module sub2_core #(
    parameter RULE_FILE = "artifacts/substrate/rules2.mem",
    parameter INIT_FILE = "artifacts/substrate/init2.mem",
    parameter SPEED_FILE = "artifacts/substrate/speed.mem"
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        run,
    input  wire        step,
    input  wire [15:0] stop_after,
    output wire [127:0] state_o,
    output wire [15:0] gencnt,
    output wire        gen_pulse,
    output wire        idle
);
    localparam N = 8;
    reg [1:0] rule2 [0:242];
    reg [1:0] init_mem [0:63];
    reg [23:0] speed_mem [0:0];
    initial begin
        $readmemh(RULE_FILE, rule2);
        $readmemh(INIT_FILE, init_mem);
        $readmemh(SPEED_FILE, speed_mem);
    end

    reg [1:0] cells [0:63];
    reg [1:0] ncells [0:63];
    reg [23:0] presc = 0;
    reg [15:0] gen_r = 0;
    reg gp = 0;
    localparam S_LOAD = 2'd0, S_IDLE = 2'd1, S_CALC = 2'd2, S_COPY = 2'd3;
    reg [1:0] st = S_LOAD;
    reg [6:0] i = 0;

    // neighbourhood of cell i (border = obstacle)
    wire [6:0] r = i[6:3];
    wire [6:0] c = i[2:0];
    wire [1:0] s  = cells[i];
    wire [1:0] up    = (r == 0) ? 2'd2 : cells[i - N];
    wire [1:0] down  = (r == N-1) ? 2'd2 : cells[i + N];
    wire [1:0] left  = (c == 0) ? 2'd2 : cells[i - 1];
    wire [1:0] right = (c == N-1) ? 2'd2 : cells[i + 1];
    wire [7:0] addr = (((s * 3 + up) * 3 + down) * 3 + left) * 3 + right;

    genvar gi;
    generate for (gi = 0; gi < 64; gi = gi + 1) begin : so
        assign state_o[gi*2 +: 2] = cells[gi];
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
