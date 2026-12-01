`timescale 1ns/1ps
module tb_wm_sem_v1;
    reg clk = 0, reset = 1;
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy;
    wire ground, dead, done;
    wire [15:0] cam;
    wire [19:0] aj;
    wm_core_v1 #(.ROM_FILE("artifacts/wm/sem_rom.mem"),
                 .MAP_FILE("artifacts/wm/map.mem"), .TICK_DIV(400))
      dut (.clk(clk), .reset(reset), .btn_left(1'b0), .btn_right(1'b1),
           .btn_jump(1'b0), .x(x), .y(y), .vx(vx), .vy(vy), .ground(ground),
           .cam(cam), .dead(dead), .frame_done(done), .dbg_airj(aj));
    always #5 clk = ~clk;
    integer i, wd;
    initial begin
        repeat (3) @(negedge clk); reset = 0;
        wd = 0;
        while (done !== 1'b1 && wd < 40000) begin @(posedge clk); wd = wd + 1; end
        if (wd >= 40000) begin $display("FAIL: no HALT"); $finish; end
        @(negedge clk);
        $write("SLOTS");
        for (i = 0; i < 64; i = i + 1) $write(" %0d", $signed(dut.slot_a[i]));
        $write("\n");
        $finish;
    end
endmodule
