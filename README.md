# Linux Magziro

Дистрибутив на базе Arch Linux: Hyprland + Quickshell, Waybar как дополнительная панель,
собственный TUI-установщик (Rust), приложение MagziroCustomer (Python/Qt), GRUB-тема, Kitty + Fish.

## Языки проекта

| Язык | Где | Что делает |
|---|---|---|
| Rust | `installer/` | TUI-установщик |
| Python | `applications/MagziroCustomer/` | приложение настройки (Qt) |
| QML | `desktop/quickshell/shell.qml` | панель и оболочка рабочего стола |
| C | `native/c/magziro-hwprobe.c` | UEFI/BIOS, RAM, диски (для диагностики и журнала) |
| C++ | `native/cpp/magziro-sysstat.cpp` | CPU/RAM/температура в JSON для панели Quickshell |
| Assembly | `native/asm/magziro-cpuid.S` | вендор и модель CPU через CPUID, без libc |

Нативные утилиты собираются `make -C native`; `build.sh` делает это сам и кладёт их в `/usr/local/bin` live-системы и установленной ОС.

## Сборка

На Arch Linux или CachyOS (нужны root/sudo и интернет):

```bash
chmod +x build.sh
./build.sh
```

Результат: `output/magziro-linux-gpl-x64-x86.iso`. Логи: `logs/`. Повторный запуск безопасен.
Проверка в QEMU: `scripts/test-vm.sh`.

## Горячие клавиши

| Клавиши | Действие |
|---|---|
| Win (нажать и отпустить) | меню приложений |
| Win+1 … Win+6 | переключить рабочий стол (Workspace); Win+Shift+цифра — перенести окно |
| Win+C | закрыть окно |
| Win+Z | открыть настройки тем и обоев |
| Win+V | история буфера обмена (поиск, ↑/↓, Enter или клик — вставить, ПКМ — удалить) |
| Ctrl+C / Ctrl+V | копировать / вставить (в kitty Ctrl+C без выделения = прерывание, Ctrl+Shift+C/V тоже работают) |
| Win+Space | меню приложений |
| Win+Shift+Space | окно плавающее / тайловое (раньше было Win+V) |
| Win+Enter или Win+T | Kitty (терминал) |
| Win+E / B | файлы / браузер |
| Win+Q / F | закрыть окно / полный экран |
| Win+N / S | уведомления / быстрые настройки |
| PrintScreen | скриншот области; Shift — весь экран; Ctrl — в буфер; Win+PrintScreen — запись видео |
| Win+G | Steam |
| Win+O | opencode (в терминале) |
| Win+I | Gaming / оптимизация |
| Win+A | Magziro Store (поиск и установка из Arch + AUR) |
| Win+D | настройки мониторов |
| Win+Shift+M | диспетчер задач (Mission Center) |
| Win+Shift+D | nwg-displays (перетаскивание мониторов) |

Файл `~/.config/hypr/hyprland.lua` принадлежит пользователю, бинды можно менять. HyDE подключается автоматически.

## Возможности MagziroCustomer

| Раздел | Что делает |
|---|---|
| Themes | 3 темы, сохранение/загрузка темы в JSON |
| Wallpapers | встроенные и свои обои, загрузка PNG/JPEG/WebP по HTTPS, swww |
| Appearance | цвет акцента, шрифт, прозрачность, скругления, отступы, анимации |
| Display | «книга» / «альбом» / перевёрнутые режимы, разрешение, Гц, масштаб, перетаскивание мониторов на схеме, wdisplays |
| Gaming | Steam, Lutris, Wine, Proton, Gamescope, btop++, Mission Center, opencode, профили производительности |
| Store | поиск пакетов в официальных репозиториях и AUR, установка в терминале |
| Backup | тема/обои, конфиги, куки и данные браузеров, документы и файлы, весь /home |
| HyDE | запуск официального установщика HyDE по запросу |
| System | железо, RAM, обновления, запуск btop и диспетчера задач |

## Игры и оптимизация

