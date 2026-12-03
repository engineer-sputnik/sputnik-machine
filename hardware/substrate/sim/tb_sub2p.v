`timescale 1ns/1ps
module tb;
    reg clk = 0; always #18.518 clk = ~clk;
    wire tx;
    sub2p_uart_top dut(.clk(clk), .uart_rxd(1'b1), .uart_txd(tx));
    defparam dut.dut.SPEED_FILE = "artifacts/substrate/speed_sim.mem";
    integer g = 0;
    reg pend = 0;
    always @(posedge clk) begin
        if (pend) begin
            $display("GEN %0d %h", dut.gen_now, dut.sflat);
            pend <= 0; g = g + 1;
            if (g >= 140) $finish;
        end
        if (dut.gp) pend <= 1;
    end
    initial begin #200000000; $display("TIMEOUT"); $finish; end
endmodule
