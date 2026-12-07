// EXP-0045: experimental infrastructure — receives a 64 x 5-bit V table over UART
// into the INACTIVE bank of flappy_core and requests activation. It does not generate,
// interpret or decide anything about behaviour: transport, integrity check, activation.
//
// Host -> FPGA frame:  A5 56 LEN [DATA x LEN] CHK      (CHK = sum(DATA) mod 256)
//   LEN = 00 : query active configuration (no DATA, no CHK)
//   LEN = 40 : 64 data bytes, each 0..31 (5-bit), followed by CHK
// FPGA -> host reply: 5A A5 STATUS BANK XOR SUM_LO SUM_HI   (XOR/SUM over the active bank)
//   STATUS 00 ok (activated / query)  01 byte>31  02 bad checksum  03 bad header  04 timeout
// A frame that is incomplete or damaged never changes the active bank.
module flappy_vloader #(
    parameter DIV = 234,              // 27 MHz / 115200
    parameter TIMEOUT = 27_000_000 / 2 // clocks of silence inside a frame -> abort
) (
    input  wire clk, input wire reset,
    input  wire rx,
    // storage interface (flappy_core)
    output reg  ld_we, output reg [5:0] ld_addr, output reg [4:0] ld_data,
    output reg  apply,
    input  wire bank,
    output wire [5:0] probe_addr, input wire [4:0] v_probe,
    // reply (flappy_uart_io latches rbuf on rreq)
    output reg [55:0] rbuf,        // 7 reply bytes, [7:0] first on the wire
    output reg rreq,
    input  wire resp_ack,          // transmitter started the reply: slot free again
    output wire busy
);
    wire [7:0] rx_byte; wire rx_valid;
    uart_rx #(.DIV(DIV)) rxu (.clk(clk), .rx(rx), .data(rx_byte), .valid(rx_valid));

    localparam S_IDLE=0, S_A5=1, S_LEN=2, S_DATA=3, S_SKIP=4, S_CHK=5,
               S_FLIP=6, S_SCAN=7, S_RESP=8;
    reg [3:0] st = S_IDLE;
    reg [6:0] idx = 0;        // data bytes received so far (frame of 64)
    reg [7:0] sum = 0;        // running sum of data bytes
    reg [2:0] err = 0;
    reg [6:0] skip = 0;       // bytes left to swallow after an error
    reg [4:0] xor_acc = 0; reg [10:0] sum_acc = 0;
    reg [6:0] scan_i = 0;
    reg bank_c = 0;
    reg [$clog2(TIMEOUT)-1:0] rxto = 0;
    wire timed_out = (rxto == TIMEOUT-1);
    wire [4:0] xor_nxt = xor_acc ^ v_probe;      // accumulation including probe_addr == 63
    wire [10:0] sum_nxt = sum_acc + v_probe;
    assign busy = (st != S_IDLE);
    assign probe_addr = scan_i[5:0];

    always @(posedge clk) begin
        ld_we <= 0; apply <= 0; rreq <= 0;
        if (reset) begin
            st <= S_IDLE; idx <= 0; sum <= 0; err <= 0; scan_i <= 0; rxto <= 0;
            xor_acc <= 0; sum_acc <= 0; ld_we <= 0; apply <= 0; rreq <= 0;
        end else begin
            // silence timeout inside a frame
            if ((st == S_A5) || (st == S_LEN) || (st == S_DATA) || (st == S_SKIP) || (st == S_CHK)) begin
                if (rx_valid) rxto <= 0; else if (!timed_out) rxto <= rxto + 1;
            end else rxto <= 0;
            if (timed_out) begin
                if (st == S_A5) st <= S_IDLE;              // stray A5: ignore silently
                else if (st != S_IDLE) begin err <= 4; st <= S_SCAN; end
            end else case (st)
            S_IDLE:  if (rx_valid && rx_byte == 8'hA5) st <= S_A5;
            S_A5:    if (rx_valid) st <= (rx_byte == 8'h56) ? S_LEN : S_IDLE;
            S_LEN: if (rx_valid) begin
                xor_acc <= 0; sum_acc <= 0; scan_i <= 0;
                if (rx_byte == 8'h00) begin err <= 0; st <= S_SCAN; end          // query
                else if (rx_byte == 8'h40) begin err <= 0; idx <= 0; sum <= 0; st <= S_DATA; end
                else begin err <= 3; st <= S_SCAN; end                              // bad header
            end
            S_DATA: if (rx_valid) begin
                if (rx_byte > 8'h1F) begin err <= 1; skip <= 7'd64 - idx; st <= S_SKIP; end
                else begin
                    ld_we <= 1; ld_addr <= idx[5:0]; ld_data <= rx_byte[4:0];
                    sum <= sum + rx_byte; idx <= idx + 1;
                    if (idx == 7'd63) st <= S_CHK;
                end
            end
            S_SKIP: if (rx_valid) begin                   // swallow the rest of a damaged frame
                skip <= skip - 1; if (skip == 7'd1) st <= S_SCAN;
            end
            S_CHK: if (rx_valid) begin
                if (rx_byte == sum) begin bank_c <= bank; apply <= 1; st <= S_FLIP; end
                else begin err <= 2; st <= S_SCAN; end
            end
            S_FLIP: if (bank != bank_c) st <= S_SCAN;     // core applied it (next tick boundary)
            S_SCAN: begin                                 // checksum of the ACTIVE bank, 64 cycles
                xor_acc <= xor_nxt; sum_acc <= sum_nxt; scan_i <= scan_i + 1;
                if (scan_i == 7'd63) begin
                    rbuf <= {{5'b0, sum_nxt[10:8]}, sum_nxt[7:0], {3'b0, xor_nxt}, {7'b0, bank},
                             {5'b0, err}, 8'hA5, 8'h5A};
                    rreq <= 1; st <= S_RESP;
                end
            end
            S_RESP: if (resp_ack) st <= S_IDLE;           // stay busy until the reply is on the wire
            default: st <= S_IDLE;
            endcase
        end
    end
endmodule