В систему включены: `steam`, `lutris`, `wine`, `wine-mono`, `wine-gecko`, `telegram-desktop`, `waybar`,
`winetricks`, `protontricks`, `gamescope`, `gamemode`, `mangohud`, `vkd3d`,
`btop`, `mission-center`, `opencode`, `protonup-qt` (AUR), `nwg-displays`, `wdisplays`.

Профили производительности:

```bash
sudo magziro-optimize gaming     # максимальная производительность
sudo magziro-optimize balanced   # сбалансированный (по умолчанию)
sudo magziro-optimize powersave  # экономия энергии
magziro-optimize status
```

Профиль применяется сразу и при каждой загрузке (`magziro-optimize.service`).
Zram (сжатый swap в RAM) и `earlyoom` включены по умолчанию.

## Резервные копии

```bash
magziro-backup create --theme --configs --browser --files
magziro-backup create --apps
magziro-backup create --all
magziro-backup restore ~/MagziroBackups/magziro-backup-XXXX.tar.zst
magziro-backup restore-apps
```

Копии лежат в `~/MagziroBackups` (формат `.tar.zst`) и не затрагиваются
обновлением или переустановкой с сохранением /home. Cookies и активные сессии
входят в Browser копию — не передавайте эти архивы другим людям.

## Что сохраняется между перезагрузками, обновлениями и переустановкой

| Данные | Где лежат | Как сохраняются |
|---|---|---|
| Cookies, веб-данные и профили Firefox/Chromium | `~/.mozilla`, `~/.config/chromium` | сохраняются в отдельном разделе `/home`; копируются через Backup → Browser |
| Файлы пользователя, конфиги | `/home/<user>` | отдельный раздел `magziro-home` (Btrfs-субтом `@home`) |
| Настройки MagziroCustomer | `~/.config/magziro/` | атомарная запись JSON, читается Hyprland и Quickshell |
| Раскладка мониторов | `~/.config/hypr/monitors.lua` | пишет раздел Display, читается Hyprland |
| Резервные копии | `~/MagziroBackups/` | tar.zst: тема, обои, конфиги, cookies, веб-данные, браузер, файлы |
| Список приложений | `~/.local/share/magziro/installed-packages.txt` | создаётся через Backup → Applications или `--all`; устанавливается из Arch/AUR через Restore apps |
| Снимки системы и /home | `/.snapshots`, `/home/.snapshots` | Snapper, таймеры включены (только Btrfs) |

Установщик делит диск на ESP/bios_boot, `magziro-root` и `magziro-home`.
При переустановке на тот же диск выберите «Сохранить существующий /home»: таблица разделов
и `/home` не затрагиваются, форматируются только `/` и ESP. Пользователь создаётся с UID 1000,
чтобы права на прежние файлы совпали (используйте то же имя пользователя).

## Известные ограничения

- ISO и установка не проверены в VM автором исходников: проверка на вашей машине обязательна.
- Legacy-BIOS при загрузке ISO идёт через syslinux (archiso не поддерживает GRUB для BIOS);
  на диск GRUB ставится и для BIOS, и для UEFI.
- Dock не реализован.
- Официальные Arch-пакеты устанавливаются во время установки системы. AUR-пакеты (yay, paru, ungoogled-chromium, Spotify, ZapZap, ProtonUp-Qt) и Hermes Agent начинают устанавливаться службой `magziro-firstboot` после запуска экрана входа и требуют интернет. Журнал: `/var/log/magziro-firstboot.log`.
- Hyprland запускается в отдельной D-Bus-сессии. Ошибки запуска записываются в `~/.local/state/magziro-session.log`.
- Кнопка HyDE запускает официальный upstream installer по запросу; он может менять Hyprland,
  оболочку входа и загрузчик. Сначала сохраните конфиги через Backup.
- Имена пакетов NVIDIA legacy в AUR (`nvidia-580xx-*`) нужно сверить перед релизом.
- Нативные компоненты (asm/C/C++) собраны и запущены в тестовой среде, но не проверены внутри ISO.
