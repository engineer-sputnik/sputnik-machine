// EXP-0044 Gravity Flip: Flappy 20 Hz variant with ONLY the V table content replaced
// by the reviewer's data (artifacts/flappy_gf/V.mem). Everything else = flappy20.
module flappy_top_gf (
    input  wire clk, input  wire s1_n,
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p, tmds_d0_n, output wire tmds_d1_p, tmds_d1_n,
    output wire tmds_d2_p, tmds_d2_n, output wire uart_txd,
    output wire led_play, output wire led_dead
);
    flappy_video_top #(.TICK(1350000), .W_FILE("artifacts/flappy20/W.mem"), .V_FILE("artifacts/flappy_gf/V.mem")) v (
        .clk(clk), .s1_n(s1_n), .uart_rxd(1'b1),
        .tmds_clk_p(tmds_clk_p), .tmds_clk_n(tmds_clk_n),
        .tmds_d0_p(tmds_d0_p), .tmds_d0_n(tmds_d0_n),
        .tmds_d1_p(tmds_d1_p), .tmds_d1_n(tmds_d1_n),
        .tmds_d2_p(tmds_d2_p), .tmds_d2_n(tmds_d2_n),
        .uart_txd(uart_txd), .led_play(led_play), .led_dead(led_dead)
    );
endmodule
