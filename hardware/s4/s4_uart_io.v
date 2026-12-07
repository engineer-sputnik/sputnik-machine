// EXP-0046: reply transmitter. Streams rlen bytes from the loader's reply memory through
// one 8N1 transmitter (115200), reading one byte per start; pulses tx_done after the last byte.
module s4_uart_io #(parameter DIV = 234) (
    input  wire clk, input wire reset,
    input  wire [7:0] rb_rd, output reg [6:0] rb_rd_addr,
    input  wire [6:0] rlen, input wire tx_req,
    output reg  tx_done,
    output wire tx
);
    reg [6:0] len = 0, idx = 0;
    reg [1:0] st = 0;                  // 0 idle, 1 addr settled, 2 start, 3 running
    reg tx_busy_d1 = 0; wire tx_busy; reg tx_start = 0;
    uart_tx #(.DIV(DIV)) utx (.clk(clk), .start(tx_start), .data(rb_rd), .tx(tx), .busy(tx_busy));
    always @(posedge clk) begin
        tx_start <= 0; tx_done <= 0; tx_busy_d1 <= tx_busy;
        if (reset) begin st <= 0; idx <= 0; end
        else case (st)
        2'd0: if (tx_req) begin len <= rlen; idx <= 0; rb_rd_addr <= 0; st <= 1; end
        2'd1: st <= 2;                                        // rb_rd = byte idx (sync read, 2 cycles)
        2'd2: begin tx_start <= 1; st <= 3; end               // uart_tx samples data next cycle
        2'd3: if (tx_busy_d1 && !tx_busy) begin               // byte finished (proven sub2 pattern)
            if (idx == len - 1) begin st <= 0; tx_done <= 1; end
            else begin idx <= idx + 1; rb_rd_addr <= idx + 1; st <= 1; end
        end
        endcase
    end
endmodule
