`timescale 1ns/1ps
// Generic core testbench: any table files, button stimulus from file (one bit per tick).
`ifndef FLAPPY_DIR
`define FLAPPY_DIR "artifacts/flappy20"
`endif
module tb_flappy_generic;
    localparam string D = `FLAPPY_DIR;          // directory with E/V/M/W/A/K/I .mem (-DFLAPPY_DIR='"dir"')
    localparam integer NT = 3000;
    reg clk=0; always #18.518 clk=~clk;
    reg reset=1; reg btn=0;
    wire [8:0] q; wire [7:0] y; wire [4:0] v; wire [15:0] score; wire dead,held,done,tick,ttgl;
    wire [63:0] wrow;
    flappy_core #(.TICK(20),
        .E_FILE({D,"/E.mem"}), .V_FILE({D,"/V.mem"}), .M_FILE({D,"/M.mem"}),
        .W_FILE({D,"/W.mem"}), .A_FILE({D,"/A.mem"}), .K_FILE({D,"/K.mem"}), .I_FILE({D,"/I.mem"})) dut(
        .clk(clk),.reset(reset),.btn(btn),.q(q),.y(y),.v(v),.score(score),
        .dead(dead),.held(held),.wrow(wrow),.tick(tick),.done(done),.ttgl(ttgl));
    integer stim[0:2999]; integer i=0;
    initial begin $readmemb({D,"/stim_btn.txt"}, stim); #100; reset=0; btn=stim[0]; end
    always @(posedge clk) if (!reset && done) begin
        $display("T %0d q=%0d y=%0d v=%0d score=%0d dead=%0d held=%0d", i,q,y,v,score,dead,held);
        i=i+1; if (i>=NT) $finish; btn<=stim[i];
    end
    initial begin #(NT*70000+1000000); $display("TIMEOUT"); $finish; end
endmodule
