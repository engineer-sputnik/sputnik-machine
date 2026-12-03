// S3: universal executor of the reviewer's two-table organisation.
// P[own][dir][neighbour] = 1-bit perception (64 x 16-bit masks, data).
// T[own][mask] = new 4-bit state (16 x 16 nibbles, data).
// No phases, no timers, no special source/target operations in HDL.
module sub3_core #(
    parameter P_FILE = "artifacts/substrate/p3.mem",
    parameter T_FILE = "artifacts/substrate/t3.mem",
    parameter INIT_FILE = "artifacts/substrate/init3.mem",
    parameter SPEED_FILE = "artifacts/substrate/speed.mem"
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        run,
    input  wire        step,
    input  wire [15:0] stop_after,
    output wire [255:0] state_o,
    output wire [15:0] gencnt,
    output wire        gen_pulse,
    output wire        idle
);
    localparam N = 8;
    reg [15:0] pmem [0:63];
    reg [3:0] tmem [0:255];
    reg [3:0] init_mem [0:63];
    reg [23:0] speed_mem [0:0];
    initial begin
        $readmemh(P_FILE, pmem);
        $readmemh(T_FILE, tmem);
        $readmemh(INIT_FILE, init_mem);
        $readmemh(SPEED_FILE, speed_mem);
    end

    reg [3:0] cells [0:63];
    reg [3:0] ncells [0:63];
    reg [23:0] presc = 0;
    reg [15:0] gen_r = 0;
    reg gp = 0;
    localparam S_LOAD = 2'd0, S_IDLE = 2'd1, S_CALC = 2'd2, S_COPY = 2'd3;
    reg [1:0] st = S_LOAD;
    reg [6:0] i = 0;

    wire [6:0] r = i[6:3];
    wire [6:0] c = i[2:0];
    wire [3:0] s = cells[i];
    wire [3:0] nup    = (r == 0)     ? 4'd1 : cells[i - N];
    wire [3:0] ndown  = (r == N - 1) ? 4'd1 : cells[i + N];
    wire [3:0] nleft  = (c == 0)     ? 4'd1 : cells[i - 1];
    wire [3:0] nright = (c == N - 1) ? 4'd1 : cells[i + 1];
    wire pu = pmem[{s, 2'd0}][nup];
    wire pd = pmem[{s, 2'd1}][ndown];
    wire pl = pmem[{s, 2'd2}][nleft];
    wire pr = pmem[{s, 2'd3}][nright];
    wire [3:0] mask = {pr, pl, pd, pu};
    wire [7:0] taddr = {s, mask};

    genvar gi;
    generate for (gi = 0; gi < 64; gi = gi + 1) begin : so
        assign state_o[gi*4 +: 4] = cells[gi];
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
                ncells[i] <= tmem[taddr];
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
