"""Хранение и применение настроек MagziroCustomer.

Все пользовательские файлы лежат в ~/.config/magziro (раздел /home) и поэтому
сохраняются после перезагрузки, обновления и переустановки с сохранением /home.
Здесь же: мониторы, игровые профили, поиск пакетов и резервные копии.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path.home()
CFG_DIR = HOME / ".config" / "magziro"
HYPR_DIR = HOME / ".config" / "hypr"
KITTY_DIR = HOME / ".config" / "kitty"
APPEARANCE_JSON = CFG_DIR / "appearance.json"
THEME_JSON = CFG_DIR / "theme.json"
WALLPAPER_FILE = CFG_DIR / "wallpaper"
WARNING_FILE = CFG_DIR / "warning.txt"
USER_WALLS = CFG_DIR / "wallpapers"
MONITORS_LUA = HYPR_DIR / "monitors.lua"
SHARE = Path("/usr/share/magziro/MagziroCustomer")
SHIPPED_HYPRLAND_LUA = SHARE.parent / "desktop" / "hyprland" / "hyprland.lua"
BUILTIN_WALLS = SHARE / "wallpapers"
BACKUP_DIR = Path(os.environ.get("MAGZIRO_BACKUP_DIR", HOME / "MagziroBackups"))
OPTIMIZE_CONF = Path("/etc/magziro/optimize.conf")

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}

THEMES = {
    "dark": {"bg": "#cc0b0b0f", "fg": "#f2f2f2", "dim": "#8a8a96", "accent": "#7aa2f7", "kitty_bg": "#000000"},
    "light": {"bg": "#ccf5f5f7", "fg": "#15151a", "dim": "#5c5c66", "accent": "#2a5bd7", "kitty_bg": "#ffffff"},
    "blackwhite": {"bg": "#cc000000", "fg": "#ffffff", "dim": "#8a8a8a", "accent": "#ffffff", "kitty_bg": "#000000"},
}

DEFAULTS = {
    "theme": "blackwhite",
    "accent": "",
    "rounding": 12,
    "opacity": 0.95,
    "animations": True,
    "panel_radius": 14,
    "panel_opacity": 0.8,
    "gaps_in": 5,
    "gaps_out": 10,
    "border_size": 1,
    "font_family": "JetBrainsMono Nerd Font",
    "font_size": 12,
    "custom_warning": "",
}

ROTATIONS = [
    ("Альбом (горизонтально)", 0),
    ("Книга (вертикально, 90°)", 1),
    ("Альбом перевёрнутый (180°)", 2),
    ("Книга перевёрнутая (270°)", 3),
    ("Альбом зеркально", 4),
    ("Книга зеркально (90°)", 5),
    ("Альбом перевёрнутый зеркально", 6),
    ("Книга перевёрнутая зеркально (270°)", 7),
]

GAMING_PACKAGES = [
    ("steam", "Steam"),
    ("lutris", "Lutris"),
    ("wine", "Wine"),
    ("winetricks", "Winetricks"),
    ("protontricks", "Protontricks"),
    ("gamescope", "Gamescope"),
    ("gamemode", "GameMode"),
    ("mangohud", "MangoHud"),
    ("btop", "btop++"),
    ("mission-center", "Диспетчер задач"),
    ("opencode", "opencode"),
    ("protonup-qt", "ProtonUp-Qt"),
]

MODE_RE = re.compile(r"^(\d+)x(\d+)@([\d.]+)Hz$")


# ---------------------------------------------------------------- утилиты
def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    os.replace(tmp, path)


def _run(cmd, timeout=20, stdin: str | None = None):
    """Возвращает (код, stdout, stderr). Не бросает исключений."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=stdin)
        return p.returncode, p.stdout, p.stderr
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as e:
        return 127, "", str(e)


def _read(cmd, timeout=15) -> str:
    return _run(cmd, timeout=timeout)[1]


