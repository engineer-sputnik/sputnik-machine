// EXP-0045: shared UART TX. Two frame sources, one transmitter:
//   - game state frame (10 bytes, A5 ...) on every game tick, as in EXP-0043;
//   - loader reply (7 bytes, 5A A5 ...) has priority; a tick frame that would
//     collide with it is dropped (readback only, never behaviour).
module flappy_uart_io #(parameter DIV = 234) (
    input  wire clk, input wire reset,
    input  wire tick_req,
    input  wire [15:0] tcnt, input  wire [8:0] q, input  wire [7:0] y, input  wire [4:0] v,
    input  wire [15:0] score, input  wire dead, input  wire held,
    input  wire [55:0] ldr_buf, input  wire ldr_req,
    output reg  resp_ack,
    output wire tx
);
    reg [7:0] dbuf [0:9];
    reg [3:0] didx = 0, dlen = 10;
    reg dbsy = 0;
    reg [55:0] lpending = 0; reg lpend = 0;
    reg tx_busy_d1 = 0; wire tx_busy; reg tx_start = 0;
    uart_tx #(.DIV(DIV)) utx (.clk(clk), .start(tx_start), .data(dbuf[didx]), .tx(tx), .busy(tx_busy));
    integer i;
    always @(posedge clk) begin
        tx_start <= 0; tx_busy_d1 <= tx_busy; resp_ack <= 0;
        if (reset) begin dbsy<=0; didx<=0; lpend<=0; end
        else begin
            if (ldr_req) begin lpending <= ldr_buf; lpend <= 1; end
            if (!dbsy) begin
                if (lpend) begin
                    lpend <= 0; for (i=0;i<7;i++) dbuf[i] <= lpending[8*i +: 8];
                    dlen <= 7; didx <= 0; dbsy <= 1; tx_start <= 1; resp_ack <= 1;
                end else if (tick_req) begin
                    dbuf[0]<=8'hA5; dbuf[1]<=tcnt[7:0]; dbuf[2]<=tcnt[15:8];
                    dbuf[3]<={7'b0,q[8]}; dbuf[4]<=q[7:0]; dbuf[5]<=y;
                    dbuf[6]<={3'b0,v}; dbuf[7]<=score[7:0]; dbuf[8]<=score[15:8];
                    dbuf[9]<={6'b0,dead,held};
                    dlen <= 10; didx <= 0; dbsy <= 1; tx_start <= 1;
                end
            end else if (tx_busy_d1 && !tx_busy) begin   // byte finished (proven sub2 pattern)
                if (didx == dlen-1) dbsy <= 0;
                else begin didx <= didx + 1; tx_start <= 1; end
            end
        end
    end
endmodule
