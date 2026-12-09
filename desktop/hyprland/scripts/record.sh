#!/usr/bin/env bash
# Запись видео экрана: первое нажатие — старт (выбор области), повторное — стоп.
dir="$HOME/Videos/Recordings"
mkdir -p "$dir"

if pgrep -x wf-recorder >/dev/null; then
    pkill -INT -x wf-recorder
    notify-send "Magziro" "Запись остановлена"
    exit 0
fi

region="$(slurp)" || exit 0
file="$dir/magziro-$(date +%Y%m%d-%H%M%S).mp4"
notify-send "Magziro" "Запись началась. Нажмите Super+PrintScreen для остановки"
exec wf-recorder -g "$region" -f "$file"
