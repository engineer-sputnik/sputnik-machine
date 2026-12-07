// EXP-0046: S4 physical research bench — 27 MHz, UART only (no video).
module s4_top (
    input  wire clk,          // pin 52, 27 MHz
    input  wire uart_rxd,     // pin 18
    output wire uart_txd,     // pin 17
    output wire led_busy,     // pin 11: generations in progress
    output wire led_bank,     // pin 13: active bank
    output wire led_cfg       // pin 14: a configuration has been activated
);
    wire stg_we_S, stg_we_C, stg_we_P, stg_we_T;
    wire [5:0] stg_S_addr; wire [3:0] stg_S_data; wire [5:0] stg_C_addr; wire [31:0] stg_C_data;
    wire [3:0] stg_P_addr; wire [63:0] stg_P_data; wire [7:0] stg_T_addr; wire [3:0] stg_T_data;
    wire activate, reset_state, step_req, busy, bank, configured, tx_req, tx_done;
    wire [15:0] step_n; wire [31:0] gen; wire [5:0] rb_addr; wire [3:0] state_probe;
    wire [6:0] rb_rd_addr; wire [7:0] rb_rd; wire [6:0] rlen;
    // power-on reset: first ~1.2 ms after configuration
    reg [15:0] por = 0;
    always @(posedge clk) if (!por[15]) por <= por + 1;
    wire rst = ~por[15];
    s4_core core (
        .clk(clk), .reset(rst),
        .stg_we_S(stg_we_S), .stg_S_addr(stg_S_addr), .stg_S_data(stg_S_data),
        .stg_we_C(stg_we_C), .stg_C_addr(stg_C_addr), .stg_C_data(stg_C_data),
        .stg_we_P(stg_we_P), .stg_P_addr(stg_P_addr), .stg_P_data(stg_P_data),
        .stg_we_T(stg_we_T), .stg_T_addr(stg_T_addr), .stg_T_data(stg_T_data),
        .activate(activate), .reset_state(reset_state), .step_req(step_req), .step_n(step_n),
        .busy(busy), .gen(gen), .bank(bank), .configured(configured),
        .rb_addr(rb_addr), .state_probe(state_probe));
    s4_loader ldr (
        .clk(clk), .reset(rst), .rx(uart_rxd),
        .stg_we_S(stg_we_S), .stg_S_addr(stg_S_addr), .stg_S_data(stg_S_data),
        .stg_we_C(stg_we_C), .stg_C_addr(stg_C_addr), .stg_C_data(stg_C_data),
        .stg_we_P(stg_we_P), .stg_P_addr(stg_P_addr), .stg_P_data(stg_P_data),
        .stg_we_T(stg_we_T), .stg_T_addr(stg_T_addr), .stg_T_data(stg_T_data),
        .activate(activate), .reset_state(reset_state), .step_req(step_req), .step_n(step_n),
        .busy(busy), .gen(gen), .bank(bank), .configured(configured),
        .rb_addr(rb_addr), .state_probe(state_probe),
        .rb_rd_addr(rb_rd_addr), .rb_rd(rb_rd), .rlen(rlen), .tx_req(tx_req), .tx_done(tx_done));
    s4_uart_io uio (.clk(clk), .reset(rst), .rb_rd(rb_rd), .rb_rd_addr(rb_rd_addr), .rlen(rlen), .tx_req(tx_req), .tx_done(tx_done), .tx(uart_txd));
    assign led_busy = busy;
    assign led_bank = bank;
    assign led_cfg = configured;
endmodule
