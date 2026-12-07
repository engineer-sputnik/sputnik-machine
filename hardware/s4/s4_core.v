// EXP-0046: S4 on FPGA — substrate/sub4_model.py semantics, not extended.
// 64 elements x 4 bits, four ports. P[own][port] (16-bit perceived-value set), T[own][mask],
// C[element][port] (6-bit neighbour address or border, perceived as state 1), S = initial state.
// Two banks of P/T/C/S: the loader writes the INACTIVE bank; activation flips the bank and
// resets the state (atomic). Every generation is computed from the complete previous state.
module s4_core (
    input  wire clk, input wire reset,
    // staging writes (into the inactive bank)
    input  wire stg_we_S, input  wire [5:0] stg_S_addr, input  wire [3:0]  stg_S_data,
    input  wire stg_we_C, input  wire [5:0] stg_C_addr, input  wire [31:0] stg_C_data,  // 4 ports x {border, 00, addr[5:0]}
    input  wire stg_we_P, input  wire [3:0] stg_P_addr, input  wire [63:0] stg_P_data,  // own -> 4 ports x 16 bits
    input  wire stg_we_T, input  wire [7:0] stg_T_addr, input  wire [3:0]  stg_T_data,  // {own, mask}
    input  wire activate,      // pulse (idle): bank <= ~bank, state <= S, gen <= 0
    input  wire reset_state,   // pulse (idle): state <= S, gen <= 0
    input  wire step_req,      // pulse (idle): run step_n generations
    input  wire [15:0] step_n,
    output wire busy, output reg [31:0] gen = 0, output wire bank, output wire configured,
    input  wire [5:0] rb_addr, output wire [3:0] state_probe
);
    reg [3:0]  S0 [0:63];  reg [3:0]  S1 [0:63];
    reg [31:0] C0 [0:63];  reg [31:0] C1 [0:63];
    reg [63:0] P0 [0:15];  reg [63:0] P1 [0:15];
    reg [3:0]  T0 [0:255]; reg [3:0]  T1 [0:255];
    reg bank_r = 0, configured_r = 0;
    assign bank = bank_r; assign configured = configured_r;
    integer i;
    always @(posedge clk) begin
        if (stg_we_S) begin if (bank_r) S0[stg_S_addr] <= stg_S_data; else S1[stg_S_addr] <= stg_S_data; end
        if (stg_we_C) begin if (bank_r) C0[stg_C_addr] <= stg_C_data; else C1[stg_C_addr] <= stg_C_data; end
        if (stg_we_P) begin if (bank_r) P0[stg_P_addr] <= stg_P_data; else P1[stg_P_addr] <= stg_P_data; end
        if (stg_we_T) begin if (bank_r) T0[stg_T_addr] <= stg_T_data; else T1[stg_T_addr] <= stg_T_data; end
    end

    // ---- machine state (registers) ----
    reg [3:0] state [0:63];
    reg [3:0] nxt [0:63];
    integer j;
    initial begin
        for (j = 0; j < 64; j = j + 1) begin state[j] = 0; nxt[j] = 0; end
        for (j = 0; j < 64; j = j + 1) begin S0[j] = 0; S1[j] = 0; end
    end
    assign state_probe = state[rb_addr];

    // ---- synchronous reads of the active bank (BRAM / LUTRAM friendly) ----
    reg [5:0]  c_addr = 0; reg [31:0] c_rd = 0;
    reg [3:0]  p_addr = 0; reg [63:0] p_rd = 0;
    reg [7:0]  t_addr = 0; reg [3:0]  t_rd = 0;
    always @(posedge clk) begin
        c_rd <= bank_r ? C1[c_addr] : C0[c_addr];
        p_rd <= bank_r ? P1[p_addr] : P0[p_addr];
        t_rd <= bank_r ? T1[t_addr] : T0[t_addr];
    end

    // ---- generation engine: one element per 9 cycles, full synchronous update ----
    // (neighbour and own states are read through one time-multiplexed mux; P and T reads
    //  are synchronous LUTRAM/BRAM ports, hence one wait cycle after each address)
    localparam ST_IDLE = 0, ST_NB0 = 1, ST_NB = 2, ST_NB1 = 3, ST_OWN = 4, ST_PW = 5, ST_PC = 6, ST_TW = 7, ST_TC = 8, ST_COPY = 9;
    reg [3:0] st = ST_IDLE;
    reg [5:0] e = 0;
    reg [15:0] left = 0;
    reg busy_r = 0;
    assign busy = busy_r;
    reg [1:0] k = 0;                      // neighbour index 0..3
    reg [3:0] own_r = 0;
    reg [3:0] nb0 = 0, nb1 = 0, nb2 = 0, nb3 = 0;
    reg [5:0] sel = 0;                    // state mux address
    wire [3:0] sel_state = state[sel];
    wire [3:0] mask = { p_rd[48 + nb3], p_rd[32 + nb2], p_rd[16 + nb1], p_rd[0 + nb0] };
    wire       nb_border = c_rd[8*k + 7];                // border port: perceived as state 1
    wire [3:0] nb_val = nb_border ? 4'd1 : sel_state;

    always @(posedge clk) begin
        if (reset) begin
            st <= ST_IDLE; busy_r <= 0; gen <= 0; bank_r <= 0; configured_r <= 0;
            for (i = 0; i < 64; i = i + 1) state[i] <= 0;
        end else if (activate && !busy_r) begin
            bank_r <= ~bank_r; configured_r <= 1; gen <= 0;
            for (i = 0; i < 64; i = i + 1) state[i] <= bank_r ? S0[i] : S1[i];
        end else if (reset_state && !busy_r) begin
            gen <= 0;
            for (i = 0; i < 64; i = i + 1) state[i] <= bank_r ? S1[i] : S0[i];
        end else if (step_req && !busy_r && step_n != 0) begin
            busy_r <= 1; left <= step_n; e <= 0; c_addr <= 0; k <= 0; sel <= 0; st <= ST_NB0;
        end else case (st)
            ST_IDLE: ;
            ST_NB0: st <= ST_NB1;                                          // c_addr was set last cycle: c_rd valid next cycle
            ST_NB1: begin sel <= c_rd[5:0]; st <= ST_NB; end             // next element: c_rd valid, select neighbour 0
            ST_NB: begin                                   // c_rd = C[e]: neighbour k through the shared mux
                case (k)
                2'd0: nb0 <= nb_val; 2'd1: nb1 <= nb_val; 2'd2: nb2 <= nb_val; default: nb3 <= nb_val;
                endcase
                k <= k + 1;
                if (k == 3) begin sel <= e; st <= ST_OWN; end
                else sel <= c_rd[8*k + 8 +: 6];
            end
            ST_OWN: begin own_r <= sel_state; p_addr <= sel_state; st <= ST_PW; end
            ST_PW: st <= ST_PC;                                          // P[own] arrives in p_rd next cycle
            ST_PC: begin t_addr <= {own_r, mask}; st <= ST_TW; end       // T[{own,mask}] address
            ST_TW: st <= ST_TC;                                          // T data arrives in t_rd next cycle
            ST_TC: begin
                nxt[e] <= t_rd;
                if (e == 63) st <= ST_COPY;
                else begin e <= e + 1; c_addr <= e + 1; k <= 0; st <= ST_NB0; end
            end
            ST_COPY: begin
                for (i = 0; i < 64; i = i + 1) state[i] <= nxt[i];      // next generation, all at once
                gen <= gen + 1; left <= left - 1;
                if (left == 1) begin busy_r <= 0; st <= ST_IDLE; end
                else begin e <= 0; c_addr <= 0; k <= 0; st <= ST_NB0; end
            end
            default: st <= ST_IDLE;
        endcase
    end
endmodule
