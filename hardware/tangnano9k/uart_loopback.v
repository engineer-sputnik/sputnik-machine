// UART path isolation test: FPGA_RX pin 18 -> FPGA_TX pin 17, pure wire.
module uart_loopback (input wire clk, input wire rx, output wire tx,
                      output wire led1, led2);
    assign tx = rx;
    assign led1 = 1'b0;  // lit
    assign led2 = rx;    // follows rx line (idle high = off)
endmodule
