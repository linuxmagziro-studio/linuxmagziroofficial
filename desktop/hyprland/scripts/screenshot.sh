#!/usr/bin/env bash
# Скриншоты: area | full | clip. Файлы сохраняются в ~/Pictures/Screenshots.
dir="$HOME/Pictures/Screenshots"
mkdir -p "$dir"
file="$dir/magziro-$(date +%Y%m%d-%H%M%S).png"

case "${1:-area}" in
    full) grim "$file" ;;
    clip) region="$(slurp)" || exit 0; grim -g "$region" - | wl-copy ; notify-send "Magziro" "Скриншот в буфере обмена"; exit 0 ;;
    *)    region="$(slurp)" || exit 0; grim -g "$region" "$file" ;;
esac

[[ -f "$file" ]] && { wl-copy < "$file"; notify-send -i "$file" "Magziro" "Скриншот сохранён: $file"; }
