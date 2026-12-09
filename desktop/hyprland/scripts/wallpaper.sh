#!/usr/bin/env bash
# Применяет сохранённые обои при входе. Путь хранится в ~/.config/magziro/wallpaper.
# swww масштабирует под каждый монитор (режим crop).
CFG="$HOME/.config/magziro/wallpaper"
DEFAULT=/usr/share/magziro/MagziroCustomer/wallpapers/default.png

for _ in $(seq 1 20); do
    swww query >/dev/null 2>&1 && break
    sleep 0.3
done

img="$DEFAULT"
[[ -r "$CFG" ]] && img="$(head -n1 "$CFG")"
[[ -f "$img" ]] || img="$DEFAULT"
[[ -f "$img" ]] && swww img "$img" --resize crop --transition-type fade
