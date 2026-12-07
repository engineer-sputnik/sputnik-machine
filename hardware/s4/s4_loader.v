// EXP-0046: configuration/transport for the S4 substrate — infrastructure, not part of the
// computational organisation. It moves bytes into the staging bank of s4_core, checks them,
// and operates the machine; it does not generate, interpret or decide anything about configs.
//
// Request : A5 34 CMD payload... CHK          CHK = (CMD + payload bytes) mod 256
//   01 S  : 64 bytes (state 0..15 per element)            05 ACT : sum_lo sum_hi (16-bit sum of all staged bytes)
//   02 C  : 256 bytes (bit7 border, bits5:0 address)      06 RST : -
//   03 P  : 128 bytes (own,port: lo hi of 16-bit mask)    07 STEP: n_lo n_hi (1..65535 generations)
//   04 T  : 256 bytes ({own,mask} -> 0..15)               08 READ: -
// Reply   : 35 A5 ST BANK CS_LO CS_HI GEN0..GEN3 [64 state bytes for READ] CHK
//   ST 00 ok  01 bad byte  02 bad checksum  03 bad cmd  04 timeout  05 incomplete config  06 busy  07 bad arg
// Activation needs S,C,P,T all received completely and the staged sum; a damaged frame
// clears the staging flags (everything must be reloaded). The active bank never changes on error.
module s4_loader #(
    parameter DIV = 234,                 // 27 MHz / 115200
    parameter TIMEOUT = 27_000_000 / 2   // clocks of silence inside a frame -> abort
) (
    input  wire clk, input wire reset, input wire rx,
    output reg  stg_we_S, output reg [5:0] stg_S_addr, output reg [3:0]  stg_S_data,
    output reg  stg_we_C, output reg [5:0] stg_C_addr, output reg [31:0] stg_C_data,
    output reg  stg_we_P, output reg [3:0] stg_P_addr, output reg [63:0] stg_P_data,
    output reg  stg_we_T, output reg [7:0] stg_T_addr, output reg [3:0]  stg_T_data,
    output reg  activate, output reg reset_state,
    output reg  step_req, output reg [15:0] step_n,
    input  wire busy, input wire [31:0] gen, input wire bank, input wire configured,
    output wire [5:0] rb_addr, input wire [3:0] state_probe,
    // reply memory (written here, read sequentially by the transmitter)
    input  wire [6:0] rb_rd_addr, output reg [7:0] rb_rd,
    output reg  [6:0] rlen, output reg tx_req, input wire tx_done
);
    wire [7:0] rx_byte; wire rx_valid;
    uart_rx #(.DIV(DIV)) rxu (.clk(clk), .rx(rx), .data(rx_byte), .valid(rx_valid));

    localparam S_IDLE=0, S_A5=1, S_CMD=2, S_DATA=3, S_SKIP=4, S_CHK=5, S_ACT=6,
               S_WBUSY=7, S_WDONE=8, S_RB=9, S_BUILD=10, S_HDR=11, S_CHKW=12, S_TXREQ=13, S_RESP=14, S_SETTLE=15;
    reg [3:0] st = S_IDLE;
    reg [7:0] cmd = 0, sum8 = 0;
    reg [8:0] idx = 0;          // payload bytes received so far
    reg [8:0] skip = 0;
    reg [15:0] fsum = 0;        // 16-bit sum of this frame's data bytes
    reg [15:0] stage_sum = 0;   // sum of all staged data bytes since the last activation / abort
    reg [15:0] cfg_sum = 0;     // sum of the ACTIVE configuration's bytes
    reg [15:0] exp_sum = 0;     // ACT: expected sum from the host
    reg [15:0] n_req = 0;
    reg [3:0] got = 0;          // S, C, P, T received completely
    reg [2:0] err = 0;
    reg [31:0] c_acc = 0; reg [63:0] p_acc = 0;
    reg [7:0] rbmem [0:74];          // reply bytes: 35 A5 ST BANK CS(2) GEN(4) [64 data] CHK
    reg [6:0] rb_i = 0;
    reg [3:0] hk = 0;                // header byte index
    reg [7:0] chk = 0;               // running sum of reply bytes (written as the last byte)
    always @(posedge clk) rb_rd <= rbmem[rb_rd_addr];
    reg [$clog2(TIMEOUT)-1:0] rxto = 0;
    wire timed_out = (rxto == TIMEOUT-1);
    wire [8:0] exp_len = exp_len_of(cmd);
    assign rb_addr = rb_i;

    always @(posedge clk) begin
        stg_we_S <= 0; stg_we_C <= 0; stg_we_P <= 0; stg_we_T <= 0;
        activate <= 0; reset_state <= 0; step_req <= 0; tx_req <= 0;
        if (reset) begin
            st <= S_IDLE; got <= 0; stage_sum <= 0; cfg_sum <= 0; err <= 0; rxto <= 0; hk <= 0; chk <= 0;
        end else begin
            if (st == S_A5 || st == S_CMD || st == S_DATA || st == S_SKIP || st == S_CHK) begin
                if (rx_valid) rxto <= 0; else if (!timed_out) rxto <= rxto + 1;
            end else rxto <= 0;
            if (timed_out && (st == S_CMD || st == S_DATA || st == S_SKIP || st == S_CHK)) begin
                err <= 4; got <= 0; stage_sum <= 0; st <= S_BUILD;
            end else if (timed_out && st == S_A5) st <= S_IDLE;    // stray A5: ignore silently
            else case (st)
            S_IDLE: if (rx_valid && rx_byte == 8'hA5) st <= S_A5;
            S_A5:   if (rx_valid) st <= (rx_byte == 8'h34) ? S_CMD : S_IDLE;
            S_CMD: if (rx_valid) begin
                cmd <= rx_byte; sum8 <= rx_byte; idx <= 0; fsum <= 0; err <= 0;
                if (rx_byte >= 8'h01 && rx_byte <= 8'h08) st <= (exp_len_of(rx_byte) == 0) ? S_CHK : S_DATA;
                else begin err <= 3; st <= S_BUILD; end
            end
            S_DATA: if (rx_valid) begin
                sum8 <= sum8 + rx_byte; fsum <= fsum + rx_byte;
                if (bad_byte(cmd, rx_byte)) begin
                    err <= 1; got <= 0; stage_sum <= 0; skip <= exp_len - idx; st <= S_SKIP;
                end else begin
                    case (cmd)
                    8'h01: begin stg_we_S <= 1; stg_S_addr <= idx[5:0]; stg_S_data <= rx_byte[3:0]; end
                    8'h02: begin
                        c_acc <= {rx_byte, c_acc[31:8]};
                        if (idx[1:0] == 2'b11) begin stg_we_C <= 1; stg_C_addr <= idx[7:2]; stg_C_data <= {rx_byte, c_acc[31:8]}; end
                    end
                    8'h03: begin
                        p_acc <= {rx_byte, p_acc[63:8]};
                        if (idx[2:0] == 3'b111) begin stg_we_P <= 1; stg_P_addr <= idx[6:3]; stg_P_data <= {rx_byte, p_acc[63:8]}; end
                    end
                    8'h04: begin stg_we_T <= 1; stg_T_addr <= idx[7:0]; stg_T_data <= rx_byte[3:0]; end
                    8'h05: if (idx == 0) exp_sum[7:0] <= rx_byte; else exp_sum[15:8] <= rx_byte;
                    8'h07: if (idx == 0) n_req[7:0] <= rx_byte; else n_req[15:8] <= rx_byte;
                    default: ;
                    endcase
                    idx <= idx + 1;
                    if (idx == exp_len - 1) st <= S_CHK;
                end
            end
            S_SKIP: if (rx_valid) begin skip <= skip - 1; if (skip == 1) st <= S_BUILD; end
            S_CHK: if (rx_valid) begin
                if (rx_byte == sum8) st <= S_ACT;
                else begin err <= 2; got <= 0; stage_sum <= 0; st <= S_BUILD; end
            end
            S_ACT: begin
                case (cmd)
                8'h01: begin got[0] <= 1; stage_sum <= stage_sum + fsum; end
                8'h02: begin got[1] <= 1; stage_sum <= stage_sum + fsum; end
                8'h03: begin got[2] <= 1; stage_sum <= stage_sum + fsum; end
                8'h04: begin got[3] <= 1; stage_sum <= stage_sum + fsum; end
                8'h05: begin
                    if (busy) err <= 6;
                    else if (got != 4'b1111) err <= 5;
                    else if (exp_sum != stage_sum) err <= 2;
                    else begin activate <= 1; cfg_sum <= stage_sum; got <= 0; stage_sum <= 0; end
                end
                8'h06: if (busy) err <= 6; else reset_state <= 1;
                8'h07: begin
                    if (busy) begin err <= 6; st <= S_BUILD; end
                    else if (n_req == 0) begin err <= 7; st <= S_BUILD; end
                    else begin step_req <= 1; step_n <= n_req; st <= S_WBUSY; end
                end
                8'h08: rb_i <= 0;
                default: ;
                endcase
                if (cmd != 8'h07) st <= S_SETTLE;                        // bank/gen of the reply = after the action
            end
            S_SETTLE: st <= S_BUILD;
            S_WBUSY: if (busy) st <= S_WDONE;                      // step started
            S_WDONE: if (!busy) st <= S_BUILD;                     // generations finished -> reply
            S_BUILD: begin                                         // what kind of reply
                rlen <= (cmd == 8'h08) ? 7'd75 : 7'd11;
                chk <= 0; hk <= 0; st <= S_HDR;
            end
            S_HDR: begin                                            // 10 header bytes, one per cycle
                rbmem[hk] <= hdr_byte(hk); chk <= chk + hdr_byte(hk);
                if (hk == 9) begin hk <= 0; st <= (cmd == 8'h08) ? S_RB : S_CHKW; end
                else hk <= hk + 1;
            end
            S_RB: begin
                rbmem[10 + rb_i] <= {4'b0, state_probe}; chk <= chk + {4'b0, state_probe};   // bytes 10..73 = states 0..63
                rb_i <= rb_i + 1;
                if (rb_i == 7'd63) st <= S_CHKW;
            end
            S_CHKW: begin rbmem[rlen - 1] <= chk; st <= S_TXREQ; end
            S_TXREQ: begin tx_req <= 1; st <= S_RESP; end
            S_RESP: if (tx_done) st <= S_IDLE;
            default: st <= S_IDLE;
            endcase
        end
    end

    function [8:0] exp_len_of; input [7:0] c; begin
        exp_len_of = (c == 8'h01) ? 9'd64 : (c == 8'h02) ? 9'd256 : (c == 8'h03) ? 9'd128 :
                     (c == 8'h04) ? 9'd256 : (c == 8'h05 || c == 8'h07) ? 9'd2 : 9'd0;
    end endfunction
    function bad_byte; input [7:0] c; input [7:0] b; begin
        bad_byte = ((c == 8'h01 || c == 8'h04) && b > 8'h0F) || (c == 8'h02 && b[6]);
    end endfunction
    function [7:0] hdr_byte; input [3:0] n; begin
        case (n)
        4'd0: hdr_byte = 8'h35; 4'd1: hdr_byte = 8'hA5; 4'd2: hdr_byte = {5'b0, err};
        4'd3: hdr_byte = {7'b0, bank}; 4'd4: hdr_byte = cfg_sum[7:0]; 4'd5: hdr_byte = cfg_sum[15:8];
        4'd6: hdr_byte = gen[7:0]; 4'd7: hdr_byte = gen[15:8]; 4'd8: hdr_byte = gen[23:16];
        default: hdr_byte = gen[31:24];
        endcase
    end endfunction
endmodule
