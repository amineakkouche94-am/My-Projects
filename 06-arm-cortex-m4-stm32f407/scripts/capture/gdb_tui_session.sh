#!/usr/bin/env bash
# Screenshot of gdb-multiarch in TUI mode (registers + source) on the Section 2 assembly image running in QEMU
# (netduinoplus2), stopped at the deepest call of the recursive lab_fact(5). Bottom pane: QEMU semihosting output.
# Needs Xvfb, xterm, tmux, xdotool, ImageMagick, qemu-system-arm, gdb-multiarch.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:-docs/figures/gdb_tui_lab_fact.png}
make -s firmware >/dev/null
disp=:$((50 + RANDOM % 9)); sock=cap$$
cleanup() { tmux -L "$sock" kill-server 2>/dev/null || true; kill "${xt:-}" "${xv:-}" 2>/dev/null || true; pkill -f "sec2_lab2.elf -s -S" 2>/dev/null || true; }
trap cleanup EXIT
Xvfb "$disp" -screen 0 1700x1000x24 >/dev/null 2>&1 & xv=$!
sleep 1
tmux -L "$sock" -f /dev/null new-session -d -s s -x 190 -y 56 "env TERM=xterm-256color bash --norc"
tmux -L "$sock" set -g status off
tmux -L "$sock" split-window -v -l 9 -t s "bash --norc"
for p in 0 1; do tmux -L "$sock" send-keys -t s.$p "cd '$PWD'; export PS1='\[\e[1;32m\]06-arm-cortex-m4-stm32f407\[\e[0m\]\$ '; clear" Enter; done
DISPLAY=$disp xterm -geometry 190x56+0+0 -fa 'DejaVu Sans Mono' -fs 9 -bg '#1d1f21' -fg '#d0d0d0' \
  -e tmux -L "$sock" attach -t s >/dev/null 2>&1 & xt=$!
sleep 2
Q() { tmux -L "$sock" send-keys -t s.1 "$1" Enter; sleep "${2:-1}"; }
G() { tmux -L "$sock" send-keys -t s.0 "$1" Enter; sleep "${2:-1}"; }
Q "qemu-system-arm -M netduinoplus2 -nographic -monitor none -semihosting-config enable=on,target=native -serial null -kernel build/fw/sec2_lab2.elf -s -S" 2
G "gdb-multiarch -q build/fw/sec2_lab2.elf" 2
G "target remote :1234" 1
G "break lab_fact if \$r0 == 1" 1
G "continue" 3
G "layout regs" 2
G "backtrace" 1
G "print/x \$sp" 1
G "x/8xw \$sp" 1
G "refresh" 2
wid=$(DISPLAY=$disp xdotool search --onlyvisible --class xterm | head -1)
DISPLAY=$disp import -window "$wid" "$out"
echo "saved $out"
