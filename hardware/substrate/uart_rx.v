// Minimal 8N1 receiver, 27 MHz / 115200 (DIV=234). Samples mid-bit.
module uart_rx #(parameter DIV = 234) (
    input  wire       clk,
    input  wire       rx,
    output reg  [7:0] data = 0,
    output reg        valid = 0
);
    reg [1:0] sync = 2'b11;
    always @(posedge clk) sync <= {sync[0], rx};
    reg busy = 0;
    reg [15:0] cnt = 0;
    reg [3:0] bitn = 0;
    reg [7:0] sh = 0;
    always @(posedge clk) begin
        valid <= 1'b0;
        if (!busy) begin
            if (sync[1] == 1'b0) begin   // start bit: sample mid-data-bit 0
                busy <= 1; cnt <= DIV + DIV / 2; bitn <= 0;
            end
        end else begin
            if (cnt == 0) begin
                cnt <= DIV;
                if (bitn == 8) begin     // stop bit sample
                    busy <= 0;
                    if (sync[1] == 1'b1) begin
                        data <= sh; valid <= 1'b1;
                    end
                end else begin
                    sh[bitn] <= sync[1];
                    bitn <= bitn + 1;
                end
            end else cnt <= cnt - 1;
        end
    end
endmodule
