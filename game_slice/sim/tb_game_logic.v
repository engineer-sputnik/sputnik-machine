`timescale 1ns/1ps
// Integration TB (SIM raster): debounced physical input path + frame tick +
// player physics vs oracle trace, frame by frame.
module tb_game_logic;
    reg clk = 0, reset = 1;
    reg s1 = 1, s2 = 1, pl = 1, pr = 1, pj = 1;   // active low, released
    wire [7:0] r, g, b;
    wire de, hs, vs;
    wire [15:0] frame;
    wire signed [19:0] px, py;
    wire signed [15:0] pvx, pvy;
    wire og, dead;
    wire [15:0] cam;

    // pixel-rate enable mod-5, like the real top
    reg [2:0] ph = 0;
    always @(posedge clk) ph <= (ph == 4) ? 0 : ph + 1;
    wire ce = (ph == 4);

    game_scene #(.SIM(1)) dut (
        .clk(clk), .gclk(clk), .ce(ce), .reset(reset),
        .s1_n(s1), .s2_n(s2), .pad_left_n(pl), .pad_right_n(pr), .pad_jump_n(pj),
        .replay_mode(1'b0), .replay_btn(3'd0), .pdone_out(),
        .r(r), .g(g), .b(b), .de(de), .hsync(hs), .vsync(vs), .frame(frame),
        .px(px), .py(py), .pvx(pvx), .pvy(pvy),
        .pground(og), .pdead(dead), .cam(cam));
    always #4 clk = ~clk;

    reg [2:0] stim [0:4095];
    reg [19:0] ex [0:4095];
    reg [19:0] ey [0:4095];
    reg [15:0] evx [0:4095];
    reg [15:0] evy [0:4095];
    reg [0:0] eg [0:4095];
    reg [15:0] ec [0:4095];
    reg [0:0] ed [0:4095];
    reg [7:0] ea [0:4095];
    integer n_exp, i, errors, f, code, timeout;
    reg [19:0] tx, ty;
    reg [15:0] tvx, tvy, tc;
    reg [0:0] tg;
    reg [0:0] td;
    reg [7:0] ta;
    integer k, base, target;
    reg [15:0] seen;

    task apply(input [2:0] c);
        begin
            // c: bit0 left, bit1 right, bit2 jump; drive active-low lines
            pl = ~c[0];
            s1 = ~c[1];   // right via onboard S1
            s2 = ~c[2];   // jump via onboard S2
        end
    endtask

    initial begin
        errors = 0; n_exp = 0;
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
        $readmemh("artifacts/game_slice/stim.mem", stim);
        @(negedge clk); reset = 0;

        // --- debounce rejection: short glitch must NOT move the player ---
        repeat (2000) @(negedge clk);          // let input history settle
        s1 = 0; repeat (100) @(negedge clk); s1 = 1;   // < 1 sample period
        repeat (2000) @(negedge clk);
        if (dut.btn_right !== 1'b0 || px !== 20'sd8192) begin
            $display("FAIL: glitch passed debounce (btn=%b x=%0d)", dut.btn_right, px);
            errors = errors + 1;
        end

        // --- trace comparison through the full input/tick path ---
        // idle frames before this point do not change player state (on ground)
        seen = frame;
        while (frame == seen) @(negedge clk);   // align just after a tick
        base = frame;
        for (i = 0; i < n_exp; i = i + 1) begin
            apply(stim[i]);
            target = base + i + 1;
            timeout = 0;
            while (frame != target && timeout < 20000) begin
                @(negedge clk); timeout = timeout + 1;
            end
            if (timeout >= 20000) begin
                $display("FAIL: frame %0d never ticked", i + 1);
                errors = errors + 1;
            end
            // wait for the player FSM to finish this step
            timeout = 0;
            while (!dut.pdone && timeout < 200) begin
                @(negedge clk); timeout = timeout + 1;
            end
            #1;
            if (px !== $signed(ex[i]) || py !== $signed(ey[i]) ||
                pvx !== $signed(evx[i]) || pvy !== $signed(evy[i]) ||
                og !== eg[i] || cam !== ec[i] ||
                dead !== ed[i] || dut.player.airj !== ea[i]) begin
                $display("FAIL frame %0d: x=%0d/%0d y=%0d/%0d vx=%0d/%0d vy=%0d/%0d g=%b/%b cam=%0d/%0d",
                    i + 1, px, $signed(ex[i]), py, $signed(ey[i]),
                    pvx, $signed(evx[i]), pvy, $signed(evy[i]), og, eg[i], cam, ec[i]);
                errors = errors + 1;
                if (errors > 10) begin $display("FAIL: too many errors"); $finish; end
            end
        end
        if (errors == 0)
            $display("PASS: %0d frames through debounce+tick match oracle; glitch rejected", n_exp);
        else
            $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
