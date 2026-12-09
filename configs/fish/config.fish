# Linux Magziro — Fish
set -g fish_greeting
fish_add_path ~/.cargo/bin ~/.local/bin

alias ll 'ls -lah --color=auto'
alias update 'sudo pacman -Syu'
alias neo 'fastfetch'

function fish_prompt
    set -l last $status
    set_color brwhite
    echo -n '╭─ '
    set_color white --bold
    echo -n (whoami)
    set_color brblack
    echo -n ' @ '
    set_color white
    echo -n (prompt_pwd)
    if test $last -ne 0
        set_color red
        echo -n " [$last]"
    end
    echo
    set_color brwhite
    echo -n '╰─❯ '
    set_color normal
end

function fish_right_prompt
    set_color brblack
    date +%H:%M
    set_color normal
end

if status is-interactive; and test -z "$MAGZIRO_FETCH_SHOWN"
    set -gx MAGZIRO_FETCH_SHOWN 1
    command -q fastfetch; and fastfetch
end
