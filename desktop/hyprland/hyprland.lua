-- Linux Magziro — Hyprland (Lua). Hyprland 0.57+ читает только этот формат.
-- HyDE подключает файл последним как слой пользовательских настроек; без HyDE
-- этот же файл работает как самостоятельный конфиг.

-- HyDE перезагружает этот файл через require() во время своей инициализации.
-- Не применяем настройки дважды: второй вызов сразу выходит, а HyDE после
-- возврата продолжит выполнение, после чего наши настройки лягут поверх него.
if _G.__magziro_hyprland_loaded then return end
_G.__magziro_hyprland_loaded = true

-- Если HyDE установлен, сначала загружаем его точку входа. Без HyDE просто
-- продолжаем: Magziro умеет работать до завершения фоновой установки HyDE.
if not hyde then
    local share = os.getenv("XDG_DATA_HOME") or ((os.getenv("HOME") or "") .. "/.local/share")
    local entry = share .. "/hypr/hyde.lua"
    local handle = io.open(entry, "r")
    if handle then
        handle:close()
        dofile(entry)
    end
end

local mod = "SUPER"
local terminal = "kitty"
local files = "thunar"
local browser = "firefox"
local menu = "rofi -show drun -show-icons"

local function quote(value)
    return "'" .. tostring(value):gsub("'", "'\\''") .. "'"
end

local function shell(command)
    return hl.dsp.exec_cmd("sh -c " .. quote(command))
end

hl.env("XCURSOR_SIZE", "24")
hl.env("QT_QPA_PLATFORM", "wayland;xcb")
hl.env("XDG_CURRENT_DESKTOP", "Hyprland")
hl.env("XDG_SESSION_TYPE", "wayland")

-- Самостоятельный режим: пока HyDE ещё не установлен, Hyprland запускается
-- напрямую и должен сам настроить монитор и рабочий стол.
if not hyde then
    hl.monitor({
        output = "",
        mode = "preferred",
        position = "auto",
        scale = "auto",
    })

    hl.config({
        general = {
            gaps_in = 5,
            gaps_out = 10,
            border_size = 1,
            col = {
                active_border = "rgba(ffffffcc)",
                inactive_border = "rgba(333333aa)",
            },
            layout = "dwindle",
            resize_on_border = true,
        },
        dwindle = {
            preserve_split = true,
        },
        misc = {
            disable_hyprland_logo = true,
            disable_splash_rendering = true,
            force_default_wallpaper = 0,
        },
    })

    hl.on("hyprland.start", function()
        hl.exec_cmd("pgrep -x waybar >/dev/null || waybar")
        hl.exec_cmd("pgrep -x swaync >/dev/null || swaync")
        hl.exec_cmd("pgrep -x swww-daemon >/dev/null || swww-daemon")
        hl.exec_cmd("sh -c 'sleep 1; ~/.config/hypr/scripts/wallpaper.sh'")
        hl.exec_cmd("pgrep -x wl-paste >/dev/null || sh -c 'wl-paste --type text --watch cliphist store & wl-paste --type image --watch cliphist store &'")
        hl.exec_cmd("pgrep -f polkit-gnome-authentication-agent-1 >/dev/null || /usr/lib/polkit-gnome/polkit-gnome-authentication-agent-1")
        hl.exec_cmd("~/.config/hypr/scripts/first-run.sh")
        hl.exec_cmd("/usr/local/bin/magziro-warning")
    end)
else
    hl.on("hyprland.start", function()
        hl.exec_cmd("/usr/local/bin/magziro-warning")
    end)
end

-- Одиночное нажатие Super открывает меню приложений. Отслеживаем события,
-- чтобы меню не появлялось после Super+T и других комбинаций.
local super_down = false
local super_used = false
hl.on("input.keyboard.key", function(code, _time, state)
    if code == 133 or code == 134 then -- Super_L / Super_R
        if state == 1 then
            super_down = true
            super_used = false
        elseif super_down and not super_used then
            hl.exec_cmd(menu)
            super_down = false
        else
            super_down = false
        end
    elseif state == 1 and super_down then
        super_used = true
    end
end)

-- Переопределяем бинды HyDE, которые конфликтуют с раскладкой Magziro.
hl.unbind(mod .. " + T")
hl.unbind(mod .. " + C")
hl.unbind(mod .. " + Z")
hl.unbind(mod .. " + Return")
hl.unbind("Print")
hl.unbind("SHIFT + Print")
hl.unbind("CTRL + Print")

