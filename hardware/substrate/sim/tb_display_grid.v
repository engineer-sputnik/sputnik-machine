`timescale 1ns/1ps
module tb;
    reg clk27 = 0, sclk = 0;
    always #18.518 clk27 = ~clk27;
    always #3.968 sclk = ~sclk;
    wire tcp,tcn,d0p,d0n,d1p,d1n,d2p,d2n;
    sim_top dut(.clk(clk27), .sim_sclk(sclk),
        .tmds_clk_p(tcp),.tmds_clk_n(tcn),.tmds_d0_p(d0p),.tmds_d0_n(d0n),
        .tmds_d1_p(d1p),.tmds_d1_n(d1n),.tmds_d2_p(d2p),.tmds_d2_n(d2n));
    integer err = 0, seen = 0, col, row, idx;
    reg [9:0] hh, vv;
    reg [23:0] want;
    // Sample the centre of every cell as the raster passes it. Only start
    // after the periodic snapshot has been taken, otherwise colours are X.
    reg armed = 0;
    always @(posedge sclk) begin
        if (dut.dut.snap_cnt == 17'h00001) armed <= 1;
        if (armed) begin
            hh = dut.dut.h; vv = dut.dut.v;
            if ((hh < 640) && (hh % 80 == 40) && (vv < 480) &&
                (vv % 60 == 30) && (dut.dut.ph == 3)) begin
                col = hh / 80; row = vv / 60; idx = row*8 + col;
                repeat (21) @(posedge sclk);
                #1;                      // let the pipeline settle before reading
                want = dut.dut.pal[dut.dut.dut.cells[idx]];
                seen = seen + 1;
                if ({dut.dut.r3,dut.dut.g3,dut.dut.b3} !== want) begin
                    if (err < 8)
                        $display("FAIL cell %0d (col %0d row %0d): got %h want %h state %0d",
                                 idx, col, row, {dut.dut.r3,dut.dut.g3,dut.dut.b3},
                                 want, dut.dut.dut.cells[idx]);
                    err = err + 1;
                end
            end
        end
    end
    initial begin
        repeat (20) @(negedge clk27);
        // wait until the periodic snapshot has been taken at least once
        wait (dut.dut.snap_cnt == 17'h1ffff);
        repeat (100) @(negedge sclk);
        wait (dut.dut.v == 524);
        repeat (900) @(negedge sclk);
        $display("cells checked: %0d, errors: %0d", seen, err);
        if (err == 0 && seen >= 64) $display("PASS: display renders all cells");
        else $display("FAIL");
        $finish;
    end
endmodule
