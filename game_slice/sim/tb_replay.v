`timescale 1ns/1ps
// Full replay chain in simulation: ROM -> game_scene -> packets -> UART wire.
// TB deserializes the UART line and dumps bytes for the host comparator.
module tb_replay;
    reg clk = 0, reset = 1;
    always #4 clk = ~clk;
    reg [2:0] ph = 0;
    always @(posedge clk) ph <= (ph == 4) ? 0 : ph + 1;
    wire ce = (ph == 4);

    wire [7:0] r, g, b;
    wire de, hs, vs;
    wire [15:0] frame;
    wire signed [19:0] px, py;
    wire signed [15:0] pvx, pvy;
    wire og, dead, pdone;
    wire [15:0] cam;
    wire [2:0] rbtn;
    wire seg_rst, running, all_done, txd;

    game_scene #(.SIM(1)) scene (
        .clk(clk), .gclk(clk), .ce(ce), .reset(reset | seg_rst),
        .s1_n(1'b1), .s2_n(1'b1),
        .pad_left_n(1'b1), .pad_right_n(1'b1), .pad_jump_n(1'b1),
        .replay_mode(1'b1), .replay_btn(rbtn), .pdone_out(pdone),
        .r(r), .g(g), .b(b), .de(de), .hsync(hs), .vsync(vs), .frame(frame),
        .px(px), .py(py), .pvx(pvx), .pvy(pvy),
        .pground(og), .pdead(dead), .cam(cam)
    );
    replay_ctrl #(.DIV(8)) rc (
        .clk(clk), .reset(reset), .pdone(pdone),
        .x(px), .y(py), .vx(pvx), .vy(pvy),
        .ground(og), .dead(dead), .cam(cam),
        .replay_btn(rbtn), .seg_rst(seg_rst),
        .uart_txd(txd), .running(running), .all_done(all_done)
    );

    // UART receiver (DIV=8): sample mid-bit
    integer f, k;
    reg [7:0] byte_r;
    integer nbytes = 0;
    initial begin
        f = $fopen("artifacts/game_slice/replay_sim_packets.txt", "w");
        forever begin
            @(negedge txd);                 // start bit
            #((8/2)*8);                     // mid start bit (ns)
            for (k = 0; k < 8; k = k + 1) begin
                #(8*8);                     // one bit period
                byte_r[k] = txd;
            end
            #(8*8);                         // stop bit
            if (txd !== 1'b1)
                $display("WARN: bad stop bit at byte %0d", nbytes);
            $fwrite(f, "%02x\n", byte_r);
            nbytes = nbytes + 1;
        end
    end

    initial begin
        repeat (10) @(negedge clk);
        reset = 0;
        wait (all_done);
        repeat (2000) @(negedge clk);
        $fclose(f);
        $display("TB done: %0d bytes (%0d packets expected 367*17=6239)",
                 nbytes, nbytes/17);
        $finish;
    end
endmodule
