`timescale 1ns/1ps
// Dump the whole slot file after the directed semantics program HALTs.
module tb_wm_sem;
    reg clk = 0, reset = 1;
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy;
    wire ground, dead, done;
    wire [15:0] cam;
    wm_core #(.ROM_FILE("artifacts/wm/sem_rom.mem"),
              .MAP_FILE("artifacts/wm/map.mem"), .TICK_DIV(400))
      dut (.clk(clk), .reset(reset), .btn_left(1'b0), .btn_right(1'b1),
           .btn_jump(1'b0), .x(x), .y(y), .vx(vx), .vy(vy), .ground(ground),
           .cam(cam), .dead(dead), .frame_done(done));
    always #5 clk = ~clk;
    integer i, wd;
    initial begin
        repeat (3) @(negedge clk); reset = 0;
        wd = 0;
        while (done !== 1'b1 && wd < 20000) begin @(posedge clk); wd = wd + 1; end
        if (wd >= 20000) begin $display("FAIL: no HALT"); $finish; end
        @(negedge clk);
        $write("SLOTS");
        for (i = 0; i < 64; i = i + 1) $write(" %0d", $signed(dut.slots[i]));
        $write("\n");
        $finish;
    end
endmodule
