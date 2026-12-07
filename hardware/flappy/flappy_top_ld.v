// EXP-0045: Flappy 20 Hz bitstream whose V table can be replaced at run time over
// UART (pin 18) by data only. Boots with the Flappy V table (artifacts/flappy20/V.mem).
module flappy_top_ld (
    input  wire clk, input  wire s1_n, input wire uart_rxd,
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p, tmds_d0_n, output wire tmds_d1_p, tmds_d1_n,
    output wire tmds_d2_p, tmds_d2_n, output wire uart_txd,
    output wire led_play, output wire led_dead
);
    flappy_video_top #(.TICK(1350000), .W_FILE("artifacts/flappy20/W.mem"), .V_FILE("artifacts/flappy20/V.mem")) v (
        .clk(clk), .s1_n(s1_n), .uart_rxd(uart_rxd),
        .tmds_clk_p(tmds_clk_p), .tmds_clk_n(tmds_clk_n),
        .tmds_d0_p(tmds_d0_p), .tmds_d0_n(tmds_d0_n),
        .tmds_d1_p(tmds_d1_p), .tmds_d1_n(tmds_d1_n),
        .tmds_d2_p(tmds_d2_p), .tmds_d2_n(tmds_d2_n),
        .uart_txd(uart_txd), .led_play(led_play), .led_dead(led_dead)
    );
endmodule
