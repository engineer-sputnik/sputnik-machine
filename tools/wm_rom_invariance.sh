#!/usr/bin/env bash
# B3: prove that changing ROM *contents* leaves netlist topology and placement
# unchanged, so timing cannot need re-checking when only game data changes.
# Two builds, one data constant different (RUN 768 vs 512); compare cell->BEL.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p /tmp/rominv artifacts/wm
python3 tools/inv_rom_b.py
for v in a b; do
  if [ "$v" = a ]; then
    rom=artifacts/wm/rom.mem
  else
    rom=/tmp/rominv/rom_b.mem
  fi
  cat > /tmp/rominv/top_$v.v <<EOF
module top_wm_probe (
    input  wire clk, reset, btn_left, btn_right, btn_jump,
    output wire led1, led2, led3, led4
);
    wire signed [19:0] x, y;
    wire signed [15:0] vx, vy, cam;
    wire ground, dead, done;
    wm_core_v1 #(.ROM_FILE("$rom"), .MAP_FILE("artifacts/wm/map.mem"))
      m (.clk(clk), .reset(reset), .btn_left(btn_left), .btn_right(btn_right),
         .btn_jump(btn_jump), .x(x), .y(y), .vx(vx), .vy(vy), .ground(ground),
         .cam(cam), .dead(dead), .frame_done(done), .dbg_airj());
    assign led1 = x[0] ^ y[0] ^ vx[0] ^ vy[0] ^ cam[0] ^ ground ^ dead ^ done;
    assign led2 = x[5] ^ y[5] ^ vx[5] ^ vy[5] ^ cam[5];
    assign led3 = x[10] ^ y[10] ^ vx[10] ^ vy[10] ^ cam[10];
    assign led4 = x[19] ^ y[19] ^ vx[15] ^ vy[15] ^ cam[15];
endmodule
EOF
  yosys -p "read_verilog -Ihardware/wm hardware/wm/wm_core_v1.v /tmp/rominv/top_$v.v; synth_gowin -top top_wm_probe -json /tmp/rominv/$v.json" \
      > /tmp/rominv/$v.yosys.log 2>&1
  nextpnr-himbaechel --json /tmp/rominv/$v.json --write /tmp/rominv/$v.pnr.json \
      --device GW1NR-LV9QN88PC6/I5 --vopt family=GW1N-9C \
      --vopt cst=/tmp/probe.cst --freq 27 --seed 23 \
      --report /tmp/rominv/$v.report.json > /tmp/rominv/$v.pnr.log 2>&1
done
python3 tools/inv_compare.py