def run_in_terminal(shell_cmd: str) -> None:
    """Открывает команду в терминале, чтобы был виден вывод и запрос пароля."""
    script = f'{shell_cmd}; printf "\\nГотово. Нажмите Enter, чтобы закрыть..."; read -r _'
    if shutil.which("kitty"):
        subprocess.Popen(["kitty", "-e", "bash", "-lc", script])
    else:
        subprocess.Popen(["bash", "-lc", script])


# ---------------------------------------------------------------- тема
def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(APPEARANCE_JSON.read_text(encoding="utf-8")))
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return cfg


def save(cfg: dict) -> None:
    _atomic_write(APPEARANCE_JSON, json.dumps(cfg, indent=2, ensure_ascii=False))


def warning_text() -> str:
    return str(load().get("custom_warning") or "")


def set_warning(text: str) -> None:
    cfg = load()
    cfg["custom_warning"] = text.strip()
    save(cfg)
    _atomic_write(WARNING_FILE, cfg["custom_warning"] + "\n")


HYDE_LOADER = '''-- ---- Linux Magziro ----
local function magziro_load(name)
    local dir = os.getenv("XDG_CONFIG_HOME") or ((os.getenv("HOME") or "") .. "/.config")
    local file = io.open(dir .. "/hypr/" .. name, "r")
    if file then
        file:close()
        dofile(dir .. "/hypr/" .. name)
    end
end
magziro_load("input.lua")
magziro_load("magziro-appearance.lua")
magziro_load("monitors.lua")
'''


def _ensure_hyde_source() -> None:
    """Гарантирует, что Lua-конфиг Hyprland подключает настройки Magziro.

    На новых установках ~/.config/hypr/hyprland.lua уже содержит этот блок.
    Для старых профилей с автогенерированным hyprland.lua добавляем загрузчик,
    чтобы MagziroCustomer не терял оформление после установки HyDE.
    """
    target = HYPR_DIR / "hyprland.lua"
    try:
        text = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    if "magziro-appearance.lua" in text:
        return
    if "AUTOGENERATED HYPRLAND CONFIG" in text:
        # HyDE сохраняет этот файл как пользовательский, но автогенерированный
        # конфиг перекрывает его настройки. Заменяем на конфиг Magziro и
        # оставляем резервную копию.
        if SHIPPED_HYPRLAND_LUA.is_file():
            _atomic_write(HYPR_DIR / "hyprland.lua.autogenerated.bak", text)
            _atomic_write(target, SHIPPED_HYPRLAND_LUA.read_text(encoding="utf-8"))
            return
    _atomic_write(target, text.rstrip() + "\n\n" + HYDE_LOADER)


def _hypr_reload() -> None:
    _run(["hyprctl", "reload"], timeout=5)


