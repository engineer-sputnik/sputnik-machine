`timescale 1ns/1ps
// Compare RTL TMDS encoder against independent Python reference vectors.
// ce spacing = 5 clocks (as in hardware); encoder pipeline = 3 ce stages,
// so q for vector i is compared 3 ce edges after it was applied.
module tb_tmds_enc;
    reg clk = 0, reset = 1, de = 0;
    reg [1:0] ctrl = 0;
    reg [7:0] d = 0;
    wire [9:0] q;
    reg [2:0] ph = 0;
    always @(posedge clk) ph <= (ph == 4) ? 0 : ph + 1;
    wire ce = (ph == 4);
    tmds_enc dut (.clk(clk), .ce(ce), .reset(reset), .de(de), .ctrl(ctrl), .d(d), .q(q));
    always #5 clk = ~clk;

    integer f, code;
    integer v_de, v_ctrl, v_d, v_q;
    integer errors = 0, count = 0, flushed;
    reg [9:0] e1, e2, e3;
    reg v1 = 0, v2 = 0, v3 = 0;

    initial begin
        f = $fopen("artifacts/video_e2/tmds_vectors.txt", "r");
        if (f == 0) begin $display("FAIL: no vectors"); $finish; end
        @(negedge clk); reset = 0;
        while (!$feof(f)) begin
            code = $fscanf(f, "%h %h %h %h\n", v_de, v_ctrl, v_d, v_q);
            if (code != 4) begin
                if (code != -1) begin
                    $display("FAIL: vector parse code %0d", code);
                    errors = errors + 1;
                end
            end else begin
                // apply mid-cycle of ph==3 -> stable at the next ce edge
                @(negedge clk);
                while (ph != 3) @(negedge clk);
                de = v_de[0]; ctrl = v_ctrl[1:0]; d = v_d[7:0];
                @(posedge clk);          // ph 3->4
                @(posedge clk); #1;      // ph 4->0: ce edge
                if (v3 && q !== e3) begin
                    $display("FAIL n=%0d q=%h exp=%h", count - 3, q, e3);
                    errors = errors + 1;
                end
                e3 <= e2; v3 <= v2;
                e2 <= e1; v2 <= v1;
                e1 <= v_q[9:0]; v1 <= 1;
                count = count + 1;
            end
        end
        $fclose(f);
        for (flushed = 0; flushed < 3; flushed = flushed + 1) begin
            @(posedge clk);
            while (ph != 4) @(posedge clk);
            #1;
            if (v3 && q !== e3) begin
                $display("FAIL flush q=%h exp=%h", q, e3);
                errors = errors + 1;
            end
            e3 <= e2; v3 <= v2;
            e2 <= e1; v2 <= v1;
            v1 <= 0;
        end
        if (errors == 0 && count > 4000)
            $display("PASS: %0d TMDS vectors match independent reference", count);
        else
            $display("FAIL: errors=%0d count=%0d", errors, count);
        $finish;
    end
endmodule
