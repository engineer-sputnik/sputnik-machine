// Minimal 8N1 UART transmitter, one byte at a time.
module uart_tx #(
    parameter DIV = 1094   // 126 MHz / 115200 baud
) (
    input  wire       clk,
    input  wire       start,     // pulse with data valid; ignored while busy
    input  wire [7:0] data,
    output reg        tx = 1,
    output reg        busy = 0
);
    reg [15:0] cnt = 0;
    reg [9:0] sh = 10'h3FF;
    reg [3:0] bits = 0;
    always @(posedge clk) begin
        if (busy) begin
            if (cnt == DIV - 1) begin
                cnt <= 0;
                sh <= {1'b1, sh[9:1]};
                tx <= sh[1];
                bits <= bits - 1;
                if (bits == 1) busy <= 0;
            end else cnt <= cnt + 1;
        end else if (start) begin
            sh <= {1'b1, data, 1'b0};   // stop, d7..d0, start
            tx <= 1'b0;                 // start bit now
            bits <= 10;
            cnt <= 0;
            busy <= 1;
        end else tx <= 1'b1;
    end
endmodule
