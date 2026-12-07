`timescale 1ns/1ps
module tb;
    reg clk=0; always #18.518 clk=~clk;
    reg reset=1; reg btn=0;
    wire [8:0] q; wire [7:0] y; wire [4:0] v; wire [15:0] score; wire dead,held,done,tick;
    wire [63:0] wrow;
    flappy_core #(.TICK(20)) dut(.clk(clk),.reset(reset),.btn(btn),.q(q),.y(y),.v(v),
        .score(score),.dead(dead),.held(held),.wrow(wrow),.tick(tick),.done(done));
    integer stim[0:2999]; integer n=0; integer i=0;
    initial begin
        $readmemb("artifacts/flappy/stim_btn.txt", stim);
        #100; reset=0; btn=stim[0];
    end
    always @(posedge clk) begin
        if (!reset) begin
            if (done) begin
                $display("T %0d q=%0d y=%0d v=%0d score=%0d dead=%0d held=%0d", i, q,y,v,score,dead,held);
                i=i+1;
                if (i>=3000) $finish;
                btn <= stim[i];
            end
        end
    end
    initial begin #5000000; $display("TIMEOUT"); $finish; end
endmodule
