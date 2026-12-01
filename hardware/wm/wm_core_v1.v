// WM-1 — same program representation as WM-0, different physical organisation.
// Changed (review A): slot file moved from flip-flops + 393 read multiplexers to
// two single-write/single-read BSRAM copies; slot initialisation, input load and
// output publication are sequential; instructions take 6 clocks instead of 2.
// Unchanged: instruction word, ABI slot numbers, ROM contents, semantics.
//
// Time cost: 6 clocks/micro-op (234 micro-ops -> ~1404 clocks/frame of the
// 450000 available at 27 MHz/60 Hz). Time is the cheap resource here.
module wm_core_v1 #(
    parameter ROM_FILE = "artifacts/wm/rom.mem",
    parameter MAP_FILE = "artifacts/wm/map.mem",
    parameter ROM_AW = 11,
    parameter TICK_DIV = 450000
) (
    input  wire        clk,
    input  wire        reset,
    input  wire        btn_left,
    input  wire        btn_right,
    input  wire        btn_jump,
    output reg signed [19:0] x,
    output reg signed [19:0] y,
    output reg signed [15:0] vx,
    output reg signed [15:0] vy,
    output reg         ground,
    output reg  [15:0] cam,
    output reg         dead,
    output reg         frame_done,
    output wire [19:0] dbg_airj        // ABI slot 9, for verification only
);
`include "wm_abi.vh"

    localparam S_IDLE = 3'd0, S_ZERO = 3'd1, S_INPUT = 3'd2,
               S_RUN = 3'd3, S_PUB = 3'd4;

    reg [35:0] rom [0:(1 << ROM_AW) - 1];
    reg [47:0] map [0:14];
    initial begin
        $readmemh(ROM_FILE, rom);
        $readmemh(MAP_FILE, map);
    end

    // ---- slot file: two BSRAM copies (one read port each) ----
    (* ram_style = "block" *) reg [19:0] slot_a [0:63];
    (* ram_style = "block" *) reg [19:0] slot_b [0:63];
    reg signed [19:0] slot_a_q = 0, slot_b_q = 0;  // signed: SRA/SLT
    reg [5:0] ra = 0, rb = 0, wa = 0;
    reg [19:0] wd = 0;
    reg we = 0;
    always @(posedge clk) begin
        if (we) begin
            slot_a[wa] <= wd;
            slot_b[wa] <= wd;
        end
        slot_a_q <= slot_a[ra];
        slot_b_q <= slot_b[rb];
    end

    // ---- instruction memory ----
    reg [ROM_AW-1:0] pc = 0, rom_addr = 0;
    reg [35:0] instr = 0;
    always @(posedge clk) instr <= rom[rom_addr];

    // ---- tick ----
    reg [18:0] tick_cnt = 0;
    reg tick = 0;
    always @(posedge clk) begin
        if (reset) begin tick_cnt <= 0; tick <= 0; end
        else if (tick_cnt == TICK_DIV - 1) begin tick_cnt <= 0; tick <= 1; end
        else begin tick_cnt <= tick_cnt + 1; tick <= 0; end
    end

    // ---- decode (from the registered instruction) ----
    wire [3:0] op = instr[35:32];
    wire [5:0] dst = instr[31:26];
    wire [5:0] srca = instr[25:20];
    wire [5:0] srcb = instr[5:0];
    wire [19:0] imm = instr[19:0];
    wire signed [19:0] imm_s = $signed(imm);

    wire [5:0] mcol = slot_a_q[5:0];
    wire [3:0] mrow = slot_b_q[3:0];
    wire map_in_range = (!slot_a_q[19]) && (slot_a_q < 48) &&
                        (!slot_b_q[19]) && (slot_b_q < 15);
    wire map_bit = map_in_range ? map[mrow][mcol] : 1'b0;

    reg [5:0] phase = 0;
    reg [2:0] st = S_IDLE;
    reg [6:0] cnt = 0;              // zeroing / publication counter
    reg cold_pending = 1'b1;
    reg [19:0] airj_r = 0;
    reg pub_prime = 0;

    assign dbg_airj = airj_r;

    wire jmp_taken = (op == 4'd9) ||
                     (op == 4'd10 && slot_a_q == 0) ||
                     (op == 4'd11 && slot_a_q != 0);
    wire [ROM_AW-1:0] target = imm[ROM_AW-1:0];

    reg [19:0] result;
    always @(*) begin
        case (op)
            4'd1: result = imm_s;
            4'd2: result = slot_a_q;
            4'd3: result = slot_a_q + imm_s;
            4'd4: result = slot_a_q + slot_b_q;
            4'd5: result = slot_a_q - imm_s;
            4'd6: result = slot_a_q - slot_b_q;
            4'd7: result = slot_a_q >>> imm[4:0];
            4'd8: result = {19'd0, map_bit};
            4'd12: result = slot_a_q & slot_b_q;
            4'd13: result = slot_a_q | slot_b_q;
            4'd14: result = {19'd0, (slot_a_q < slot_b_q)};
            default: result = 20'd0;
        endcase
    end

    always @(posedge clk) begin
        frame_done <= 1'b0;
        we <= 1'b0;
        if (reset) begin
            st <= S_IDLE; phase <= 0; cnt <= 0; pc <= 0;
            rom_addr <= 0; cold_pending <= 1'b1;
        end else case (st)
        S_IDLE: if (tick) begin
            cnt <= 0;
            // zero the slot file ONLY on a cold start: state must survive
            // between frames (the program owns initialisation, not the machine)
            st <= cold_pending ? S_ZERO : S_INPUT;
        end
        S_ZERO: begin
            we <= 1'b1; wa <= cnt[5:0]; wd <= 20'd0;
            if (cnt == 63) begin cnt <= 0; st <= S_INPUT; end
            else cnt <= cnt + 1;
        end
        S_INPUT: begin                          // sequential input load
            we <= 1'b1;
            case (cnt)
                0: begin wa <= S_IN_LEFT;  wd <= {19'd0, btn_left}; end
                1: begin wa <= S_IN_RIGHT; wd <= {19'd0, btn_right}; end
                2: begin wa <= S_IN_JUMP;  wd <= {19'd0, btn_jump}; end
                3: begin wa <= S_COLD;     wd <= {19'd0, cold_pending};
                          cold_pending <= 1'b0; end
                default: begin we <= 1'b0; wa <= 0; end
            endcase
            if (cnt == 4) begin
                cnt <= 0; phase <= 0; pc <= 0; rom_addr <= 0; st <= S_RUN;
            end else cnt <= cnt + 1;
        end
        S_RUN: begin
            // 6 phases: fetch, decode-latch, addr A, addr B, operand B, execute.
            // instr is a registered ROM output, so its fields are only valid
            // from phase 2 on (defect found in EXP-0012).
            case (phase)
                0: begin rom_addr <= pc; phase <= 1; end
                1: begin phase <= 2; end
                2: begin ra <= instr[25:20]; phase <= 3; end
                3: begin rb <= instr[5:0];  phase <= 4; end
                4: begin phase <= 5; end
                5: begin                                        // execute
                    if (op == 4'd15) begin
                        cnt <= 0; ra <= 0; pub_prime <= 0;
                        st <= S_PUB; phase <= 0;
                    end else if (op == 4'd9 || op == 4'd10 || op == 4'd11) begin
                        pc <= jmp_taken ? target : pc + 1; phase <= 0;
                    end else if (op == 4'd0) begin
                        pc <= pc + 1; phase <= 0;               // NOP advances
                    end else begin
                        we <= 1'b1; wa <= dst; wd <= result;
                        pc <= pc + 1; phase <= 0;
                    end
                end
                default: phase <= 0;
            endcase
        end
        S_PUB: begin                // sequential publication of ABI slots 0..8
            // registered RAM read: one priming cycle before the first capture
            if (!pub_prime) begin
                // registered RAM read: the address for the first capture must
                // already be presented one cycle ahead
                pub_prime <= 1'b1;
                ra <= 6'd1;
            end else begin
            case (cnt)
                6'd0: x <= slot_a_q;
                6'd1: y <= slot_a_q;
                6'd4: vx <= slot_a_q[15:0];
                6'd5: vy <= slot_a_q[15:0];
                6'd6: ground <= slot_a_q[0];
                6'd7: cam <= slot_a_q[15:0];
                6'd8: dead <= slot_a_q[0];
                6'd9: airj_r <= slot_a_q;
                default: ;
            endcase
            if (cnt == 9) begin          // slots 0..9 published, then done
                st <= S_IDLE; cnt <= 0; frame_done <= 1'b1;
            end else begin
                cnt <= cnt + 1;
                ra <= cnt[5:0] + 6'd2;
            end
            end
        end
        endcase
    end
endmodule
