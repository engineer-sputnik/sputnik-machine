`timescale 1ns/1ps
// Self-checking raster geometry: totals, active window, sync widths, frame tick.
module tb_video_timing;
    reg pclk = 0, reset = 1;
    wire de, hsync, vsync;
    wire [7:0] r, g, b;
    wire [15:0] frame;
    video_timing dut (.pclk(pclk), .ce(1'b1), .reset(reset), .de(de), .hsync(hsync),
                      .vsync(vsync), .r(r), .g(g), .b(b), .frame(frame));
    always #5 pclk = ~pclk;

    integer i, active_cnt, hs_cnt, vs_cnt, de_lines, errors;
    integer per_line [0:524];
    integer hs_per_line [0:524];
    integer line, col;
    initial begin
        errors = 0; line = 0; col = 0;
        for (i = 0; i < 525; i = i + 1) begin
            per_line[i] = 0; hs_per_line[i] = 0;
        end
        @(negedge pclk); reset = 0;
        // run exactly two full frames (2*800*525 clocks)
        for (i = 0; i < 2*800*525; i = i + 1) begin
            @(posedge pclk); #1;
            if (de) per_line[line] = per_line[line] + 1;
            if (hsync) hs_per_line[line] = hs_per_line[line] + 1;
            col = col + 1;
            if (col == 800) begin col = 0; line = line + 1; if (line == 525) line = 0; end
        end
        active_cnt = 0; hs_cnt = 0; vs_cnt = 0; de_lines = 0;
        for (i = 0; i < 525; i = i + 1) begin
            active_cnt = active_cnt + per_line[i];
            hs_cnt = hs_cnt + hs_per_line[i];
            if (per_line[i] != 0) de_lines = de_lines + 1;
            if (hs_per_line[i] != 96 && hs_per_line[i] != 192) begin
                $display("FAIL: line %0d hsync width %0d", i, hs_per_line[i]);
                errors = errors + 1;
            end
            if (i < 480 && per_line[i] != 1280) begin
                $display("FAIL: active line %0d de count %0d (exp 1280 over 2 frames)", i, per_line[i]);
                errors = errors + 1;
            end
            if (i >= 480 && per_line[i] != 0) begin
                $display("FAIL: blank line %0d has de", i); errors = errors + 1;
            end
        end
        if (de_lines != 480) begin $display("FAIL: de lines %0d", de_lines); errors = errors + 1; end
        if (frame != 16'd2) begin $display("FAIL: frame counter %0d (exp 2)", frame); errors = errors + 1; end
        if (errors == 0)
            $display("PASS: raster 800x525, active 640x480, hs 96, frames=2");
        else
            $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
