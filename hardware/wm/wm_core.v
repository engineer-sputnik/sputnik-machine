// WM executor — FROZEN. Game behaviour lives in ROM data, never here.
// Single clock domain (27 MHz board oscillator): no PLL, no CDC, no
// pipelining gymnastics. 2 cycles per micro-op (BRAM fetch + execute) leaves
// ~700 cycles/frame against a 450000-cycle budget at 60 Hz.
//
// Instruction word (fetch from BRAM, synchronous read):
//   op[35:32] dst[31:26] a[25:20] b_or_imm[19:0]
module wm_core #(
    parameter ROM_FILE = "artifacts/wm/rom.mem",
    parameter MAP_FILE = "artifacts/wm/map.mem",
    parameter ROM_AW = 11,
    parameter TICK_DIV = 450000        // 27 MHz / 60 Hz
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        btn_left,
    input  wire        btn_right,
    input  wire        btn_jump,
    output wire signed [19:0] x,
    output wire signed [19:0] y,
    output wire signed [15:0] vx,
    output wire signed [15:0] vy,
    output wire        ground,
    output wire [15:0] cam,
    output wire        dead,
    output wire        frame_done      // pulse: state is stable for this frame
);
`include "wm_abi.vh"

    reg [35:0] rom [0:(1 << ROM_AW) - 1];
    reg [47:0] map [0:14];
    initial begin
        $readmemh(ROM_FILE, rom);
        $readmemh(MAP_FILE, map);
    end

    reg [19:0] slots [0:63];
    reg [ROM_AW-1:0] pc = 0;
    reg [ROM_AW-1:0] raddr = 0;
    reg [35:0] instr = 0;
    reg running = 0;
    reg fetching = 0;
    reg done_r = 0;
    reg cold_pending = 1'b1;      // set by reset, cleared after first frame
    integer si;

    // ---- game tick: 60 Hz from the 27 MHz oscillator ----
    reg [18:0] tick_cnt = 0;
    reg tick = 0;
    always @(posedge clk) begin
        if (reset) begin tick_cnt <= 0; tick <= 0; end
        else if (tick_cnt == TICK_DIV - 1) begin tick_cnt <= 0; tick <= 1; end
        else begin tick_cnt <= tick_cnt + 1; tick <= 0; end
    end

    // ---- decode ----
    wire [3:0] op = instr[35:32];
    wire [5:0] dst = instr[31:26];
    wire [5:0] srca = instr[25:20];
    wire [19:0] imm = instr[19:0];
    wire signed [19:0] va = slots[srca];
    wire signed [19:0] vb = slots[imm[5:0]];
    wire signed [19:0] imm_s = $signed(imm);

    // map lookup: col = va, row = vb (0 when out of range)
    wire [5:0] mcol = va[5:0];
    wire [3:0] mrow = vb[3:0];
    wire map_in_range = (!va[19]) && (va < 48) && (!vb[19]) && (vb < 15);
    wire map_bit = map_in_range ? map[mrow][mcol] : 1'b0;

    reg signed [19:0] result;
    always @(*) begin
        case (op)
            4'd1: result = imm_s;                       // SETI
            4'd2: result = va;                          // MOV
            4'd3: result = va + imm_s;                  // ADD
            4'd4: result = va + vb;                     // ADDR
            4'd5: result = va - imm_s;                  // SUB
            4'd6: result = va - vb;                     // SUBR
            4'd7: result = va >>> imm[4:0];             // SRA
            4'd8: result = {19'd0, map_bit};            // TSOL
            4'd12: result = va & vb;                    // ANDR
            4'd13: result = va | vb;                    // ORR
            4'd14: result = {19'd0, (va < vb)};         // SLT (signed)
            default: result = 20'd0;
        endcase
    end

    wire jmp_taken =
        (op == 4'd9) ||
        (op == 4'd10 && va == 0) ||
        (op == 4'd11 && va != 0);
    wire [ROM_AW-1:0] target = imm[ROM_AW-1:0];

    always @(posedge clk) begin
        done_r <= 1'b0;
        if (reset) begin
            pc <= 0; raddr <= 0; running <= 0; fetching <= 0;
            cold_pending <= 1'b1;
            // clear the slot file explicitly: GSR/FF-init must not be the
            // reason simulation and hardware agree (EXP-0011).
            for (si = 0; si < 64; si = si + 1) slots[si] <= 20'd0;
        end else if (tick) begin
            // load inputs, start a new frame; slots keep their state
            slots[S_IN_LEFT]  <= {19'd0, btn_left};
            slots[S_IN_RIGHT] <= {19'd0, btn_right};
            slots[S_IN_JUMP]  <= {19'd0, btn_jump};
            slots[S_COLD]     <= cold_pending;   // only the first frame
            cold_pending <= 1'b0;
            pc <= 0;
            raddr <= 0;
            fetching <= 1;
            running <= 1;
        end else if (running) begin
            if (fetching) begin
                instr <= rom[raddr];
                fetching <= 0;
            end else if (op == 4'd0) begin          // NOP: advances PC like
                pc <= pc + 1;                       // every non-branch op
                raddr <= pc + 1;
                fetching <= 1;
            end else if (op == 4'd15) begin         // HALT
                running <= 0;
                done_r <= 1;
            end else begin
                if (op == 4'd9 || op == 4'd10 || op == 4'd11) begin
                    pc <= jmp_taken ? target : pc + 1;
                end else begin
                    slots[dst] <= result;
                    pc <= pc + 1;
                end
                raddr <= jmp_taken ? target : pc + 1;
                fetching <= 1;
            end
        end
    end

    assign frame_done = done_r;
    assign x = slots[S_X];
    assign y = slots[S_Y];
    assign vx = slots[S_VX][15:0];
    assign vy = slots[S_VY][15:0];
    assign ground = slots[S_GROUND][0];
    assign cam = slots[S_CAM][15:0];
    assign dead = slots[S_DEAD][0];
endmodule
