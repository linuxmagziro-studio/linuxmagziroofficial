# Linux Magziro

An Arch Linux-based distribution featuring Hyprland + Quickshell, Waybar as an additional panel, a custom TUI installer (Rust), the MagziroCustomer application (Python/Qt), a GRUB theme, and Kitty + Fish.

## Project Languages

| Language | Location | Purpose |
|---|---|---|
| Rust | `installer/` | TUI installer |
| Python | `applications/MagziroCustomer/` | Settings application (Qt) |
| QML | `desktop/quickshell/shell.qml` | Desktop panel and shell |
| C | `native/c/magziro-hwprobe.c` | UEFI/BIOS, RAM, and disks (for diagnostics and logging) |
| C++ | `native/cpp/magziro-sysstat.cpp` | CPU/RAM/temperature in JSON for the Quickshell panel |
| Assembly | `native/asm/magziro-cpuid.S` | CPU vendor and model via CPUID, without libc |

Native utilities are built via `make -C native`; `build.sh` runs this automatically and places them into `/usr/local/bin` on both the live system and the installed OS.

## Building

On Arch Linux or CachyOS (requires root/sudo and an internet connection):

```bash
chmod +x build.sh
./build.sh
```

Output: `output/magziro-linux-gpl-x64-x86.iso`. Logs: `logs/`. Re-running the build is safe. Test in QEMU: `scripts/test-vm.sh`.

## Keyboard Shortcuts

| Keys | Action |
|---|---|
| Win (press and release) | Application menu |
| Win+1 … Win+6 | Switch workspace; Win+Shift+number — move window |
| Win+C | Close window |
| Win+Z | Open theme and wallpaper settings |
| Win+V | Clipboard history (search, ↑/↓, Enter or click to paste, right-click to delete) |
| Ctrl+C / Ctrl+V | Copy / paste (in Kitty, Ctrl+C without selection = interrupt; Ctrl+Shift+C/V also work) |
| Win+Space | Application menu |
| Win+Shift+Space | Toggle floating / tiled window (previously Win+V) |
| Win+Enter or Win+T | Kitty (terminal) |
| Win+E / B | File manager / browser |
| Win+Q / F | Close window / fullscreen |
| Win+N / S | Notifications / quick settings |
| PrintScreen | Area screenshot; Shift — full screen; Ctrl — to clipboard; Win+PrintScreen — screen recording |
| Win+G | Steam |
| Win+O | opencode (in terminal) |
| Win+I | Gaming / optimization |
| Win+A | Magziro Store (search and install from Arch + AUR) |
| Win+D | Display settings |
| Win+Shift+M | Task manager (Mission Center) |
| Win+Shift+D | nwg-displays (drag-and-drop monitor arrangement) |

The `~/.config/hypr/hyprland.lua` file belongs to the user, so keybindings can be customized. HyDE is integrated automatically.

## MagziroCustomer Features

| Section | Description |
|---|---|
| Themes | 3 themes, save/load theme as JSON |
| Wallpapers | Built-in and custom wallpapers, download PNG/JPEG/WebP via HTTPS, `swww` |
| Appearance | Accent color, font, transparency, border radius, gaps, animations |
| Display | Portrait / landscape / inverted modes, resolution, refresh rate (Hz), scaling, drag-and-drop monitor layout, `wdisplays` |
| Gaming | Steam, Lutris, Wine, Proton, Gamescope, btop++, Mission Center, opencode, performance profiles |
| Store | Search packages in official repositories and AUR, install in terminal |
| Backup | Theme/wallpapers, configs, browser cookies and data, documents and files, entire `/home` |
| HyDE | Launch the official HyDE installer on demand |
| System | Hardware info, RAM, updates, launch `btop` and task manager |

## Gaming and Optimization

Pre-installed packages: `steam`, `lutris`, `wine`, `wine-mono`, `wine-gecko`, `telegram-desktop`, `waybar`, `winetricks`, `protontricks`, `gamescope`, `gamemode`, `mangohud`, `vkd3d`, `btop`, `mission-center`, `opencode`, `protonup-qt` (AUR), `nwg-displays`, `wdisplays`.

Performance profiles:

```bash
sudo magziro-optimize gaming     # maximum performance
sudo magziro-optimize balanced   # balanced (default)
sudo magziro-optimize powersave  # power saving
magziro-optimize status
```

The selected profile is applied immediately and on every boot (`magziro-optimize.service`). Zram (compressed swap in RAM) and `earlyoom` are enabled by default.

## Backups

```bash
magziro-backup create --theme --configs --browser --files
magziro-backup create --apps
magziro-backup create --all
magziro-backup restore ~/MagziroBackups/magziro-backup-XXXX.tar.zst
magziro-backup restore-apps
```

Backups are stored in `~/MagziroBackups` (`.tar.zst` format) and remain untouched during system updates or reinstallations that preserve `/home`. Cookies and active sessions are included in the Browser backup—do not share these archives with others.

## Data Persistence Across Reboots, Updates, and Reinstallations

| Data | Location | How It Is Preserved |
|---|---|---|
| Cookies, web data, and Firefox/Chromium profiles | `~/.mozilla`, `~/.config/chromium` | Stored on a separate `/home` partition; backed up via Backup → Browser |
| User files and configs | `/home/<user>` | Separate `magziro-home` partition (Btrfs subvolume `@home`) |
| MagziroCustomer settings | `~/.config/magziro/` | Atomic JSON writes, read by Hyprland and Quickshell |
| Monitor layout | `~/.config/hypr/monitors.lua` | Written by the Display section, read by Hyprland |
| Backups | `~/MagziroBackups/` | `tar.zst`: theme, wallpapers, configs, cookies, web data, browser, files |
| Application list | `~/.local/share/magziro/installed-packages.txt` | Created via Backup → Applications or `--all`; reinstalled from Arch/AUR via Restore apps |
| System and `/home` snapshots | `/.snapshots`, `/home/.snapshots` | Snapper, timers enabled (Btrfs only) |

The installer partitions the disk into `ESP`/`bios_boot`, `magziro-root`, and `magziro-home`. When reinstalling onto the same drive, select "Preserve existing /home": the partition table and `/home` remain untouched, and only `/` and `ESP` are formatted. The user is created with UID 1000 so file permissions match previous files (use the same username).

## Known Limitations

- The ISO and installation have only been tested in a VM by the source author: testing on your own hardware is mandatory.
- Legacy BIOS booting on the ISO uses `syslinux` (`archiso` does not support GRUB for BIOS); on the installed drive, GRUB is installed for both BIOS and UEFI.
- A dock is not implemented.
- Official Arch packages are installed during the OS installation phase. AUR packages (`yay`, `paru`, `ungoogled-chromium`, Spotify, ZapZap, ProtonUp-Qt) and Hermes Agent begin installing via the `magziro-firstboot` service after the login screen starts and require an internet connection. Log: `/var/log/magziro-firstboot.log`.
- Hyprland runs in a separate D-Bus session. Startup errors are logged to `~/.local/state/magziro-session.log`.
- The HyDE button launches the official upstream installer on demand; it may modify Hyprland, the display manager, and the bootloader. Back up your configs via Backup first.
- Legacy NVIDIA package names in the AUR (`nvidia-580xx-*`) need to be verified prior to release.
- Native components (asm/C/C++) have been compiled and run in a test environment, but have not yet been verified inside the ISO.
