#!/usr/bin/env bash
# Linux Magziro — сборщик установочного ISO.
# Запуск на Arch Linux или CachyOS:
#   chmod +x build.sh
#   ./build.sh
#
# Повторный запуск безопасен: рабочие каталоги пересоздаются, кэш пакетов сохраняется.
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$ROOT/work"
OUT="$ROOT/output"
LOGDIR="$ROOT/logs"
PROFILE="$WORK/profile"
ISO_NAME="magziro-linux-gpl-x64-x86.iso"
LOG="$LOGDIR/build-$(date +%Y%m%d-%H%M%S).log"

mkdir -p "$LOGDIR" "$OUT"
exec > >(tee -a "$LOG") 2>&1

c_red=$'\e[31m'; c_grn=$'\e[32m'; c_ylw=$'\e[33m'; c_off=$'\e[0m'
info() { printf '%s[magziro]%s %s\n' "$c_grn" "$c_off" "$*"; }
warn() { printf '%s[magziro]%s %s\n' "$c_ylw" "$c_off" "$*"; }
die()  { printf '%s[magziro] ОШИБКА:%s %s\n' "$c_red" "$c_off" "$*" >&2; exit 1; }
trap 'die "сбой на строке $LINENO (команда: $BASH_COMMAND). Лог: $LOG"' ERR

# ---------- 1. Хост-система ----------
check_host() {
    info "Проверка операционной системы сборщика"
    [[ -r /etc/os-release ]] || die "нет /etc/os-release"
    # shellcheck disable=SC1091
    . /etc/os-release
    case "${ID:-}:${ID_LIKE:-}" in
        arch:*|cachyos:*|*:*arch*) info "Хост: ${PRETTY_NAME:-$ID}" ;;
        *) die "поддерживаются только Arch Linux и CachyOS (найдено: ${PRETTY_NAME:-unknown})" ;;
    esac
    # ---------- 2. Архитектура ----------
    [[ "$(uname -m)" == "x86_64" ]] || die "нужна архитектура x86_64, найдено $(uname -m)"
    command -v pacman >/dev/null || die "pacman не найден"
}

# ---------- 3-4. Зависимости ----------
HOST_DEPS=(archiso base-devel git rust python squashfs-tools grub libisoburn mtools dosfstools arch-install-scripts)

