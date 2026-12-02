`timescale 1ns/1ps
// Display mapping test: for every cell, the colour rendered at the centre of
// its rectangle must equal palette[state of that cell]. Two clock domains are
// exercised exactly as in hardware (27 MHz substrate, 126 MHz video).
module tb_display;
    reg clk27 = 0, sclk = 0, reset_n = 0;
    always #18.518 clk27 = ~clk27;      // 27 MHz
    always #3.968  sclk  = ~sclk;       // 126 MHz

    wire tcp, tcn, td0p, td0n, td1p, td1n, td2p, td2n;
    sub_video_top #(.SIM(1)) dut (
        .clk(clk27), .sim_sclk(sclk), .reset_n(reset_n),
        .tmds_clk_p(tcp), .tmds_clk_n(tcn),
        .tmds_d0_p(td0p), .tmds_d0_n(td0n),
        .tmds_d1_p(td1p), .tmds_d1_n(td1n),
        .tmds_d2_p(td2p), .tmds_d2_n(td2n));

    integer errors = 0, checks = 0, col, row, idx, k;
    reg [23:0] expect_rgb;
    reg [3:0] st;
    initial begin
        repeat (20) @(negedge clk27); reset_n = 1;
        // let two generations pass so the snapshot is populated
        repeat (4) @(posedge dut.gp);
        @(negedge clk27);
        for (idx = 0; idx < 64; idx = idx + 1) begin
            col = idx % 8; row = idx / 8;
            // wait for the centre pixel of that cell
            wait ((dut.h == col * 80 + 40) && (dut.v == row * 60 + 30));
            @(posedge sclk);
            // allow the renderer pipeline (3 ce stages, ce = every 5 sclk)
            repeat (20) @(posedge sclk);
            st = dut.dut.cells[idx];
            expect_rgb = dut.pal[st];
            checks = checks + 1;
            if ({dut.r3, dut.g3, dut.b3} !== expect_rgb) begin
                $display("FAIL cell %0d (col %0d row %0d): state %0d rendered %h expected %h",
                         idx, col, row, st, {dut.r3, dut.g3, dut.b3}, expect_rgb);
                errors = errors + 1;
                if (errors > 6) $finish;
            end
            // wait for the frame to end so the next cell can be sampled
            wait (dut.v == 525);
            @(posedge sclk);
        end
        if (errors == 0)
            $display("PASS: %0d cells rendered with palette[state]", checks);
        else
            $display("FAIL: %0d errors in %0d checks", errors, checks);
        $finish;
    end
endmodule
