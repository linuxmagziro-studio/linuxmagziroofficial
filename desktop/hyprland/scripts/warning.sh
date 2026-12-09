#!/usr/bin/env bash
# Показывает пользовательское предупреждение при входе (если задано в MagziroCustomer).
f="$HOME/.config/magziro/warning.txt"
[[ -r "$f" ]] || exit 0
msg="$(cat "$f")"
[[ -n "${msg//[[:space:]]/}" ]] || exit 0
sleep 4
notify-send "Linux Magziro" "$msg" >/dev/null 2>&1 || true
