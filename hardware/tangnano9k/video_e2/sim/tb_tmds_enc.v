`timescale 1ns/1ps
// Compare RTL TMDS encoder against independent Python reference vectors.
module tb_tmds_enc;
    reg clk = 0, reset = 1, de = 0;
    reg [1:0] ctrl = 0;
    reg [7:0] d = 0;
    wire [9:0] q;
    tmds_enc dut (.clk(clk), .ce(1'b1), .reset(reset), .de(de), .ctrl(ctrl), .d(d), .q(q));
    always #5 clk = ~clk;

    integer f, code, n;
    integer v_de, v_ctrl, v_d, v_q;
    integer errors = 0, count = 0;
    initial begin
        f = $fopen("artifacts/video_e2/tmds_vectors.txt", "r");
        if (f == 0) begin $display("FAIL: no vectors"); $finish; end
        @(negedge clk); reset = 0;
        while (!$feof(f)) begin
            code = $fscanf(f, "%h %h %h %h\n", v_de, v_ctrl, v_d, v_q);
            if (code != 4) begin
                if (code == -1) begin
                    // trailing newline
                end else begin
                    $display("FAIL: vector parse code %0d", code);
                    errors = errors + 1;
                end
            end else begin
                @(negedge clk);
                de = v_de[0]; ctrl = v_ctrl[1:0]; d = v_d[7:0];
                @(posedge clk); #1;
                if (q !== v_q[9:0]) begin
                    $display("FAIL n=%0d de=%h ctrl=%h d=%h q=%h exp=%h",
                             count, de, ctrl, d, q, v_q[9:0]);
                    errors = errors + 1;
                end
                count = count + 1;
            end
        end
        $fclose(f);
        if (errors == 0 && count > 4000)
            $display("PASS: %0d TMDS vectors match independent reference", count);
        else
            $display("FAIL: errors=%0d count=%0d", errors, count);
        $finish;
    end
endmodule
