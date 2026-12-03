// Main research bench: S1 + UART only, single 27 MHz domain. No video.
// Commands S/G/R/D; readback frame A5 gen_lo gen_hi + 32 bytes (64 states).
module sub2_uart_top (
    input  wire clk,        // pin 52, 27 MHz
    input  wire uart_rxd,   // pin 18
    output wire uart_txd    // pin 17
);
    wire [127:0] sflat;
    wire [15:0] gen_now;
    wire gp, core_idle;
    reg run_mode = 1;
    reg step_pending = 0;
    reg step_dump = 0;      // request a readback for the stepped generation
    reg dump_req = 0;
    reg [15:0] stop_mem [0:0];
    initial $readmemh("artifacts/substrate/stop.mem", stop_mem);

    sub2_core dut (
        .clk(clk), .reset(1'b0), .run(run_mode), .step(step_pending),
        .stop_after(stop_mem[0]),
        .state_o(sflat),
        .gencnt(gen_now), .gen_pulse(gp), .idle(core_idle)
    );

    wire [7:0] rx_byte;
    wire rx_valid;
    uart_rx #(.DIV(234)) rx (.clk(clk), .rx(uart_rxd),
                             .data(rx_byte), .valid(rx_valid));
    reg [7:0] dbuf [0:18];
    reg [4:0] didx = 0;
    reg dbsy = 0;
    reg tx_busy_d1 = 0;
    wire tx_busy;
    reg tx_start = 0;
    uart_tx #(.DIV(234)) tx (.clk(clk), .start(tx_start), .data(dbuf[didx]),
                             .tx(uart_txd), .busy(tx_busy));
    integer bi;
    always @(posedge clk) begin
        tx_start <= 0;
        if (rx_valid) case (rx_byte)
            8'h53: run_mode <= 0;
            8'h52: run_mode <= 1;
            8'h47: begin run_mode <= 0; step_pending <= 1; step_dump <= 1; end
            8'h44: dump_req <= 1;
            default: ;
        endcase
        if (!core_idle) step_pending <= 0;
        if (gp) step_dump <= 0;
        if (gp && (run_mode || step_dump)) dump_req <= 1;
        tx_busy_d1 <= tx_busy;
        if (!dbsy && dump_req) begin
            dump_req <= 0;
            dbuf[0] <= 8'hA5;
            dbuf[1] <= gen_now[7:0];
            dbuf[2] <= gen_now[15:8];
            for (bi = 0; bi < 16; bi = bi + 1)
                dbuf[3 + bi] <= {sflat[bi*8 + 7 -: 2], sflat[bi*8 + 5 -: 2],
                                 sflat[bi*8 + 3 -: 2], sflat[bi*8 + 1 -: 2]};
            dbsy <= 1; didx <= 0; tx_start <= 1;
        end else if (dbsy && tx_busy_d1 && !tx_busy) begin
            if (didx == 18) dbsy <= 0;
            else begin didx <= didx + 1; tx_start <= 1; end
        end
    end
endmodule