def accent_of(cfg: dict) -> str:
    accent = (cfg.get("accent") or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
        return accent
    return THEMES.get(cfg.get("theme", "blackwhite"), THEMES["blackwhite"])["accent"]


def _hex_rgba(color: str, alpha: str = "cc") -> str:
    return "rgba(" + color.lstrip("#") + alpha + ")"


def _ensure_kitty_theme(cfg: dict, theme: dict) -> None:
    KITTY_DIR.mkdir(parents=True, exist_ok=True)
    extra = KITTY_DIR / "magziro-theme.conf"
    _atomic_write(extra, "\n".join([
        "# Создано MagziroCustomer — тема Kitty",
        f"font_family {cfg['font_family']}",
        f"font_size {float(cfg['font_size'])}",
        f"background {theme['kitty_bg']}",
        f"foreground {theme['fg']}",
        f"cursor {theme['fg']}",
        f"selection_background {theme['fg']}",
        f"selection_foreground {theme['kitty_bg']}",
        "",
    ]))
    conf = KITTY_DIR / "kitty.conf"
    try:
        text = conf.read_text(encoding="utf-8")
    except FileNotFoundError:
        text = ""
    if "include magziro-theme.conf" not in text:
        text = text.rstrip() + "\n\n# Тема Linux Magziro (управляется MagziroCustomer)\ninclude magziro-theme.conf\n"
        _atomic_write(conf, text)
    # Шрифт для GTK-приложений (если доступен gsettings)
    if shutil.which("gsettings"):
        _run(["gsettings", "set", "org.gnome.desktop.interface", "font-name",
              f"{cfg['font_family']} {int(cfg['font_size'])}"], timeout=8)


def apply(cfg: dict) -> None:
    """Сохраняет настройки и применяет их к Hyprland, Waybar/HyDE и Kitty."""
    save(cfg)
    theme = THEMES.get(cfg.get("theme", "blackwhite"), THEMES["blackwhite"])
    accent = accent_of(cfg)

    # Waybar/HyDE читают theme.json и перерисовываются сами (watchChanges)
    qs = dict(theme)
    qs["accent"] = accent
    qs["panelRadius"] = int(cfg["panel_radius"])
    qs["panelOpacity"] = float(cfg.get("panel_opacity", 0.8))
    _atomic_write(THEME_JSON, json.dumps(qs, indent=2))

    anim = "true" if cfg["animations"] else "false"
    conf = f"""-- Создано MagziroCustomer. Не редактируйте вручную — изменения будут перезаписаны.
hl.config({{
    general = {{
        gaps_in = {int(cfg['gaps_in'])},
        gaps_out = {int(cfg['gaps_out'])},
        border_size = {int(cfg['border_size'])},
        col = {{
            active_border = "{_hex_rgba(accent)}",
            inactive_border = "rgba(333333aa)",
        }},
    }},
    decoration = {{
        rounding = {int(cfg['rounding'])},
        active_opacity = 1.0,
        inactive_opacity = {float(cfg['opacity']):.2f},
        shadow = {{
            enabled = true,
            range = 12,
            render_power = 3,
            color = "rgba(00000066)",
        }},
        blur = {{
            enabled = true,
            size = 6,
            passes = 2,
        }},
    }},
    animations = {{
        enabled = {anim},
    }},
}})
"""
    _atomic_write(HYPR_DIR / "magziro-appearance.lua", conf)
    (HYPR_DIR / "magziro-appearance.conf").unlink(missing_ok=True)
    _ensure_hyde_source()
    _ensure_kitty_theme(cfg, theme)
    _hypr_reload()


def export_theme(path: Path, cfg: dict) -> None:
    data = {
        "magziro_theme": 1,
        "appearance": cfg,
        "theme_colors": THEMES.get(cfg.get("theme", "blackwhite"), THEMES["blackwhite"]),
    }
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def import_theme(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    cfg = load()
    if isinstance(data.get("appearance"), dict):
        cfg.update(data["appearance"])
    else:
        cfg.update({k: data[k] for k in DEFAULTS if k in data})
    apply(cfg)
    return cfg


# ---------------------------------------------------------------- обои
def list_wallpapers() -> list[tuple[Path, bool]]:
    """Возвращает [(путь, пользовательские?)]."""
    out: list[tuple[Path, bool]] = []
    for d, user in ((BUILTIN_WALLS, False), (USER_WALLS, True)):
        if d.is_dir():
            for p in sorted(d.iterdir()):
                if p.suffix.lower() in IMAGE_EXT and p.is_file():
                    out.append((p, user))
    return out


def set_wallpaper(path: Path) -> None:
    _atomic_write(WALLPAPER_FILE, str(path) + "\n")
    # swww масштабирует под каждый монитор (crop)
    _run(["swww", "img", str(path), "--resize", "crop", "--transition-type", "fade"], timeout=15)


def add_wallpaper(src: Path) -> Path:
    if src.suffix.lower() not in IMAGE_EXT:
        raise ValueError("Поддерживаются PNG, JPG, JPEG и WEBP")
    USER_WALLS.mkdir(parents=True, exist_ok=True)
    dst = USER_WALLS / src.name
    n = 1
    while dst.exists():
        dst = USER_WALLS / f"{src.stem}-{n}{src.suffix}"
        n += 1
    shutil.copy2(src, dst)
    return dst


def download_wallpaper(url: str) -> Path:
    """Fetch a public HTTPS raster image and keep it in persistent user storage."""
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Для обоев нужна полная HTTPS-ссылка.")

    request = urllib.request.Request(
        url.strip(), headers={"User-Agent": "Magziro-Wallpaper/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        final_url = urllib.parse.urlparse(response.geturl())
        if final_url.scheme != "https":
            raise ValueError("Ссылка перенаправляет на небезопасное HTTP-соединение.")
        data = response.read(25 * 1024 * 1024 + 1)

    if len(data) > 25 * 1024 * 1024:
        raise ValueError("Изображение больше 25 МБ.")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        suffix = ".png"
    elif data.startswith(b"\xff\xd8\xff"):
        suffix = ".jpg"
    elif len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        suffix = ".webp"
    else:
        raise ValueError("Ссылка должна вести на PNG, JPEG или WebP.")

    USER_WALLS.mkdir(parents=True, exist_ok=True)
    name = Path(final_url.path).stem or "wallpaper"
    name = re.sub(r"[^\w.-]+", "-", name, flags=re.UNICODE).strip(".-_")[:60] or "wallpaper"
    dst = USER_WALLS / f"{name}{suffix}"
    if dst.exists():
        base = f"{name}-{int(time.time())}"
        dst = USER_WALLS / f"{base}{suffix}"
        index = 1
        while dst.exists():
            dst = USER_WALLS / f"{base}-{index}{suffix}"
            index += 1
    _atomic_write_bytes(dst, data)
    return dst


def delete_wallpaper(path: Path) -> None:
    if USER_WALLS in path.parents:
        path.unlink(missing_ok=True)
        try:
            if WALLPAPER_FILE.read_text().strip() == str(path):
                WALLPAPER_FILE.unlink()
        except FileNotFoundError:
            pass
    else:
        raise PermissionError("Встроенные обои удалить нельзя")


# ---------------------------------------------------------------- мониторы
def _fmt_hz(hz: float) -> str:
    return f"{float(hz):.2f}".rstrip("0").rstrip(".")


def monitors() -> list[dict]:
    """Текущие мониторы Hyprland с доступными режимами."""
    out = _read(["hyprctl", "monitors", "-j"])
    try:
        raw = json.loads(out)
    except (json.JSONDecodeError, TypeError):
        return []
    result = []
    for m in raw:
        modes = []
        for text in m.get("availableModes", []) or []:
            match = MODE_RE.match(str(text))
            if match:
                modes.append({
                    "width": int(match.group(1)),
                    "height": int(match.group(2)),
                    "hz": float(match.group(3)),
                    "label": f"{match.group(1)}x{match.group(2)} @ {_fmt_hz(match.group(3))} Гц",
                })
        result.append({
            "name": m.get("name", "?"),
            "description": m.get("description", ""),
            "width": int(m.get("width", 0)),
            "height": int(m.get("height", 0)),
            "x": int(m.get("x", 0)),
            "y": int(m.get("y", 0)),
            "scale": float(m.get("scale", 1.0)),
            "transform": int(m.get("transform", 0)),
            "refresh": float(m.get("refreshRate", 60.0)),
            "focused": bool(m.get("focused", False)),
            "modes": modes,
        })
    return result


def apply_monitor(name: str, width: int, height: int, hz: float, x: int, y: int,
                  scale: float, transform: int) -> tuple[bool, str]:
    safe_name = name.replace("\\", "\\\\").replace('"', '\\"')
    expr = (f'hl.monitor({{ output = "{safe_name}", '
            f'mode = "{width}x{height}@{_fmt_hz(hz)}", position = "{x}x{y}", '
            f'scale = {scale}, transform = {transform} }})')
    rc, out, err = _run(["hyprctl", "eval", expr], timeout=15)
    ok = rc == 0 and "error" not in out.lower()
    if ok:
        return True, (out + err).strip()
    # Старые сборки без hyprctl eval.
    cmd = ["hyprctl", "keyword", "monitor",
           f"{name},{width}x{height}@{_fmt_hz(hz)},{x}x{y},{scale},{transform}"]
    rc, out2, err2 = _run(cmd, timeout=15)
    ok = rc == 0 and "invalid" not in out2.lower()
    return ok, (out + out2 + err + err2).strip()


def save_monitor(name: str, width: int, height: int, hz: float, x: int, y: int,
                 scale: float, transform: int) -> None:
    line = (f'hl.monitor({{ output = "{name}", mode = "{width}x{height}@{_fmt_hz(hz)}", '
            f'position = "{x}x{y}", scale = {scale}, transform = {transform} }})')
    try:
        lines = MONITORS_LUA.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        lines = ["-- Создано MagziroCustomer — раскладка мониторов (Lua)", ""]
    replaced = False
    for i, old in enumerate(lines):
        if re.search(rf'output\s*=\s*"{re.escape(name)}"', old):
            lines[i] = line
            replaced = True
            break
    if not replaced:
        lines.append(line)
    _atomic_write(MONITORS_LUA, "\n".join(lines).rstrip() + "\n")


def apply_layout(mons: list[dict]) -> list[str]:
    """Применяет позиции с перетаскивания, сохраняя текущий режим каждого монитора."""
    errors = []
    if mons:
        min_x = min(m["x"] for m in mons)
        min_y = min(m["y"] for m in mons)
        for m in mons:
            m["x"] = int(m["x"] - min_x)
            m["y"] = int(m["y"] - min_y)
    for m in mons:
        ok, msg = apply_monitor(m["name"], m["width"], m["height"], m["refresh"],
                                m["x"], m["y"], m["scale"], m["transform"])
        if not ok:
            errors.append(f"{m['name']}: {msg}")
            continue
        save_monitor(m["name"], m["width"], m["height"], m["refresh"],
                     m["x"], m["y"], m["scale"], m["transform"])
    return errors


# ---------------------------------------------------------------- железо
def system_info() -> dict:
    info: dict[str, str] = {}
    try:
        info["version"] = Path("/etc/magziro-release").read_text().strip()
    except FileNotFoundError:
        info["version"] = "Linux Magziro"
    info["kernel"] = os.uname().release
    cpu = ""
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    info["cpu"] = cpu or "—"
    gpus = [l.split(": ", 1)[-1] for l in _read(["lspci"]).splitlines()
            if any(k in l for k in ("VGA", "3D controller", "Display controller"))]
    info["gpu"] = "; ".join(gpus) or "—"
    mem = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0])
        total = mem["MemTotal"] / 1048576
        used = (mem["MemTotal"] - mem["MemAvailable"]) / 1048576
        info["ram"] = f"{used:.1f} / {total:.1f} GiB"
        info["ram_pct"] = str(int(used / total * 100))
    except (OSError, KeyError, ValueError):
        info["ram"] = "—"
        info["ram_pct"] = "0"
    return info


def check_updates() -> str:
    """Список доступных обновлений (checkupdates из pacman-contrib)."""
    out = _read(["checkupdates"], timeout=60).strip()
    return out if out else ""


# ---------------------------------------------------------------- пакеты
def search_packages(query: str) -> list[dict]:
    """Поиск в официальных репозиториях Arch и в AUR."""
    q = query.strip()
    if not q:
        return []
    results: list[dict] = []

    out = _read(["pacman", "-Ss", "--", q], timeout=25)
    lines = out.splitlines()
    i = 0
    while i < len(lines):
        head = lines[i]
        if head and not head.startswith(" ") and "/" in head:
            parts = head.split()
            try:
                repo, name = parts[0].split("/", 1)
            except ValueError:
                i += 1
                continue
            version = parts[1] if len(parts) > 1 else ""
            desc = lines[i + 1].strip() if i + 1 < len(lines) and lines[i + 1].startswith(" ") else ""
            results.append({"name": name, "version": version, "repo": repo,
                            "desc": desc, "source": "repo"})
            i += 2
        else:
            i += 1

    try:
        url = "https://aur.archlinux.org/rpc/v5/search/" + urllib.parse.quote(q)
        with urllib.request.urlopen(url, timeout=15) as resp:
            data = json.load(resp)
        for item in data.get("results", [])[:40]:
            results.append({
                "name": item.get("Name", ""),
                "version": item.get("Version", ""),
                "repo": "AUR",
                "desc": item.get("Description") or "",
                "source": "aur",
            })
    except Exception:
        pass

    seen = set()
    unique = []
    for r in results:
        key = (r["name"], r["source"])
        if r["name"] and key not in seen:
            seen.add(key)
            unique.append(r)
    return unique[:150]


def package_installed(pkg: str) -> bool:
    return _run(["pacman", "-Qq", pkg], timeout=8)[0] == 0


def installed_set() -> set[str]:
    out = _read(["pacman", "-Qq"], timeout=20)
    return set(out.splitlines())


def aur_helper() -> str | None:
    for helper in ("yay", "paru"):
        if shutil.which(helper):
            return helper
    return None


def install_in_terminal(pkg: str, source: str) -> str:
    if source == "aur":
        helper = aur_helper()
        if not helper:
            run_in_terminal(
                'printf "AUR-помощник ещё не установлен.\\n'
                'Он ставится автоматически при первой загрузке (magziro-firstboot).\\n'
                'Пока можно установить из официальных репозиториев.\\n"')
            return ""
        cmd = f"sudo {helper} -S --needed {shlex.quote(pkg)}"
    else:
        cmd = f"sudo pacman -S --needed {shlex.quote(pkg)}"
    run_in_terminal(cmd)
    return cmd


def gaming_status() -> list[tuple[str, str, bool]]:
    return [(pkg, label, package_installed(pkg)) for pkg, label in GAMING_PACKAGES]


# ---------------------------------------------------------------- оптимизация
def optimize_profile() -> str:
    try:
        for line in OPTIMIZE_CONF.read_text(encoding="utf-8").splitlines():
            if line.startswith("PROFILE="):
                p = line.split("=", 1)[1].strip()
                if p in ("gaming", "balanced", "powersave"):
                    return p
    except (FileNotFoundError, OSError):
        pass
    return "balanced"


def apply_optimize(profile: str) -> None:
    run_in_terminal(f"sudo magziro-optimize {shlex.quote(profile)}")


# ---------------------------------------------------------------- резервные копии
def create_backup(kinds: list[str]) -> None:
    flags = " ".join(f"--{k}" for k in kinds) or "--all"
    run_in_terminal(f"magziro-backup create {flags}")


def restore_backup(path: Path) -> None:
    run_in_terminal(f"magziro-backup restore {shlex.quote(str(path))}")


def restore_apps() -> None:
    run_in_terminal("magziro-backup restore-apps")


def list_backups() -> list[Path]:
    try:
        return sorted((p for p in BACKUP_DIR.glob("magziro-backup-*.tar.zst") if p.is_file()),
                      key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return []


def open_backup_dir() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    _run(["xdg-open", str(BACKUP_DIR)], timeout=10)


def install_hyde() -> None:
    """Install the official HyDE dotfiles non-interactively (needs network)."""
    run_in_terminal(
        'sudo rm -f /var/lib/magziro/hyde-done /var/lib/magziro/hyde-started; '
        'sudo /usr/local/bin/magziro-hyde; '
        'echo; echo "HyDE готов. Перезайдите в систему."; '
        'read -n1 -r -p "Нажмите Enter..." _')