hl.bind(mod .. " + T", hl.dsp.exec_cmd(terminal), {
    description = "[Launcher|Apps] terminal (Magziro)",
})
hl.bind(mod .. " + Return", hl.dsp.exec_cmd(terminal), {
    description = "[Launcher|Apps] terminal (Magziro)",
})
hl.bind(mod .. " + C", hl.dsp.window.close(), {
    description = "[Window Management] close focused window (Magziro)",
})
hl.bind(mod .. " + Z", hl.dsp.exec_cmd("magziro-customer --page appearance"), {
    description = "[Magziro] appearance settings",
})
hl.bind(mod .. " + Space", hl.dsp.exec_cmd(menu), {
    description = "[Launcher|Apps] application menu (Magziro)",
})
hl.bind(mod .. " + E", hl.dsp.exec_cmd(files), {
    description = "[Launcher|Apps] file manager (Magziro)",
})
hl.bind(mod .. " + B", hl.dsp.exec_cmd(browser), {
    description = "[Launcher|Apps] browser (Magziro)",
})
hl.bind(mod .. " + O", hl.dsp.exec_cmd(terminal .. " -e opencode"), {
    description = "[Magziro] opencode",
})
hl.bind(mod .. " + I", hl.dsp.exec_cmd("magziro-customer --page gaming"), {
    description = "[Magziro] gaming settings",
})
hl.bind(mod .. " + SHIFT + M", hl.dsp.exec_cmd("missioncenter"), {
    description = "[Magziro] system monitor",
})
hl.bind(mod .. " + SHIFT + D", hl.dsp.exec_cmd("nwg-displays"), {
    description = "[Magziro] display settings",
})
hl.bind(mod .. " + SHIFT + E", hl.dsp.exit(), {
    description = "[Window Management] exit session",
})
hl.bind(mod .. " + N", shell("command -v swaync-client >/dev/null && swaync-client -t -sw || dunstctl close-all"), {
    description = "[Magziro] notifications",
})
hl.bind(mod .. " + V", shell("cliphist list | rofi -dmenu -display-columns 2 | cliphist decode | wl-copy"), {
    description = "[Magziro] clipboard history",
})

hl.bind("Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh area"), {
    description = "[Magziro] screenshot area",
})
hl.bind("SHIFT + Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh full"), {
    description = "[Magziro] screenshot full screen",
})
hl.bind("CTRL + Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/screenshot.sh clip"), {
    description = "[Magziro] screenshot to clipboard",
})
hl.bind(mod .. " + Print", hl.dsp.exec_cmd("~/.config/hypr/scripts/record.sh"), {
    description = "[Magziro] record screen",
})

-- В самостоятельном режиме HyDE ещё не добавил навигацию и рабочие столы.
if not hyde then
    hl.bind(mod .. " + Q", hl.dsp.window.close(), { description = "[Window Management] close" })
    hl.bind(mod .. " + F", hl.dsp.window.fullscreen(), { description = "[Window Management] fullscreen" })
    hl.bind(mod .. " + SHIFT + Space", hl.dsp.window.float({ action = "toggle" }), {
        description = "[Window Management] toggle floating",
    })
    hl.bind(mod .. " + P", hl.dsp.window.pseudo(), { description = "[Window Management] pseudo" })
    hl.bind(mod .. " + J", hl.dsp.layout("togglesplit"), { description = "[Window Management] split" })

    hl.bind(mod .. " + left", hl.dsp.focus({ direction = "left" }))
    hl.bind(mod .. " + right", hl.dsp.focus({ direction = "right" }))
    hl.bind(mod .. " + up", hl.dsp.focus({ direction = "up" }))
    hl.bind(mod .. " + down", hl.dsp.focus({ direction = "down" }))

    for i = 1, 10 do
        local key = i % 10
        hl.bind(mod .. " + " .. key, hl.dsp.focus({ workspace = i }))
        hl.bind(mod .. " + SHIFT + " .. key, hl.dsp.window.move({ workspace = i }))
    end
    hl.bind(mod .. " + mouse_down", hl.dsp.focus({ workspace = "e+1" }))
    hl.bind(mod .. " + mouse_up", hl.dsp.focus({ workspace = "e-1" }))
    hl.bind(mod .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
    hl.bind(mod .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })

    hl.bind("XF86AudioRaiseVolume", hl.dsp.exec_cmd("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+"), {
        locked = true,
        repeating = true,
    })
    hl.bind("XF86AudioLowerVolume", hl.dsp.exec_cmd("wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-"), {
        locked = true,
        repeating = true,
    })
    hl.bind("XF86AudioMute", hl.dsp.exec_cmd("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"), {
        locked = true,
    })
    hl.bind("XF86MonBrightnessUp", hl.dsp.exec_cmd("brightnessctl set 5%+"), {
        locked = true,
        repeating = true,
    })
    hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd("brightnessctl set 5%-"), {
        locked = true,
        repeating = true,
    })
    hl.bind("XF86AudioPlay", hl.dsp.exec_cmd("playerctl play-pause"), { locked = true })
    hl.bind("XF86AudioNext", hl.dsp.exec_cmd("playerctl next"), { locked = true })
    hl.bind("XF86AudioPrev", hl.dsp.exec_cmd("playerctl previous"), { locked = true })
end

-- Пользовательские/сгенерированные настройки применяются последними.
local function load_optional(name)
    local config_home = os.getenv("XDG_CONFIG_HOME") or ((os.getenv("HOME") or "") .. "/.config")
    local path = config_home .. "/hypr/" .. name
    local handle = io.open(path, "r")
    if handle then
        handle:close()
        dofile(path)
    end
end

load_optional("input.lua")
load_optional("magziro-appearance.lua")
load_optional("monitors.lua")