check_deps() {
    info "Проверка зависимостей сборки"
    local missing=()
    for p in "${HOST_DEPS[@]}"; do
        pacman -Qq "$p" >/dev/null 2>&1 || missing+=("$p")
    done
    if ((${#missing[@]})); then
        warn "Не хватает пакетов: ${missing[*]}"
        local ans="y"
        if [[ -t 0 && "${MAGZIRO_ASSUME_YES:-0}" != "1" ]]; then
            read -r -p "Установить их через sudo pacman? [y/N] " ans
        fi
        [[ "$ans" =~ ^[YyДд]$ ]] || die "без зависимостей сборка невозможна"
        sudo pacman -S --needed --noconfirm "${missing[@]}"
    fi
    command -v cargo >/dev/null || die "cargo не найден (установите пакет rust)"
    [[ $EUID -eq 0 ]] || command -v sudo >/dev/null || die "нужен root или sudo (mkarchiso требует root)"
}

# ---------- 5. Профиль archiso ----------
prepare_profile() {
    info "Подготовка профиля archiso (база: releng)"
    sudo rm -rf "$WORK"
    mkdir -p "$WORK"
    cp -r /usr/share/archiso/configs/releng "$PROFILE"

    # squashfs: zstd вместо xz. На новых xz/mksquashfs комбинация xz+bcj
    # падает с "xz uncompress failed" при сборке, zstd стабильнее и быстрее.
    sed -i "s|^airootfs_image_tool_options=.*|airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '15' '-b' '1M')|" \
        "$PROFILE/profiledef.sh"

    # Пакеты: releng + магзиро
    cat "$ROOT/packages/iso.txt" >> "$PROFILE/packages.x86_64"
    sort -u -o "$PROFILE/packages.x86_64" "$PROFILE/packages.x86_64"

    # Переименование образа
    sed -i \
        -e 's/^iso_name=.*/iso_name="magziro-linux-gpl-x64-x86"/' \
        -e 's/^iso_label=.*/iso_label="MAGZIRO_$(date +%Y%m)"/' \
        -e 's/^iso_publisher=.*/iso_publisher="Linux Magziro"/' \
        -e 's/^iso_application=.*/iso_application="Linux Magziro Installer"/' \
        -e 's/^install_dir=.*/install_dir="magziro"/' \
        "$PROFILE/profiledef.sh"

    # UEFI грузится через GRUB (наша тема). BIOS: archiso не поддерживает GRUB для BIOS,
    # поэтому для legacy-BIOS остаётся syslinux с фирменными названиями.
    local grub_mode=""
    for m in uefi.grub uefi-x64.grub.esp; do
        grep -qF "$m" /usr/bin/mkarchiso && { grub_mode="$m"; break; }
    done
    if [[ "$grub_mode" == "uefi.grub" ]]; then
        local new_bootmodes="bootmodes=('bios.syslinux' 'uefi.grub')"
    elif [[ "$grub_mode" == "uefi-x64.grub.esp" ]]; then
        local new_bootmodes="bootmodes=('bios.syslinux.mbr' 'bios.syslinux.eltorito' 'uefi-x64.grub.esp' 'uefi-x64.grub.eltorito')"
    else
        die "эта версия archiso не поддерживает загрузку через GRUB; обновите пакет archiso"
    fi
    # Заменяем ВЕСЬ многострочный блок bootmodes, иначе остаётся хвост старого массива.
    PROFILE_FILE="$PROFILE/profiledef.sh" NEW_BOOTMODES="$new_bootmodes" python3 - <<'PYBOOTMODES'
import os, re
from pathlib import Path
path = Path(os.environ["PROFILE_FILE"])
text = path.read_text(encoding="utf-8")
new = os.environ["NEW_BOOTMODES"]
text, n = re.subn(r"(?ms)^bootmodes=.*?\)\s*$", new + "\n", text, count=1)
if not n:
    raise SystemExit("не найден блок bootmodes в profiledef.sh")
path.write_text(text, encoding="utf-8")
PYBOOTMODES
    grep -n '^bootmodes' "$PROFILE/profiledef.sh"
    sed -i 's/Arch Linux/Linux Magziro/g' "$PROFILE"/syslinux/*.cfg 2>/dev/null || true
    rm -rf "$PROFILE/efiboot"
}

# ---------- 7-8. Конфиги рабочего стола, установщик, Customer ----------
build_installer() {
    info "Сборка установщика (Rust)"
    (cd "$ROOT/installer" && cargo build --release --locked 2>/dev/null || cargo build --release)
    install -Dm755 "$ROOT/installer/target/release/magziro-installer" \
        "$PROFILE/airootfs/usr/local/bin/magziro-installer"
}

# ---------- Нативные компоненты: ассемблер, C, C++ ----------
build_native() {
    info "Сборка нативных компонентов (asm / C / C++)"
    make -C "$ROOT/native" clean
    make -C "$ROOT/native"
    install -d "$PROFILE/airootfs/usr/share/magziro/bin" "$PROFILE/airootfs/usr/local/bin"
    make -C "$ROOT/native" install DESTDIR="$PROFILE/airootfs" PREFIX=/usr/share/magziro/bin
    make -C "$ROOT/native" install DESTDIR="$PROFILE/airootfs" PREFIX=/usr/local/bin
}

stage_airootfs() {
    info "Копирование файлов Magziro в airootfs"
    local A="$PROFILE/airootfs"

    # Данные для установщика: конфиги целевой системы
    install -d "$A/usr/share/magziro"
    cp -r "$ROOT/configs" "$A/usr/share/magziro/"
    cp -r "$ROOT/desktop" "$A/usr/share/magziro/"
    cp -r "$ROOT/branding" "$A/usr/share/magziro/"
    cp -r "$ROOT/packages" "$A/usr/share/magziro/"
    cp -r "$ROOT/boot/grub/themes" "$A/usr/share/magziro/grub-themes"
    # Каталог может быть пустым или отсутствовать (zip не хранит пустые папки) — не должно ронять сборку
    install -d "$A/usr/share/magziro/localization"
    [[ -d "$ROOT/installer/localization" ]] && cp -r "$ROOT/installer/localization/." "$A/usr/share/magziro/localization/"
    # Скрипты рабочего стола должны быть исполняемыми (zip/Windows теряют бит +x)
    chmod +x "$A"/usr/share/magziro/desktop/hyprland/scripts/*.sh
    chmod +x "$A"/usr/share/magziro/configs/system/magziro-optimize              "$A"/usr/share/magziro/configs/system/magziro-backup \
             "$A"/usr/share/magziro/configs/system/magziro-firstboot \
             "$A"/usr/share/magziro/configs/system/magziro-hyde \
             "$A"/usr/share/magziro/configs/system/magziro-customer
    # MagziroCustomer (Python)
    install -d "$A/usr/share/magziro/MagziroCustomer"
    cp -r "$ROOT/applications/MagziroCustomer/." "$A/usr/share/magziro/MagziroCustomer/"
    # Кэш Python не нужен в образе
    find "$A/usr/share/magziro/MagziroCustomer" -name __pycache__ -prune -exec rm -rf {} +

    # Скрипты запуска установщика на tty1
    install -Dm755 "$ROOT/scripts/magziro-start" "$A/usr/local/bin/magziro-start"
    install -Dm755 "$ROOT/scripts/magziro-splash" "$A/usr/local/bin/magziro-splash"
    install -Dm644 "$ROOT/configs/issue" "$A/etc/issue"

    # Установщик стартует автоматически на tty1 вместо shell
    install -d "$A/etc/systemd/system/getty@tty1.service.d"
    cat > "$A/etc/systemd/system/getty@tty1.service.d/autologin.conf" <<'EOF'
[Service]
ExecStart=
ExecStart=-/usr/bin/agetty --autologin root --noclear %I $TERM
EOF
    cat > "$A/root/.zlogin" <<'EOF'
if [[ "$(tty)" == /dev/tty1 ]]; then
    exec /usr/local/bin/magziro-start
fi
EOF

    # Права на скрипты в profiledef.sh
    sed -i '/^file_permissions=(/a\  ["/usr/local/bin/magziro-installer"]="0:0:755"\n  ["/usr/local/bin/magziro-start"]="0:0:755"\n  ["/usr/local/bin/magziro-splash"]="0:0:755"' \
        "$PROFILE/profiledef.sh"
}

# ---------- 10. GRUB ----------
setup_grub() {
    info "Настройка GRUB (тема Magziro)"
    install -d "$PROFILE/grub"
    cp "$ROOT/boot/grub/grub.cfg" "$PROFILE/grub/grub.cfg"
    cp "$ROOT/boot/grub/loopback.cfg" "$PROFILE/grub/loopback.cfg"
    cp -r "$ROOT/boot/grub/themes" "$PROFILE/grub/themes"
}

# ---------- 11-13. ISO ----------
make_iso() {
    info "Создание ISO (mkarchiso)"
    sudo mkarchiso -v -w "$WORK/tmp" -o "$OUT" "$PROFILE"
    local built
    built="$(ls -t "$OUT"/magziro-linux-gpl-x64-x86-*.iso 2>/dev/null | head -n1 || true)"
    [[ -n "$built" && -s "$built" ]] || die "ISO не создан"
    if [[ "$built" != "$OUT/$ISO_NAME" ]]; then
        mv -f "$built" "$OUT/$ISO_NAME"
    fi
    [[ -s "$OUT/$ISO_NAME" ]] || die "итоговый ISO отсутствует"
    (cd "$OUT" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256")
    info "Готово: $OUT/$ISO_NAME ($(du -h "$OUT/$ISO_NAME" | cut -f1))"
    warn "Сборка завершена, но загрузку и установку нужно проверить в VM: scripts/test-vm.sh"
}

main() {
    info "Linux Magziro build — лог: $LOG"
    check_host
    check_deps
    prepare_profile
    build_installer
    build_native
    stage_airootfs
    setup_grub
    make_iso
}
main "$@"
