`timescale 1ns/1ps
// EXP-0045 full-top simulation: Flappy -> Gravity Flip -> Flappy on ONE bitstream,
// plus rejection of incomplete / damaged / malformed transfers.
`ifndef TICK
 `define TICK 2000
`endif
`ifndef TIMEOUT
 `define TIMEOUT 100000
`endif
module tb_flappy_ld;
    localparam real CLKP = 37.037;
    localparam DIV = 234;
    reg clk = 0; always #(CLKP/2.0) clk = ~clk;
    reg s1_n = 1; reg rx = 1; wire tx;
    wire tmds_clk_p, tmds_clk_n, tmds_d0_p, tmds_d0_n, tmds_d1_p, tmds_d1_n, tmds_d2_p, tmds_d2_n, led_play, led_dead;
    flappy_top_ld dut (.clk(clk), .s1_n(s1_n), .uart_rxd(rx),
        .tmds_clk_p(tmds_clk_p), .tmds_clk_n(tmds_clk_n), .tmds_d0_p(tmds_d0_p), .tmds_d0_n(tmds_d0_n),
        .tmds_d1_p(tmds_d1_p), .tmds_d1_n(tmds_d1_n), .tmds_d2_p(tmds_d2_p), .tmds_d2_n(tmds_d2_n),
        .uart_txd(tx), .led_play(led_play), .led_dead(led_dead));
    // override game tick / loader timeout for simulation speed
    defparam dut.v.core.TICK = `TICK;
    defparam dut.v.ldr.TIMEOUT = `TIMEOUT;

    // ---- observations ----
    always @(posedge clk) if (dut.v.done) $display("TICK %0t %0d %0d %0d %0d %0d %0d %0d %0d",
        $time, dut.v.bank, dut.v.tcnt, dut.v.q, dut.v.y, dut.v.v, dut.v.score, dut.v.dead, dut.v.held);
    always @(posedge clk) if (dut.v.apply) $display("APPLY %0t %0d", $time, dut.v.bank);
    integer k;
    // UART TX: record every edge of the line; the host-side decoder lives in Python
    always @(tx) $display("TXE %0t %b", $time, tx);
    // ---- UART TX (host side) ----
    task send_byte(input [7:0] d); begin
        rx = 0; repeat (DIV) @(posedge clk);
        for (k = 0; k < 8; k = k + 1) begin rx = d[k]; repeat (DIV) @(posedge clk); end
        rx = 1; repeat (DIV) @(posedge clk);
    end endtask
    task wait_reply; begin #(1_700_000); end endtask   // 7 bytes (0.61 ms) + a tick frame possibly in flight (0.87 ms)
    task wait_timeout_reply; begin #((`TIMEOUT + 60000) * CLKP); end endtask
    reg [7:0] argd [0:63];   // data for send_frame (iverilog: no array task ports)
    task send_frame(input [7:0] len, input integer nbytes, input reg badsum);
        integer i; reg [7:0] s;
        begin
            s = 0; for (i = 0; i < 64; i = i + 1) s = s + argd[i];
            if (badsum) s = s ^ 8'h01;
            $display("SEND %0t len=%02x n=%0d badsum=%0d", $time, len, nbytes, badsum);
            send_byte(8'hA5); send_byte(8'h56); send_byte(len);
            if (len == 8'h40) for (i = 0; i < nbytes; i = i + 1) send_byte(argd[i]);
            if (len == 8'h40 && nbytes == 64) send_byte(s);
        end
    endtask

    // tables from files (hex per line) — the DATA under test
    reg [7:0] VFL [0:63]; reg [7:0] VGF [0:63]; reg [7:0] tmp [0:63];
    integer n, i;
    initial begin
        $readmemh("artifacts/flappy20/V.mem", VFL);
        $readmemh("artifacts/flappy_gf/V.mem", VGF);
        repeat (40) @(posedge clk);
        // 1) power-up: Flappy (bank 0) — ticks already flowing
        repeat (30) begin wait (dut.v.done); @(posedge clk); end
        // 2) query
        send_frame(8'h00, 0, 0);
        wait_reply;
        // 3) load Gravity Flip
        for (i = 0; i < 64; i = i + 1) argd[i] = VGF[i]; send_frame(8'h40, 64, 0);
        wait_reply;
        // 4) query
        send_frame(8'h00, 0, 0);
        wait_reply;
        // 5) truncated: header + 40 bytes, then silence -> timeout
        for (i = 0; i < 64; i = i + 1) argd[i] = VFL[i]; send_frame(8'h40, 40, 0);
        wait_timeout_reply;               // loader must answer 04 after its silence timeout
        // 6) damaged: one byte > 31 (bit set outside 5 bits)
        for (i = 0; i < 64; i = i + 1) tmp[i] = VFL[i]; tmp[10] = 8'h55;
        for (i = 0; i < 64; i = i + 1) argd[i] = tmp[i]; send_frame(8'h40, 64, 0);
        wait_reply;
        // 7) bad checksum
        for (i = 0; i < 64; i = i + 1) argd[i] = VFL[i]; send_frame(8'h40, 64, 1);
        wait_reply;
        // 8) bad header
        send_byte(8'hA5); send_byte(8'h56); send_byte(8'h20);
        wait_reply;
        // 9) garbage: no A5 56 header -> no reply expected (5A A5 07 would look like a reply only on TX)
        send_byte(8'h00); send_byte(8'h13); send_byte(8'hFF); send_byte(8'h5A); send_byte(8'hA5); send_byte(8'h07);
        wait_reply;
        // 10) load Flappy back
        for (i = 0; i < 64; i = i + 1) argd[i] = VFL[i]; send_frame(8'h40, 64, 0);
        wait_reply;
        // 11) stray A5 then silence -> ignored silently (no reply)
        send_byte(8'hA5);
        wait_timeout_reply;               // a wrong reply here would be caught by the parser
        $display("END %0t", $time); $finish;
    end
    initial begin #((`TIMEOUT)*CLKP*400 + 6_000_000); $display("SIMTIMEOUT %0t", $time); $finish; end
endmodule
