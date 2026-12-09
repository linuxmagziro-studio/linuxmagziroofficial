#!/usr/bin/env bash
# Открывает HyDE Customization при первом входе. Флаг лежит в ~/.config/magziro,
# поэтому при переустановке с сохранением /home окно повторно не появится.
flag="$HOME/.config/magziro/first-run-done"
[[ -e "$flag" ]] && exit 0
mkdir -p "$HOME/.config/magziro"
sleep 3
    magziro-customer --first-run &
touch "$flag"
