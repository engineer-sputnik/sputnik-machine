`timescale 1ns/1ps
// HDL executor vs oracle: drives the frozen WM machine with the same stimuli
// and compares every frame's state. Small tick divider (sim only).
module tb_wm_core;
    reg clk = 0, reset = 1;
    reg bl = 0, br = 0, bj = 0;
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy;
    wire ground, dead, done;
    wire [19:0] airj_dbg;
    wire [15:0] cam;

    wm_core_v1 #(
        .ROM_FILE("artifacts/wm/rom.mem"),
        .MAP_FILE("artifacts/wm/map.mem"),
        .TICK_DIV(2500)
    ) dut (
        .clk(clk), .reset(reset),
        .btn_left(bl), .btn_right(br), .btn_jump(bj),
        .x(x), .y(y), .vx(vx), .vy(vy),
        .ground(ground), .cam(cam), .dead(dead), .frame_done(done),
        .dbg_airj(airj_dbg)
    );
    always #5 clk = ~clk;

    reg [2:0] stim [0:4095];
    reg [19:0] ex [0:4095];
    reg [19:0] ey [0:4095];
    reg [15:0] evx [0:4095];
    reg [15:0] evy [0:4095];
    reg [0:0] eg [0:4095];
    reg [15:0] ec [0:4095];
    reg [0:0] ed [0:4095];
    reg [7:0] ea [0:4095];
    integer n_stim, n_exp, i, errors, f, code;
    reg [19:0] tx, ty;
    reg [15:0] tvx, tvy, tc;
    reg [0:0] tg;
    reg [0:0] td;
    reg [7:0] ta;
    integer wd;

    initial begin
        errors = 0; n_stim = 0; n_exp = 0;
        $readmemh("artifacts/game_slice/stim.mem", stim);
        f = $fopen("artifacts/game_slice/expect.mem", "r");
        if (f == 0) begin $display("FAIL: no expect.mem"); $finish; end
        while (!$feof(f)) begin
            code = $fscanf(f, "%h %h %h %h %h %h %h %h\n",
                           tx, ty, tvx, tvy, tg, tc, td, ta);
            if (code == 8) begin
                ex[n_exp] = tx; ey[n_exp] = ty;
                evx[n_exp] = tvx; evy[n_exp] = tvy;
                eg[n_exp] = tg; ec[n_exp] = tc;
                ed[n_exp] = td; ea[n_exp] = ta[7:0];
                n_exp = n_exp + 1;
            end
        end
        $fclose(f);
        for (i = 0; i < 4096; i = i + 1)
            if (stim[i] !== 3'bxxx) n_stim = i + 1;
        if (n_exp == 0 || n_stim != n_exp) begin
            $display("FAIL: vector counts stim=%0d exp=%0d", n_stim, n_exp);
            $finish;
        end
        repeat (5) @(negedge clk); reset = 0;

        for (i = 0; i < n_exp; i = i + 1) begin
            bl = stim[i][0]; br = stim[i][1]; bj = stim[i][2];
            // watchdog: a machine that never halts must fail loudly, not hang
            wd = 0;
            while (done !== 1'b1 && wd < 20000) begin
                @(posedge clk); wd = wd + 1;
            end
            if (wd >= 20000) begin
                $display("FAIL frame %0d: no frame_done within watchdog", i + 1);
                $finish;
            end
            @(negedge clk);
            #1;
            if (x !== $signed(ex[i]) || y !== $signed(ey[i]) ||
                vx !== $signed(evx[i]) || vy !== $signed(evy[i]) ||
                ground !== eg[i] || cam !== ec[i] ||
                dead !== ed[i] || airj_dbg[7:0] !== ea[i]) begin
                $display("FAIL frame %0d: x=%0d/%0d y=%0d/%0d vx=%0d/%0d vy=%0d/%0d g=%b/%b cam=%0d/%0d",
                    i + 1, x, $signed(ex[i]), y, $signed(ey[i]),
                    vx, $signed(evx[i]), vy, $signed(evy[i]),
                    ground, eg[i], cam, ec[i]);
                errors = errors + 1;
                if (errors > 8) begin $display("FAIL: too many errors"); $finish; end
            end
        end
        if (errors == 0)
            $display("PASS: %0d frames from the HDL executor match the oracle", n_exp);
        else
            $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
