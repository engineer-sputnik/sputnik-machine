`timescale 1ns/1ps
// Full-size render check: known pixels for sprite/ground/platform/sky and
// camera-shifted map boundary (pit edge). Player regs forced to fixed poses.
module tb_render;
    reg clk = 0, reset = 1;
    wire [7:0] r, g, b;
    wire de, hs, vs;
    wire [15:0] frame;
    wire signed [19:0] px, py;
    wire signed [15:0] pvx, pvy;
    wire og, dead;
    wire [15:0] cam;
    reg [2:0] ph = 0;
    always @(posedge clk) ph <= (ph == 4) ? 0 : ph + 1;
    wire ce = (ph == 4);
    game_scene #(.SIM(0)) dut (
        .clk(clk), .gclk(clk), .ce(ce), .reset(reset),
        .s1_n(1'b1), .s2_n(1'b1), .pad_left_n(1'b1),
        .pad_right_n(1'b1), .pad_jump_n(1'b1),
        .replay_mode(1'b0), .replay_btn(3'd0), .pdone_out(),
        .r(r), .g(g), .b(b), .de(de), .hsync(hs), .vsync(vs), .frame(frame),
        .px(px), .py(py), .pvx(pvx), .pvy(pvy),
        .pground(og), .pdead(dead), .cam(cam));
    always #4 clk = ~clk;

    // delayed coords aligned with rgb/de (4 ce stages in the renderer)
    reg [9:0] hd1, hd2, hd3, hd4, vd1, vd2, vd3, vd4;
    always @(posedge clk) if (ce) begin
        hd1 <= dut.h; vd1 <= dut.v;
        hd2 <= hd1;   vd2 <= vd1;
        hd3 <= hd2;   vd3 <= vd2;
        hd4 <= hd3;   vd4 <= vd3;
    end

    integer errors = 0, checks = 0;
    integer scenario;
    reg [15:0] fstart;

    task expect_px(input [9:0] hh, input [9:0] vv,
                   input [7:0] er, eg_, eb, input [127:0] name);
        begin
            if (de && hd4 == hh && vd4 == vv) begin
                checks = checks + 1;
                if (r !== er || g !== eg_ || b !== eb) begin
                    $display("FAIL %0s (%0d,%0d): %h%h%h exp %h%h%h",
                             name, hh, vv, r, g, b, er, eg_, eb);
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk) if (ce && scenario == 0) begin
        // player forced at x=32px y=194px, cam=0
        expect_px(16'd76,  16'd402, 8'hFF, 8'h80, 8'h00, "sprite-center");
        expect_px(16'd64,  16'd388, 8'h80, 8'h30, 8'h00, "sprite-edge");
        expect_px(16'd100, 16'd440, 8'h90, 8'h50, 8'h20, "ground");
        expect_px(16'd100, 16'd416, 8'hC0, 8'h80, 8'h40, "ground-top");
        expect_px(16'd100, 16'd100, 8'h18, 8'h28, 8'h50, "sky");
        expect_px(16'd300, 16'd304, 8'h40, 8'hA0, 8'h60, "platform");
        expect_px(16'd600, 16'd440, 8'h18, 8'h28, 8'h50, "pit");  // x=300px in pit 288..351
    end
    always @(posedge clk) if (ce && scenario == 1) begin
        // player forced x=234px -> cam=74; pit edge world 288px -> screen 214
        expect_px(16'd428, 16'd440, 8'h18, 8'h28, 8'h50, "pit-edge-in");
        expect_px(16'd426, 16'd440, 8'h90, 8'h50, 8'h20, "pit-edge-out");
        expect_px(16'd332, 16'd402, 8'hFF, 8'h80, 8'h00, "sprite-cam"); // wx240-cam74=166
    end

    initial begin
        @(negedge clk); reset = 0;
        scenario = 0;
        force dut.player.x = 20'sd8192;    // 32 px
        force dut.player.y = 20'sd49664;   // 194 px
        fstart = frame;
        wait (frame == fstart + 1);        // one full frame rendered
        @(negedge clk);
        scenario = 1;
        force dut.player.x = 20'sd59904;   // 234 px -> cam 74
        fstart = frame;
        wait (frame == fstart + 1);
        @(negedge clk);
        if (errors == 0 && checks >= 9)
            $display("PASS: %0d pixel checks (sprite/ground/platform/sky/pit/camera)", checks);
        else
            $display("FAIL: errors=%0d checks=%0d", errors, checks);
        $finish;
    end
endmodule
