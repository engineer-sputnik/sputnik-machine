// S1 substrate — FIXED experimental environment. No light effects live here.
// All behaviour comes from four data files:
//   rules.mem    4096 x 4 bits: next = T[ left ][ self ][ right ]
//   init.mem     64  x 4 bits: initial cells states
//   speed.mem    1   x 24 bits: clocks per generation
//   readout.mem  6   x 8 bits: cells index shown on each LED
// The HDL is written once; experiments change only the files above.
module sub_core #(
    parameter N = 64,
    parameter RULE_FILE = "artifacts/substrate/rules.mem",
    parameter INIT_FILE = "artifacts/substrate/init.mem",
    parameter SPEED_FILE = "artifacts/substrate/speed.mem",
    parameter READOUT_FILE = "artifacts/substrate/readout.mem"
) (
    input  wire       clk,
    input  wire       reset,
    input  wire       run,        // continuous execution
    input  wire       step,       // one generation per pulse-level request
    input  wire [15:0] stop_after, // 0 = never freeze; N = freeze after N gens
    output wire [4:0] led,        // 1 = lit; all five pins are active high
    output wire [255:0] state_o,  // observation only: all 64 cells, 4 bits each
    output wire [15:0] gencnt,       // generation counter
    output wire       gen_pulse,
    output wire       idle          // st == S_IDLE (step handshake)
);
    reg [3:0] rule [0:4095];
    reg [3:0] init_mem [0:N-1];
    reg [23:0] speed_mem [0:0];
    reg [7:0] ro [0:4];
    initial begin
        $readmemh(RULE_FILE, rule);
        $readmemh(INIT_FILE, init_mem);
        $readmemh(SPEED_FILE, speed_mem);
        $readmemh(READOUT_FILE, ro);
    end

    reg [3:0] cells [0:N-1];
    reg [3:0] ncells [0:N-1];
    reg [11:0] raddr = 0;
    reg [3:0] rule_q = 0;

    // generation = 3 phases per cell (address, wait for BRAM, write) + copy
    localparam S_LOAD = 3'd0, S_IDLE = 3'd1, S_ADDR = 3'd2,
               S_RD = 3'd3, S_WR = 3'd4, S_COPY = 3'd5;
    reg [2:0] st = S_LOAD;
    reg [6:0] idx = 0;
    reg [23:0] presc = 0;
    reg [15:0] gen_r = 0;
    reg gp = 0;

    wire [6:0] iL = (idx == 0) ? (N - 1) : (idx - 1);
    wire [6:0] iR = (idx == N - 1) ? 0 : (idx + 1);

    always @(posedge clk) rule_q <= rule[raddr];

    always @(posedge clk) begin
        gp <= 1'b0;
        if (reset) begin
            st <= S_LOAD; idx <= 0; presc <= 0; gen_r <= 0;
        end else if (st == S_LOAD) begin
            cells[idx] <= init_mem[idx];
            if (idx == N - 1) begin idx <= 0; st <= S_IDLE; end
            else idx <= idx + 1;
        end else if (st == S_IDLE) begin
            if (stop_after != 0 && gen_r >= stop_after) begin
                presc <= 0;                 // frozen: deterministic stop
            end else if (step) begin
                presc <= 0; idx <= 0; st <= S_ADDR;
            end else if (run) begin
                if (presc >= speed_mem[0] - 1) begin
                    presc <= 0; idx <= 0; st <= S_ADDR;
                end else presc <= presc + 1;
            end
        end else if (st == S_ADDR) begin
            raddr <= {cells[iL], cells[idx], cells[iR]};
            st <= S_RD;
        end else if (st == S_RD) begin
            st <= S_WR;          // rule_q latches at the end of this phase
        end else if (st == S_WR) begin
            ncells[idx] <= rule_q;
            if (idx == N - 1) begin idx <= 0; st <= S_COPY; end
            else begin idx <= idx + 1; st <= S_ADDR; end
        end else if (st == S_COPY) begin
            cells[idx] <= ncells[idx];
            if (idx == N - 1) begin
                idx <= 0; st <= S_IDLE;
                gen_r <= gen_r + 1; gp <= 1'b1;
            end else idx <= idx + 1;
        end
    end

    assign led[0] = cells[ro[0]][0];
    assign led[1] = cells[ro[1]][0];
    assign led[2] = cells[ro[2]][0];
    assign led[3] = cells[ro[3]][0];
    assign led[4] = cells[ro[4]][0];
    assign gencnt = gen_r;
    // observation port: cell i occupies state_o[4i +: 4]; purely passive
    genvar gi;
    generate for (gi = 0; gi < N; gi = gi + 1) begin : state_out
        assign state_o[gi * 4 +: 4] = cells[gi];
    end endgenerate
    assign gen_pulse = gp;
    assign idle = (st == S_IDLE);
endmodule
