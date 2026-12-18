#!/usr/bin/env bash
# Screenshot of a debugging session in a terminal (tmux, two panes):
#   left  : `make debug-qemu` -- the firmware in QEMU (netduinoplus2, STM32F405), USART2 on the terminal
#   right : gdb-multiarch attached to QEMU's gdbstub, one breakpoint in tcu_step, then free running
# Operator commands are then typed on the left pane. Needs Xvfb, xterm, tmux, xdotool, ImageMagick.
set -euo pipefail
cd "$(dirname "$0")/../.."
out=${1:-docs/figures/qemu_gdb_session.png}
make -s fw >/dev/null
disp=:$((60 + RANDOM % 9)); sock=cap$$
cleanup() { tmux -L "$sock" kill-server 2>/dev/null || true; kill "${xt:-}" "${xv:-}" 2>/dev/null || true; pkill -f "tcu_qemu.elf -s -S" 2>/dev/null || true; }
trap cleanup EXIT
Xvfb "$disp" -screen 0 1700x900x24 >/dev/null 2>&1 & xv=$!
sleep 1
export PS1_SET="export PS1='\[\e[1;32m\]02-virtual-stm32-control-unit\[\e[0m\]\$ '; clear"
tmux -L "$sock" -f /dev/null new-session -d -s s -x 212 -y 52 "bash --norc"
tmux -L "$sock" set -g status-style "bg=colour236,fg=colour250"
tmux -L "$sock" set -g status-left " qemu | gdb " ; tmux -L "$sock" set -g status-right ""
tmux -L "$sock" set -g status-left-length 30; tmux -L "$sock" set -g window-status-format ""; tmux -L "$sock" set -g window-status-current-format ""
tmux -L "$sock" split-window -h -t s "bash --norc"
for p in 0 1; do tmux -L "$sock" send-keys -t s.$p "cd '$PWD'; $PS1_SET" Enter; done
DISPLAY=$disp xterm -geometry 212x52+0+0 -fa 'DejaVu Sans Mono' -fs 9 -bg '#1d1f21' -fg '#d0d0d0' \
  -e tmux -L "$sock" attach -t s >/dev/null 2>&1 & xt=$!
sleep 2
L() { tmux -L "$sock" send-keys -t s.0 "$1" Enter; sleep "${2:-1}"; }
U() { tmux -L "$sock" send-keys -t s.0 "$1" C-j; sleep "${2:-1}"; }   # USART2 lines end with LF
R() { tmux -L "$sock" send-keys -t s.1 "$1" Enter; sleep "${2:-1}"; }
L "make -s debug-qemu" 2
R "gdb-multiarch -q build/fw/tcu_qemu.elf" 2
R "target remote :1234" 1
R "continue" 2
U "START" 4
U "SP 50.5" 3
tmux -L "$sock" send-keys -t s.1 C-c; sleep 1
R "break tcu_step" 1
R "continue" 2
R "bt" 1
R "print *in" 1
R "finish" 2
R "print app->last" 1
R "print tcu_state_name(app->last.state)" 1
R "delete 1" 1
R "continue" 2
U "STATUS" 4
wid=$(DISPLAY=$disp xdotool search --onlyvisible --class xterm | head -1)
DISPLAY=$disp import -window "$wid" "$out"
echo "saved $out"
