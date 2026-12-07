`timescale 1ns/1ps
// EXP-0046 simulation of the full s4_top: host side plays a stimulus file (one integer per
// line: 0..255 = UART byte to the machine, 256 = wait until the TX line has been idle for
// QUIET); every TX edge is logged and decoded by the Python checker.
module tb_s4;
    localparam real CLKP = 37.037; localparam DIV = 234;
    localparam integer QUIET = 108000;            // 4 ms of idle line between requests
    reg clk = 0; always #(CLKP/2.0) clk = ~clk;
    reg rx = 1; wire tx;
    wire led_busy, led_bank, led_cfg;
    s4_top dut (.clk(clk), .uart_rxd(rx), .uart_txd(tx), .led_busy(led_busy), .led_bank(led_bank), .led_cfg(led_cfg));
    defparam dut.ldr.TIMEOUT = 27000;             // 1 ms silence -> timeout (sim)
    integer quiet = 0;                 // first request waits for the power-on reset window
    always @(posedge clk) begin
        if (!tx) quiet <= 0; else if (quiet < QUIET) quiet <= quiet + 1;
    end
    always @(tx) $display("TXE %0t %b", $time, tx);
    integer k;
    task send_byte(input [7:0] d); begin
        rx = 0; repeat (DIV) @(posedge clk);
        for (k = 0; k < 8; k = k + 1) begin rx = d[k]; repeat (DIV) @(posedge clk); end
        rx = 1; repeat (DIV) @(posedge clk);
    end endtask
    integer f, r, n;
    initial begin
        f = $fopen("artifacts/s4/sim_stim.txt", "r");
        if (f == 0) begin $display("NO STIM"); $finish; end
        repeat (20) @(posedge clk);
        while (quiet < QUIET) @(posedge clk);      // power-on reset window
        r = $fscanf(f, "%d\n", n);
        while (r == 1) begin
            if (n == 256) begin quiet = 0; while (quiet < QUIET) @(posedge clk); end   // idle since the last TX edge
            else send_byte(n[7:0]);
            r = $fscanf(f, "%d\n", n);
        end
        $fclose(f);
        while (quiet < QUIET) @(posedge clk);
        $display("END %0t", $time); $finish;
    end
    initial begin #3000000000; $display("SIMTIMEOUT %0t", $time); $finish; end
endmodule
