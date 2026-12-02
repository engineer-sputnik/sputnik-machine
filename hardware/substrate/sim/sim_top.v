// Test-only wrapper: drives the video clock directly instead of the PLL, so
// the display can be exercised in simulation without a PLL model. It is not
// synthesised and has no pins on the board.
module sim_top (
    input  wire clk,
    input  wire sim_sclk,
    input  wire reset_n,
    output wire tmds_clk_p, tmds_clk_n,
    output wire tmds_d0_p,  tmds_d0_n,
    output wire tmds_d1_p,  tmds_d1_n,
    output wire tmds_d2_p,  tmds_d2_n
);
    sub_video_top dut (
        .clk(clk), .reset_n(reset_n),
        .tmds_clk_p(tmds_clk_p), .tmds_clk_n(tmds_clk_n),
        .tmds_d0_p(tmds_d0_p), .tmds_d0_n(tmds_d0_n),
        .tmds_d1_p(tmds_d1_p), .tmds_d1_n(tmds_d1_n),
        .tmds_d2_p(tmds_d2_p), .tmds_d2_n(tmds_d2_n));
    // force the PLL output with the test clock (simulation only)
    initial force dut.sclk = sim_sclk;
    initial force dut.vrst = 1'b0;
endmodule
