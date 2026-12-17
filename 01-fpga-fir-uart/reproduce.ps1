# Windows PowerShell wrapper: runs the Linux reproduction inside WSL (Ubuntu 24.04 recommended).
# Native Windows use is possible with GHDL for Windows + Python, but only the WSL path is tested.
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$wslPath = (wsl wslpath -a ($here -replace '\\','/')).Trim()
wsl bash -lc "cd '$wslPath' && ./reproduce.sh $args"
