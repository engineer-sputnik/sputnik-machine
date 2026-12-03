`timescale 1ns/1ps
// Step handshake regression: each 'G' must produce exactly one generation.
module tb;
    reg clk = 0; always #18.518 clk = ~clk;
    reg rx = 1;
    wire tx;
    sub_uart_top dut(.clk(clk), .uart_rxd(rx), .uart_txd(tx));
    integer g_before, k, errors = 0;
    task sendbyte(input [7:0] b);
        integer j;
        begin
            rx = 0; #(8680);
            for (j = 0; j < 8; j = j + 1) begin rx = b[j]; #(8680); end
            rx = 1; #(8680);
        end
    endtask
    initial begin
        #200;
        sendbyte(8'h53);                 // S: stop
        #200000;                          // 0.2 ms: no generations may run
        g_before = dut.gen_now;
        sendbyte(8'h44);                 // D: dump
        #400000;
        if (dut.gen_now != g_before) begin
            $display("FAIL: S did not stop (gen %0d -> %0d)", g_before, dut.gen_now);
            errors = errors + 1;
        end
        for (k = 0; k < 32; k = k + 1) begin
            g_before = dut.gen_now;
            sendbyte(8'h47);             // G: exactly one generation
            #100000;                      // 0.1 ms >> generation + start
            if (dut.gen_now != g_before + 1) begin
                $display("FAIL step %0d: gen %0d -> %0d (expected +1)",
                         k, g_before, dut.gen_now);
                errors = errors + 1;
                if (errors > 4) $finish;
            end
        end
        if (errors == 0) $display("PASS: 32 single steps, each exactly one generation");
        else $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
