`timescale 1ns/1ps
// Drive player_core with oracle stimulus; compare x/y/vx/vy/ground/camera
// against the independent Python model at every frame.
module tb_player_core;
    reg clk = 0, reset = 1, tick = 0;
    reg bl = 0, br = 0, bj = 0;
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy;
    wire og, dead, done;
    wire [15:0] cam;
    player_core dut (.clk(clk), .reset(reset), .tick(tick),
        .btn_left(bl), .btn_right(br), .btn_jump(bj),
        .x(x), .y(y), .vx(vx), .vy(vy), .on_ground(og),
        .camera_x(cam), .dead(dead), .done(done));
    always #5 clk = ~clk;

    reg [2:0] stim [0:4095];
    reg [19:0] ex [0:4095];
    reg [19:0] ey [0:4095];
    reg [15:0] evx [0:4095];
    reg [15:0] evy [0:4095];
    reg [0:0] eg [0:4095];
    reg [15:0] ec [0:4095];
    integer n_stim, n_exp, i, errors, timeout;
    integer f;
    reg [127:0] line;

    // count lines helper via fscanf loop
    integer code;
    reg [19:0] tx, ty;
    reg [15:0] tvx, tvy, tc;
    reg [0:0] tg;
    reg [0:0] td;
    reg [7:0] ta;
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
        @(negedge clk); reset = 0;
        for (i = 0; i < n_exp; i = i + 1) begin
            @(negedge clk);
            bl = stim[i][0]; br = stim[i][1]; bj = stim[i][2];
            tick = 1;
            @(negedge clk); tick = 0;
            timeout = 0;
            while (!done && timeout < 200) begin
                @(negedge clk); timeout = timeout + 1;
            end
            if (timeout >= 200) begin
                $display("FAIL: frame %0d timeout", i + 1);
                errors = errors + 1;
            end
            #1;
            if (x !== $signed(ex[i]) || y !== $signed(ey[i]) ||
                vx !== $signed(evx[i]) || vy !== $signed(evy[i]) ||
                og !== eg[i] || cam !== ec[i]) begin
                $display("FAIL frame %0d: x=%0d/%0d y=%0d/%0d vx=%0d/%0d vy=%0d/%0d g=%b/%b cam=%0d/%0d",
                    i + 1, x, $signed(ex[i]), y, $signed(ey[i]),
                    vx, $signed(evx[i]), vy, $signed(evy[i]), og, eg[i],
                    cam, ec[i]);
                errors = errors + 1;
                if (errors > 10) begin $display("FAIL: too many errors"); $finish; end
            end
        end
        if (errors == 0)
            $display("PASS: %0d frames match oracle (player slice)", n_exp);
        else
            $display("FAIL: %0d errors in %0d frames", errors, n_exp);
        $finish;
    end
endmodule
