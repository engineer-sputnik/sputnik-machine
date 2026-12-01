#!/usr/bin/env bash
# Read-only local inventory; does not program or change any device.
set -u
printf '%s\n' '=== Sputnik Machine: local inventory (no network, no flashing) ==='
printf '\nSystem: '; uname -a
printf '\nTools:\n'
for name in python3 yosys nextpnr-gowin nextpnr-himbaechel gowin_pack gowin_unpack openFPGALoader gowin_loader iverilog verilator gtkwave ghdl; do
  if command -v "$name" >/dev/null 2>&1; then
    printf '%-22s %s\n' "$name" "$(command -v "$name")"
  else
    printf '%-22s %s\n' "$name" '(not in PATH)'
  fi
done
printf '\nConnected USB devices (if lsusb exists):\n'
if command -v lsusb >/dev/null 2>&1; then lsusb; else echo 'lsusb not installed'; fi
printf '\nPossible serial endpoints:\n'
for item in /dev/ttyUSB* /dev/ttyACM*; do
  if [ -e "$item" ]; then ls -l "$item"; fi
done
printf '\nNever infer pinout or flash safety from a USB name alone.\n'
