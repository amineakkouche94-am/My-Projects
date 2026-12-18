#!/usr/bin/env bash
# Screenshot of Wireshark on the Modbus TCP capture of scenario S06 (E-stop), showing the remote-I/O traffic
# (port 5502) with the frame that carries the E-stop input selected and decoded.
# Needs Xvfb, Wireshark (Qt), xdotool, ImageMagick.
set -euo pipefail
cd "$(dirname "$0")/../.."
pcap=${PCAP:-results/evidence/modbus_estop.pcap}
out=${1:-docs/figures/wireshark_estop.png}
frame=${FRAME:-230}
disp=:$((40 + RANDOM % 9)); home=$(mktemp -d)
cleanup() { kill "${ws:-}" "${xv:-}" 2>/dev/null || true; rm -rf "${home:?}"; }
trap cleanup EXIT
Xvfb "$disp" -screen 0 1500x900x24 >/dev/null 2>&1 & xv=$!
sleep 1
mkdir -p "$home/.config/wireshark"
printf 'gui.geometry_main_maximized: TRUE\ngui.packet_list_show_minimap: FALSE\n' > "$home/.config/wireshark/preferences"
HOME=$home XDG_CONFIG_HOME=$home/.config DISPLAY=$disp wireshark -o "mbtcp.tcp.port:5020,5502" \
  -Y "mbtcp && tcp.port == 5502" -r "$pcap" -g "$frame" >/dev/null 2>&1 & ws=$!
sleep 10
wid=$(DISPLAY=$disp xdotool search --onlyvisible --class "wireshark" | tail -1)
DISPLAY=$disp xdotool windowsize "$wid" 1500 900 windowmove "$wid" 0 0
sleep 1
# packet details: expand "Modbus" (y = 562), then "Modbus/TCP" (y = 548) with all their subtrees
DISPLAY=$disp xdotool mousemove 50 562 click 1
sleep 1
DISPLAY=$disp xdotool key shift+Right
sleep 1
DISPLAY=$disp xdotool mousemove 50 548 click 1
sleep 1
DISPLAY=$disp xdotool key shift+Right
sleep 1
DISPLAY=$disp xdotool mousemove 900 120
sleep 1
DISPLAY=$disp import -window root "$out"
echo "saved $out"
