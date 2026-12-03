`timescale 1ns/1ps
// Run the S1 substrate and dump the observed LED sequence, one value per
// generation. Uses a fast prescaler (speed_sim.mem) so simulation is quick;
// cell semantics and readout are identical to hardware.
module tb_sub;
    parameter GENS = 64;
    reg clk = 0, reset = 1;
    wire [5:0] led;
    wire [3:0] gencnt;
    wire gp;
    sub_core #(
        .RULE_FILE("artifacts/substrate/rules.mem"),
        .INIT_FILE("artifacts/substrate/init.mem"),
        .SPEED_FILE("artifacts/substrate/speed_sim.mem"),
        .READOUT_FILE("artifacts/substrate/readout.mem")
    ) dut (.clk(clk), .reset(reset), .run(1'b1), .step(1'b0),
           .stop_after(16'd0), .led(led), .gencnt(gencnt), .gen_pulse(gp),
           .idle());
    always #5 clk = ~clk;

    integer n;
    initial begin
        n = 0;
        @(negedge clk); reset = 0;
        $write("LEDS");
        while (n < GENS) begin
            @(posedge gp); #1;
            $write(" %0d", led);
            n = n + 1;
        end
        $write("\n");
        $finish;
    end
endmodule
