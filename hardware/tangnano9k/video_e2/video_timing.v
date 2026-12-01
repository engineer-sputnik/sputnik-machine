// 640x480@60 (25.2 MHz pixel clock) raster generator + test pattern.
// h: 640 active + 16 fp + 96 sync + 48 bp = 800
// v: 480 active + 10 fp +  2 sync + 33 bp = 525
module video_timing (
    input  wire       pclk,     // pixel clock (or faster clock with ce)
    input  wire       ce,       // pixel-rate clock enable
    input  wire       reset,
    output reg        de,
    output reg        hsync,
    output reg        vsync,
    output reg  [7:0] r,
    output reg  [7:0] g,
    output reg  [7:0] b,
    output reg  [15:0] frame
);
    reg [9:0] h = 0, v = 0;
    wire last_h = (h == 10'd799);
    wire last_v = (v == 10'd524);

    always @(posedge pclk) begin
        if (reset) begin
            h <= 0; v <= 0; frame <= 0;
        end else if (ce) begin
            h <= last_h ? 10'd0 : h + 10'd1;
            if (last_h) begin
                v <= last_v ? 10'd0 : v + 10'd1;
                if (last_v) frame <= frame + 16'd1;
            end
        end
    end

    wire active = (h < 10'd640) && (v < 10'd480);

    // 8 colour bars, 80 px each; moving 8x8 white marker on row 464..471
    wire [9:0] bx = h;
    reg [2:0] baridx;
    always @(*) begin
        if      (bx < 10'd80)  baridx = 3'd0;
        else if (bx < 10'd160) baridx = 3'd1;
        else if (bx < 10'd240) baridx = 3'd2;
        else if (bx < 10'd320) baridx = 3'd3;
        else if (bx < 10'd400) baridx = 3'd4;
        else if (bx < 10'd480) baridx = 3'd5;
        else if (bx < 10'd560) baridx = 3'd6;
        else                   baridx = 3'd7;
    end
    wire [9:0] mx = {frame[7:0], 2'b00};   // marker x = (frame*4) % 1024
    wire marker = (v >= 10'd464) && (v < 10'd472) &&
                  (h >= mx) && (h < mx + 10'd8) && (mx < 10'd632);

    always @(posedge pclk) if (ce) begin
        de    <= active;
        // active-high internally; top level inverts for DVI control codes
        hsync <= (h >= 10'd656) && (h < 10'd752);
        vsync <= (v >= 10'd490) && (v < 10'd492);
        if (marker) begin
            r <= 8'hFF; g <= 8'hFF; b <= 8'hFF;
        end else begin
            // bars: white, yellow, cyan, green, magenta, red, blue, black
            r <= (baridx == 0 || baridx == 1 || baridx == 4 || baridx == 5) ? 8'hFF : 8'h00;
            g <= (baridx == 0 || baridx == 1 || baridx == 2 || baridx == 3) ? 8'hFF : 8'h00;
            b <= (baridx == 0 || baridx == 2 || baridx == 4 || baridx == 6) ? 8'hFF : 8'h00;
        end
    end
endmodule
