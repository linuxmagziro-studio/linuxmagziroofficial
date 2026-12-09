#!/usr/bin/env python3
"""MagziroCustomer — центр управления Linux Magziro.

Разделы: темы, обои, оформление, мониторы (книга/альбом, перетаскивание, Гц),
игры и оптимизация, магазин приложений (Arch + AUR), резервные копии, система.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog,
    QFontComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton,
    QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

import settings

STYLE = """
QWidget { background: #0b0b0b; color: #f2f2f2; font-size: 14px; }
QListWidget#nav { background: #000; border: none; min-width: 170px; }
QListWidget#nav::item { padding: 12px 16px; border-radius: 10px; }
QListWidget#nav::item:selected { background: #fff; color: #000; }
QPushButton { background: #1d1d1d; border: 1px solid #333; border-radius: 10px; padding: 8px 16px; }
QPushButton:hover { background: #2a2a2a; }
QPushButton:disabled { color: #777; background: #151515; }
QSlider::groove:horizontal { height: 6px; background: #333; border-radius: 3px; }
QSlider::handle:horizontal { background: #fff; width: 16px; margin: -6px 0; border-radius: 8px; }
QProgressBar { border: 1px solid #333; border-radius: 8px; text-align: center; }
QProgressBar::chunk { background: #fff; border-radius: 8px; }
QPlainTextEdit, QListWidget, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QFontComboBox {
    border: 1px solid #222; border-radius: 10px; padding: 6px;
    background: #141414; color: #f2f2f2;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QFontComboBox { border-radius: 8px; }
"""

THEME_LABELS = {"dark": "Тёмная", "light": "Светлая", "blackwhite": "Чёрно-белая"}


def title(text: str) -> QLabel:
    label = QLabel(text)
    label.setStyleSheet("font-size: 22px; font-weight: bold;")
    return label


def hint(text: str) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(True)
    label.setStyleSheet("color: #8a8a96; font-size: 12px;")
    return label


class ThemesPage(QWidget):
    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        lay = QVBoxLayout(self)
        lay.addWidget(title("Themes"))
        self.list = QListWidget()
        for key, label in THEME_LABELS.items():
            it = QListWidgetItem(label)
            it.setData(Qt.ItemDataRole.UserRole, key)
            self.list.addItem(it)
            if key == cfg["theme"]:
                self.list.setCurrentItem(it)
        lay.addWidget(self.list)
        self.preview = QLabel()
        self.preview.setMinimumHeight(120)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.preview)
        row = QHBoxLayout()
        btn = QPushButton("Применить ко всему рабочему столу")
        btn.clicked.connect(self.apply)
        row.addWidget(btn)
        exp = QPushButton("Сохранить тему в файл…")
        exp.clicked.connect(self.export_theme)
        row.addWidget(exp)
        lay.addLayout(row)
        self.list.currentItemChanged.connect(self.update_preview)
        self.update_preview()

    def key(self) -> str:
        it = self.list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else self.cfg["theme"]

    def update_preview(self, *_):
        t = settings.THEMES[self.key()]
        bg = t["bg"]
        self.preview.setStyleSheet(
            f"background: {bg}; color: {t['fg']}; border: 2px solid {settings.accent_of(self.cfg)};"
            " border-radius: 14px; font-size: 16px;")
        self.preview.setText(f"Magziro — {THEME_LABELS[self.key()]} тема")

    def apply(self):
        self.cfg["theme"] = self.key()
        settings.apply(self.cfg)
        QMessageBox.information(self, "MagziroCustomer", "Тема применена и сохранена.")

    def export_theme(self):
        default = str(Path.home() / f"magziro-theme-{self.key()}.json")
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить тему", default, "Тема Magziro (*.json)")
        if not path:
            return
        self.cfg["theme"] = self.key()
        settings.export_theme(Path(path), self.cfg)
        QMessageBox.information(self, "MagziroCustomer", f"Тема сохранена:\n{path}")


class WallpapersPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(title("Wallpapers"))
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setIconSize(QSize(200, 120))
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setSpacing(10)
        lay.addWidget(self.list)
        download_row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("HTTPS-ссылка на PNG, JPEG или WebP")
        self.url.returnPressed.connect(self.download)
        download_row.addWidget(self.url, 1)
        self.download_btn = QPushButton("Скачать из интернета")
        self.download_btn.clicked.connect(self.download)
        download_row.addWidget(self.download_btn)
        lay.addLayout(download_row)
        self.download_status = QLabel()
        self.download_status.setWordWrap(True)
        lay.addWidget(self.download_status)
        self.download_worker = None
        row = QHBoxLayout()
        for text, fn in (("Установить", self.set_current), ("Добавить своё…", self.add),
                         ("Удалить", self.remove)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)
        self.refresh()

    def refresh(self):
        self.list.clear()
        for path, user in settings.list_wallpapers():
            pm = QPixmap(str(path))
            it = QListWidgetItem(QIcon(pm.scaled(200, 120, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                                 Qt.TransformationMode.SmoothTransformation)),
                                 path.stem + (" *" if user else ""))
            it.setData(Qt.ItemDataRole.UserRole, str(path))
            it.setData(Qt.ItemDataRole.UserRole + 1, user)
            self.list.addItem(it)

    def _cur(self):
        it = self.list.currentItem()
        return (Path(it.data(Qt.ItemDataRole.UserRole)), it.data(Qt.ItemDataRole.UserRole + 1)) if it else (None, False)

    def set_current(self):
        p, _ = self._cur()
        if p:
            settings.set_wallpaper(p)

    def add(self):
        f, _ = QFileDialog.getOpenFileName(self, "Выберите изображение", str(Path.home()),
                                           "Изображения (*.png *.jpg *.jpeg *.webp)")
        if f:
            try:
                settings.set_wallpaper(settings.add_wallpaper(Path(f)))
            except (ValueError, OSError) as e:
                QMessageBox.warning(self, "MagziroCustomer", str(e))
            self.refresh()

    def download(self):
        url = self.url.text().strip()
        if not url:
            return
        self.download_btn.setEnabled(False)
        self.download_status.setText("Загружаю изображение…")
        self.download_worker = WallpaperDownloadWorker(url)
        self.download_worker.downloaded.connect(self.download_done)
        self.download_worker.start()

    def download_done(self, path, error):
        self.download_btn.setEnabled(True)
        if error:
            self.download_status.setText("Не удалось скачать обои.")
            QMessageBox.warning(self, "HyDE Customization", error)
            return
        try:
            settings.set_wallpaper(Path(path))
        except OSError as e:
            QMessageBox.warning(self, "HyDE Customization", str(e))
            return
        self.url.clear()
        self.download_status.setText("Обои скачаны и применены. Они хранятся в домашнем каталоге.")
        self.refresh()

    def remove(self):
        p, user = self._cur()
        if not p:
            return
        if not user:
            QMessageBox.information(self, "MagziroCustomer", "Встроенные обои удалить нельзя.")
            return
        settings.delete_wallpaper(p)
        self.refresh()


class WallpaperDownloadWorker(QThread):
    downloaded = pyqtSignal(object, str)

    def __init__(self, url: str):
        super().__init__()
        self.url = url

    def run(self):
        try:
            path = settings.download_wallpaper(self.url)
        except Exception as e:
            self.downloaded.emit(None, str(e))
        else:
            self.downloaded.emit(str(path), "")


class AppearancePage(QWidget):
    def __init__(self, cfg: dict):
        super().__init__()
        self.cfg = cfg
        self.accent = settings.accent_of(cfg)
        lay = QVBoxLayout(self)
        lay.addWidget(title("Appearance"))
        form = QFormLayout()

        self.accent_btn = QPushButton(self.accent)
        self.accent_btn.clicked.connect(self.pick_accent)
        self._paint_accent()
        form.addRow("Цвет акцента", self.accent_btn)

        self.font = QFontComboBox()
        self.font.setCurrentFont(QFont(str(cfg["font_family"])))
        form.addRow("Шрифт", self.font)
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 32)
        self.font_size.setValue(int(cfg["font_size"]))
        form.addRow("Размер шрифта", self.font_size)

        self.opacity = self._slider(50, 100, int(cfg["opacity"] * 100))
        self.rounding = self._slider(0, 30, int(cfg["rounding"]))
        self.panel_radius = self._slider(0, 30, int(cfg["panel_radius"]))
        self.gaps_in = self._slider(0, 30, int(cfg["gaps_in"]))
        self.gaps_out = self._slider(0, 60, int(cfg["gaps_out"]))
        self.border = self._slider(0, 8, int(cfg["border_size"]))
        self.anim = QCheckBox("Анимации включены")
        self.anim.setChecked(bool(cfg["animations"]))
        form.addRow("Прозрачность окон", self.opacity)
        form.addRow("Скругление окон", self.rounding)
        form.addRow("Скругление панели", self.panel_radius)
        form.addRow("Отступ внутри окон", self.gaps_in)
        form.addRow("Отступ между окнами", self.gaps_out)
        form.addRow("Толщина рамки", self.border)
        form.addRow(self.anim)
        lay.addLayout(form)

        lay.addWidget(QLabel("Обои из интернета (HTTPS-ссылка на PNG/JPEG/WebP)"))
        wrow = QHBoxLayout()
        self.wall_url = QLineEdit()
        self.wall_url.setPlaceholderText("https://example.com/wallpaper.jpg")
        wrow.addWidget(self.wall_url, 1)
        self.wall_btn = QPushButton("Скачать и применить")
        self.wall_btn.clicked.connect(self.download_wallpaper)
        wrow.addWidget(self.wall_btn)
        lay.addLayout(wrow)

        lay.addWidget(QLabel("Своё предупреждение при входе (показывается уведомлением)"))
        self.warning = QPlainTextEdit()
        self.warning.setPlainText(settings.warning_text())
        self.warning.setMaximumHeight(80)
        lay.addWidget(self.warning)
        wsave = QPushButton("Сохранить предупреждение")
        wsave.clicked.connect(self.save_warning)
        lay.addWidget(wsave)

        row = QHBoxLayout()
        b = QPushButton("Применить")
        b.clicked.connect(self.apply)
        row.addWidget(b)
        exp = QPushButton("Сохранить тему…")
        exp.clicked.connect(self.export_theme)
        row.addWidget(exp)
        imp = QPushButton("Загрузить тему…")
        imp.clicked.connect(self.import_theme)
        row.addWidget(imp)
        lay.addLayout(row)
        lay.addStretch()

    @staticmethod
    def _slider(lo, hi, val):
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(lo, hi)
        s.setValue(val)
        return s

    def _paint_accent(self):
        self.accent_btn.setStyleSheet(
            f"background: {self.accent}; color: #000; font-weight: bold; border-radius: 8px;")

    def pick_accent(self):
        color = QColorDialog.getColor(QColor(self.accent), self, "Цвет акцента")
        if color.isValid():
            self.accent = color.name()
            self._paint_accent()

    def download_wallpaper(self):
        url = self.wall_url.text().strip()
        if not url:
            return
        self.wall_btn.setEnabled(False)
        self._wall_worker = WallpaperDownloadWorker(url)
        self._wall_worker.downloaded.connect(self._wall_done)
        self._wall_worker.start()

    def _wall_done(self, path, error):
        self.wall_btn.setEnabled(True)
        if error:
            QMessageBox.warning(self, "MagziroCustomer", error)
            return
        try:
            settings.set_wallpaper(Path(path))
        except OSError as e:
            QMessageBox.warning(self, "MagziroCustomer", str(e))
            return
        self.wall_url.clear()
        QMessageBox.information(self, "MagziroCustomer", "Обои скачаны и применены.")

    def save_warning(self):
        settings.set_warning(self.warning.toPlainText())
        QMessageBox.information(self, "MagziroCustomer", "Предупреждение сохранено.")

    def apply(self):
        self.cfg.update(
            accent=self.accent,
            font_family=self.font.currentFont().family(),
            font_size=self.font_size.value(),
            opacity=self.opacity.value() / 100,
            rounding=self.rounding.value(),
            panel_radius=self.panel_radius.value(),
            gaps_in=self.gaps_in.value(),
            gaps_out=self.gaps_out.value(),
            border_size=self.border.value(),
            animations=self.anim.isChecked(),
        )
        settings.apply(self.cfg)
        QMessageBox.information(self, "MagziroCustomer", "Оформление применено и сохранено.")

    def export_theme(self):
        default = str(Path.home() / "magziro-theme.json")
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить тему", default, "Тема Magziro (*.json)")
        if path:
            self.apply()
            settings.export_theme(Path(path), self.cfg)
            QMessageBox.information(self, "MagziroCustomer", f"Тема сохранена:\n{path}")

    def import_theme(self):
        path, _ = QFileDialog.getOpenFileName(self, "Загрузить тему", str(Path.home()),
                                              "Тема Magziro (*.json)")
        if not path:
            return
        try:
            cfg = settings.import_theme(Path(path))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "MagziroCustomer", f"Не удалось загрузить тему: {e}")
            return
        self.cfg.clear()
        self.cfg.update(cfg)
        QMessageBox.information(self, "MagziroCustomer",
                                "Тема загружена и применена. Перезапустите MagziroCustomer, "
                                "чтобы обновить все поля.")


class MonitorCanvas(QWidget):
    """Мини-схема мониторов с перетаскиванием мышью."""
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.mons: list[dict] = []
        self.drag: dict | None = None
        self.drag_offset = QPointF(0, 0)
        self.setMinimumHeight(220)
        self.setStyleSheet("background: #111111; border: 1px solid #333333; border-radius: 10px;")

    def set_monitors(self, mons: list[dict]) -> None:
        self.mons = mons
        self.update()

    def _bounds(self):
        if not self.mons:
            return 0, 0, 1, 1
        minx = min(m["x"] for m in self.mons)
        miny = min(m["y"] for m in self.mons)
        maxx = max(m["x"] + m["width"] for m in self.mons)
        maxy = max(m["y"] + m["height"] for m in self.mons)
        return minx, miny, max(1, maxx - minx), max(1, maxy - miny)

    def _map(self):
        minx, miny, w, h = self._bounds()
        scale = max(0.03, min((self.width() - 24) / w, (self.height() - 24) / h))
        ox = (self.width() - w * scale) / 2 - minx * scale
        oy = (self.height() - h * scale) / 2 - miny * scale
        return scale, ox, oy

    def _rect(self, m):
        scale, ox, oy = self._map()
        return QRectF(m["x"] * scale + ox, m["y"] * scale + oy,
                      max(8, m["width"] * scale), max(8, m["height"] * scale))

    def _hit(self, pos):
        for m in reversed(self.mons):
            if self._rect(m).contains(pos):
                return m
        return None

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#111111"))
        for m in self.mons:
            r = self._rect(m)
            active = bool(m.get("focused"))
            painter.setBrush(QColor("#7aa2f7" if active else "#2a2a2a"))
            painter.setPen(QPen(QColor("#ffffff"), 1.4))
            painter.drawRoundedRect(r, 8, 8)
            painter.setPen(QColor("#08101f" if active else "#dddddd"))
            font = QFont()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(r, Qt.AlignmentFlag.AlignCenter,
                             f"{m['name']}\n{m['width']}x{m['height']} @ "
                             f"{settings._fmt_hz(m['refresh'])} Гц")
        if not self.mons:
            painter.setPen(QColor("#777777"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                             "Мониторы не найдены (нужен запущенный Hyprland)")

    def mousePressEvent(self, event):
        m = self._hit(event.position())
        if m:
            self.drag = m
            self.drag_offset = event.position() - self._rect(m).topLeft()

    def mouseMoveEvent(self, event):
        if not self.drag:
            return
        scale, ox, oy = self._map()
        pos = event.position() - self.drag_offset
        self.drag["x"] = int((pos.x() - ox) / scale)
        self.drag["y"] = int((pos.y() - oy) / scale)
        self.update()

    def mouseReleaseEvent(self, _event):
        if self.drag:
            self.drag = None
            self.changed.emit()


class DisplayPage(QWidget):
    def __init__(self):
        super().__init__()
        self.mons: list[dict] = []
        lay = QVBoxLayout(self)
        lay.addWidget(title("Display / Мониторы"))
        lay.addWidget(hint("Перетащите мониторы мышью на схеме, выберите «книгу» или «альбом», "
                           "частоту (Гц) и разрешение. Позиции сохраняются в "
                           "~/.config/hypr/monitors.lua."))

        row = QHBoxLayout()
        self.monitor_combo = QComboBox()
        self.monitor_combo.currentIndexChanged.connect(self.load_monitor)
        row.addWidget(QLabel("Монитор"))
        row.addWidget(self.monitor_combo, 1)
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.refresh)
        row.addWidget(refresh)
        wd = QPushButton("wdisplays (drag)")
        wd.clicked.connect(lambda: subprocess.Popen(["wdisplays"]))
        row.addWidget(wd)
        lay.addLayout(row)

        self.canvas = MonitorCanvas()
        self.canvas.changed.connect(self.sync_position)
        lay.addWidget(self.canvas, 1)

        form = QFormLayout()
        self.rotation_combo = QComboBox()
        for label, value in settings.ROTATIONS:
            self.rotation_combo.addItem(label, value)
        form.addRow("Ориентация", self.rotation_combo)

        self.res_combo = QComboBox()
        self.res_combo.currentIndexChanged.connect(self.fill_hz)
        form.addRow("Разрешение (качество)", self.res_combo)

        self.hz_combo = QComboBox()
        form.addRow("Частота, Гц", self.hz_combo)

        self.scale = QDoubleSpinBox()
        self.scale.setRange(0.5, 3.0)
        self.scale.setSingleStep(0.25)
        self.scale.setValue(1.0)
        form.addRow("Масштаб", self.scale)

        pos_row = QHBoxLayout()
        self.x_spin = QSpinBox()
        self.x_spin.setRange(-20000, 20000)
        self.y_spin = QSpinBox()
        self.y_spin.setRange(-20000, 20000)
        pos_row.addWidget(QLabel("X"))
        pos_row.addWidget(self.x_spin)
        pos_row.addWidget(QLabel("Y"))
        pos_row.addWidget(self.y_spin)
        form.addRow("Позиция", pos_row)
        lay.addLayout(form)

        row2 = QHBoxLayout()
        apply_btn = QPushButton("Применить к монитору")
        apply_btn.clicked.connect(self.apply_monitor)
        row2.addWidget(apply_btn)
        layout_btn = QPushButton("Сохранить раскладку (drag)")
        layout_btn.clicked.connect(self.apply_layout)
        row2.addWidget(layout_btn)
        reset = QPushButton("Авто (preferred)")
        reset.clicked.connect(self.auto_monitor)
        row2.addWidget(reset)
        lay.addLayout(row2)

        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.refresh()

    def refresh(self):
        self.mons = settings.monitors()
        self.canvas.set_monitors(self.mons)
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        for m in self.mons:
            self.monitor_combo.addItem(m["name"])
        if self.mons:
            idx = next((i for i, m in enumerate(self.mons) if m.get("focused")), 0)
            self.monitor_combo.setCurrentIndex(idx)
        self.monitor_combo.blockSignals(False)
        self.load_monitor()
        self.status.setText("" if self.mons else "Hyprland не запущен или мониторы не найдены.")

    def current(self) -> dict | None:
        idx = self.monitor_combo.currentIndex()
        if 0 <= idx < len(self.mons):
            return self.mons[idx]
        return None

    def load_monitor(self, *_):
        m = self.current()
        if not m:
            return
        self.rotation_combo.blockSignals(True)
        self.rotation_combo.setCurrentIndex(max(0, next(
            (i for i, (_, v) in enumerate(settings.ROTATIONS) if v == m["transform"]), 0)))
        self.rotation_combo.blockSignals(False)

        self.scale.setValue(float(m["scale"]))
        self.x_spin.setValue(int(m["x"]))
        self.y_spin.setValue(int(m["y"]))

        self.res_combo.blockSignals(True)
        self.res_combo.clear()
        seen = set()
        for mode in m["modes"]:
            key = (mode["width"], mode["height"])
            if key not in seen:
                seen.add(key)
                self.res_combo.addItem(f"{mode['width']}x{mode['height']}", key)
        if not seen:
            self.res_combo.addItem(f"{m['width']}x{m['height']}", (m["width"], m["height"]))
        for i in range(self.res_combo.count()):
            if self.res_combo.itemData(i) == (m["width"], m["height"]):
                self.res_combo.setCurrentIndex(i)
                break
        self.res_combo.blockSignals(False)
        self.fill_hz()

    def fill_hz(self, *_):
        m = self.current()
        if not m:
            return
        res = self.res_combo.currentData()
        values = sorted({mode["hz"] for mode in m["modes"]
                         if res and (mode["width"], mode["height"]) == tuple(res)}, reverse=True)
        if not values:
            values = [m["refresh"]]
        self.hz_combo.clear()
        for hz in values:
            self.hz_combo.addItem(f"{settings._fmt_hz(hz)} Гц", float(hz))
        for i in range(self.hz_combo.count()):
            if abs(float(self.hz_combo.itemData(i)) - float(m["refresh"])) < 0.5:
                self.hz_combo.setCurrentIndex(i)
                break

    def _values(self):
        m = self.current()
        res = self.res_combo.currentData()
        hz = self.hz_combo.currentData()
        if not m or not res or hz is None:
            return None
        return (m, int(res[0]), int(res[1]), float(hz),
                self.x_spin.value(), self.y_spin.value(), float(self.scale.value()),
                int(self.rotation_combo.currentData()))

    def apply_monitor(self):
        values = self._values()
        if not values:
            self.status.setText("Сначала обновите список мониторов.")
            return
        name, w, h, hz, x, y, scale, transform = values
        ok, msg = settings.apply_monitor(name, w, h, hz, x, y, scale, transform)
        if ok:
            settings.save_monitor(name, w, h, hz, x, y, scale, transform)
            self.status.setText(f"Применено: {name} → {w}x{h} @ {settings._fmt_hz(hz)} Гц, "
                                f"позиция {x}x{y}, ориентация {transform}. Сохранено.")
            QTimer.singleShot(400, self.refresh)
        else:
            self.status.setText(f"Ошибка Hyprland: {msg}")

    def sync_position(self):
        m = self.current()
        if m:
            self.x_spin.setValue(int(m["x"]))
            self.y_spin.setValue(int(m["y"]))

    def apply_layout(self):
        positions = [(m["name"], int(m["x"]), int(m["y"])) for m in self.canvas.mons]
        for m in self.canvas.mons:
            self.status.setText(f"Применяю раскладку: {len(positions)} монитор(ов)…")
            break
        errors = settings.apply_layout([dict(m) for m in self.canvas.mons])
        if errors:
            self.status.setText("Ошибки: " + "; ".join(errors))
        else:
            self.status.setText("Раскладка мониторов применена и сохранена.")
            QTimer.singleShot(400, self.refresh)

    def auto_monitor(self):
        m = self.current()
        if not m:
            return
        rc, out, err = settings._run(["hyprctl", "keyword", "monitor",
                                      f"{m['name']},preferred,auto,auto"])
        self.status.setText("Автоматический режим включён." if rc == 0 else (out + err))
        QTimer.singleShot(400, self.refresh)


class GamingPage(QWidget):
    def __init__(self):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.addWidget(title("Gaming / Оптимизация"))
        self.profile = QLabel()
        self.lay.addWidget(self.profile)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.lay.addWidget(self.status)

        self.lay.addWidget(hint(
            "Steam, Lutris, Wine, Protontricks и Gamescope уже входят в систему. "
            "В Steam включите Proton в свойствах игры, а для оверлея используйте "
            "параметр запуска: mangohud %command%"))

        row = QHBoxLayout()
        for label, cmd in (("Steam", ["steam"]), ("Lutris", ["lutris"]),
                           ("btop++", None), ("Диспетчер задач", None),
                           ("opencode", None)):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd, n=label: self.launch(c, n))
            row.addWidget(b)
        self.lay.addLayout(row)

        self.lay.addWidget(hint("Профиль производительности (применяется сразу и при загрузке):"))
        prow = QHBoxLayout()
        for label, profile in (("Игровой", "gaming"), ("Сбалансированный", "balanced"),
                               ("Экономия энергии", "powersave")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, p=profile: self.optimize(p))
            prow.addWidget(b)
        self.lay.addLayout(prow)

        self.lay.addWidget(hint("Установка/восстановление игрового набора (терминал покажет прогресс):"))
        irow = QHBoxLayout()
        inst = QPushButton("Установить игровые пакеты")
        inst.clicked.connect(lambda: settings.run_in_terminal(
            "sudo pacman -S --needed steam lutris wine wine-mono wine-gecko winetricks "
            "protontricks gamescope gamemode lib32-gamemode mangohud lib32-mangohud "
            "btop mission-center"))
        irow.addWidget(inst)
        proton = QPushButton("ProtonUp-Qt (Proton-GE)")
        proton.clicked.connect(lambda: self.launch(None, "ProtonUp-Qt"))
        irow.addWidget(proton)
        self.lay.addLayout(irow)

        self.lay.addWidget(hint("Статус компонентов:"))
        self.tools = QLabel()
        self.tools.setWordWrap(True)
        self.tools.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lay.addWidget(self.tools)
        self.lay.addStretch()
        self.refresh()

    def refresh(self):
        self.profile.setText(f"Текущий профиль: <b>{settings.optimize_profile()}</b>")
        lines = []
        for pkg, label, ok in settings.gaming_status():
            lines.append(f"{'✔' if ok else '✘'} {label} <span style='color:#8a8a96'>({pkg})</span>")
        self.tools.setText("<br>".join(lines))

    def launch(self, cmd, name):
        if name == "btop++":
            settings.run_in_terminal("btop")
            return
        if name == "Диспетчер задач":
            app = "missioncenter" if __import__("shutil").which("missioncenter") else "mission-center"
            self._popen([app], name)
            return
        if name == "opencode":
            settings.run_in_terminal("opencode")
            return
        if cmd:
            self._popen(cmd, name)

    def _popen(self, cmd, name):
        try:
            subprocess.Popen(cmd)
            self.status.setText(f"Запущено: {name}")
        except FileNotFoundError:
            self.status.setText(f"{name} не установлен. Нажмите «Установить игровые пакеты».")

    def optimize(self, profile):
        settings.apply_optimize(profile)
        self.status.setText(f"Запущено применение профиля «{profile}» в терминале.")
        QTimer.singleShot(1500, self.refresh)


class SearchWorker(QThread):
    done = pyqtSignal(list)

    def __init__(self, query: str):
        super().__init__()
        self.query = query

    def run(self):
        self.done.emit(settings.search_packages(self.query))


class StorePage(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        lay = QVBoxLayout(self)
        lay.addWidget(title("Magziro Store"))
        lay.addWidget(hint("Поиск в официальных репозиториях Arch и в AUR. "
                           "Установка откроется в терминале, где можно ввести пароль."))
        row = QHBoxLayout()
        self.query = QLineEdit()
        self.query.setPlaceholderText("Например: steam, gimp, blender, obs…")
        self.query.returnPressed.connect(self.search)
        row.addWidget(self.query, 1)
        btn = QPushButton("Найти")
        btn.clicked.connect(self.search)
        self.search_btn = btn
        row.addWidget(btn)
        lay.addLayout(row)

        self.status = QLabel()
        lay.addWidget(self.status)
        self.results = QListWidget()
        lay.addWidget(self.results, 1)
        row2 = QHBoxLayout()
        inst = QPushButton("Установить выбранное")
        inst.clicked.connect(self.install)
        row2.addWidget(inst)
        clear = QPushButton("Очистить")
        clear.clicked.connect(self.results.clear)
        row2.addWidget(clear)
        lay.addLayout(row2)

    def search(self):
        q = self.query.text().strip()
        if not q or (self.worker and self.worker.isRunning()):
            return
        self.status.setText("Поиск…")
        self.search_btn.setEnabled(False)
        self.worker = SearchWorker(q)
        self.worker.done.connect(self.show_results)
        self.worker.start()

    def show_results(self, results):
        self.search_btn.setEnabled(True)
        self.results.clear()
        installed = settings.installed_set()
        for r in results:
            mark = "✔ " if r["name"] in installed else "  "
            it = QListWidgetItem(f"{mark}{r['name']}  {r['version']}  [{r['repo']}]  {r['desc'][:110]}")
            it.setData(Qt.ItemDataRole.UserRole, r)
            self.results.addItem(it)
        self.status.setText(f"Найдено: {len(results)}. ✔ — уже установлено. "
                            "Выберите пакет и нажмите «Установить».")

    def install(self):
        it = self.results.currentItem()
        if not it:
            return
        r = it.data(Qt.ItemDataRole.UserRole)
        cmd = settings.install_in_terminal(r["name"], r["source"])
        self.status.setText(f"Установка {r['name']} запущена: {cmd}")


class BackupPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(title("Backup / Сохранение данных"))
        lay.addWidget(hint("Резервная копия сохраняет выбранное в ~/MagziroBackups "
                           "в формате .tar.zst. Перед копированием браузера закройте его."))
        persistence = QLabel(
            "После перезагрузки ваши файлы, темы, конфиги, обои и браузерные данные "
            "остаются в отдельном /home. Для копии на другой диск или восстановления "
            "отметьте нужные пункты ниже и нажмите «Создать резервную копию». "
            "Копия браузера включает cookies и веб-данные, поэтому храните её в надёжном месте.")
        persistence.setWordWrap(True)
        persistence.setStyleSheet("background: #20202a; border: 1px solid #4b4b5b; "
                                  "border-radius: 10px; padding: 10px; color: #f2f2f2;")
        lay.addWidget(persistence)

        self.boxes = {}
        for key, label in (("theme", "Тема, обои и настройки Magziro"),
                           ("configs", "Конфиги приложений (~/.config)"),
                           ("browser", "Cookies, сессии и веб-данные браузеров"),
                           ("files", "Документы, фото, загрузки, музыка, видео"),
                           ("apps", "Список установленных приложений (Arch + AUR)"),
                           ("all", "Весь /home (кроме кэшей и Steam)")):
            cb = QCheckBox(label)
            self.boxes[key] = cb
            lay.addWidget(cb)
        self.boxes["theme"].setChecked(True)
        self.boxes["configs"].setChecked(True)

        row = QHBoxLayout()
        create = QPushButton("Создать резервную копию")
        create.clicked.connect(self.create)
        row.addWidget(create)
        apps = QPushButton("Переустановить сохранённые приложения")
        apps.clicked.connect(self.restore_apps)
        row.addWidget(apps)
        restore = QPushButton("Восстановить выбранную")
        restore.clicked.connect(self.restore)
        row.addWidget(restore)
        open_dir = QPushButton("Открыть папку")
        open_dir.clicked.connect(settings.open_backup_dir)
        row.addWidget(open_dir)
        lay.addLayout(row)

        lay.addWidget(QLabel("Сохранённые копии:"))
        self.list = QListWidget()
        lay.addWidget(self.list, 1)
        self.refresh()
        QTimer.singleShot(2000, self.refresh)

    def create(self):
        kinds = [k for k, cb in self.boxes.items() if cb.isChecked() and k != "all"]
        if "all" in [k for k, cb in self.boxes.items() if cb.isChecked()]:
            kinds = ["all"]
        if not kinds:
            QMessageBox.information(self, "MagziroCustomer", "Отметьте, что сохранить.")
            return
        settings.create_backup(kinds)
        QTimer.singleShot(2500, self.refresh)

    def refresh(self):
        self.list.clear()
        for p in settings.list_backups():
            try:
                size = p.stat().st_size / (1024 * 1024)
            except OSError:
                size = 0
            it = QListWidgetItem(f"{p.name}  ({size:.0f} МБ)")
            it.setData(Qt.ItemDataRole.UserRole, str(p))
            self.list.addItem(it)

    def restore(self):
        it = self.list.currentItem()
        if not it:
            return
        path = Path(it.data(Qt.ItemDataRole.UserRole))
        if QMessageBox.question(self, "Восстановление",
                                f"Восстановить данные из\n{path}\nв домашний каталог? "
                                "Совпадающие файлы будут перезаписаны.") != QMessageBox.StandardButton.Yes:
            return
        settings.restore_backup(path)

    def restore_apps(self):
        if QMessageBox.question(
                self, "Восстановление приложений",
                "Переустановить приложения из сохранённого списка через официальные "
                "репозитории Arch и AUR?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            settings.restore_apps()


class SystemPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(title("System"))
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.info)
        self.ram = QProgressBar()
        lay.addWidget(self.ram)
        self.updates = QPlainTextEdit()
        self.updates.setReadOnly(True)
        lay.addWidget(self.updates)
        row = QHBoxLayout()
        b1 = QPushButton("Проверить обновления")
        b1.clicked.connect(self.check)
        b2 = QPushButton("Обновить систему (Kitty)")
        b2.clicked.connect(lambda: subprocess.Popen(["kitty", "-e", "sudo", "pacman", "-Syu"]))
        b3 = QPushButton("btop++")
        b3.clicked.connect(lambda: settings.run_in_terminal("btop"))
        b4 = QPushButton("Диспетчер задач")
        b4.clicked.connect(lambda: subprocess.Popen(
            ["missioncenter"] if __import__("shutil").which("missioncenter") else ["mission-center"]))
        row.addWidget(b1)
        row.addWidget(b2)
        row.addWidget(b3)
        row.addWidget(b4)
        lay.addLayout(row)
        self.refresh()

    def refresh(self):
        i = settings.system_info()
        self.info.setText(f"<b>{i['version']}</b><br>Ядро: {i['kernel']}<br>Процессор: {i['cpu']}<br>"
                          f"Видеокарта: {i['gpu']}<br>Память: {i['ram']}")
        self.ram.setValue(int(i["ram_pct"]))

    def check(self):
        self.updates.setPlainText("Проверка…")
        QApplication.processEvents()
        out = settings.check_updates()
        self.updates.setPlainText(out or "Система обновлена.")


class HyDEPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(title("HyDE"))
        lay.addWidget(hint(
            "Waybar — панель по умолчанию. Если хотите официальный HyDE от HyDE-Project, "
            "запустите его установщик здесь (нужен интернет, он изменит конфиги Hyprland)."))
        note = QLabel(
            "Установщик HyDE загружает файлы с GitHub и меняет настройки Hyprland, "
            "оболочки входа и загрузчика. Это действие запускается только по кнопке. "
            "Сделайте резервную копию конфигов на странице Backup перед установкой.")
        note.setWordWrap(True)
        note.setStyleSheet("background: #29251a; border: 1px solid #74613a; "
                           "border-radius: 10px; padding: 12px; color: #ffe4a1;")
        lay.addWidget(note)
        install = QPushButton("Запустить установщик HyDE")
        install.clicked.connect(self.install)
        lay.addWidget(install)
        lay.addStretch()

    def install(self):
        choice = QMessageBox.question(
            self, "Установщик HyDE",
            "Официальный установщик HyDE изменит настройки Hyprland, оболочку входа "
            "и загрузчик. Продолжить?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if choice == QMessageBox.StandardButton.Yes:
            settings.install_hyde()


PAGES = [
    ("themes", "Themes"),
    ("wallpapers", "Wallpapers"),
    ("appearance", "Appearance"),
    ("display", "Display"),
    ("gaming", "Gaming"),
    ("store", "Store"),
    ("backup", "Backup"),
    ("system", "System"),
    ("hyde", "HyDE"),
]


class Main(QMainWindow):
    def __init__(self, first_run: bool, page: str = ""):
        super().__init__()
        self.setWindowTitle("HyDE Customization — Magziro")
        self.resize(1040, 700)
        cfg = settings.load()
        root = QWidget()
        lay = QHBoxLayout(root)
        nav = QListWidget()
        nav.setObjectName("nav")
        stack = QStackedWidget()

        pages = {
            "themes": ThemesPage(cfg),
            "wallpapers": WallpapersPage(),
            "appearance": AppearancePage(cfg),
            "display": DisplayPage(),
            "gaming": GamingPage(),
            "store": StorePage(),
            "backup": BackupPage(),
            "system": SystemPage(),
            "hyde": HyDEPage(),
        }
        self.index = {}
        for i, (key, label) in enumerate(PAGES):
            nav.addItem(label)
            stack.addWidget(pages[key])
            self.index[key] = i
        nav.currentRowChanged.connect(stack.setCurrentIndex)
        nav.setCurrentRow(self.index.get(page, 0))
        lay.addWidget(nav)
        lay.addWidget(stack, 1)
        self.setCentralWidget(root)
        if first_run:
            QMessageBox.information(
                self, "Linux Magziro",
                "Добро пожаловать в Linux Magziro!\n\n"
                "Здесь можно выбрать тему и скачать обои, настроить мониторы, установить игры и "
                "приложения, включить игровой профиль и сделать резервную копию данных. "
                "Настройки и файлы в /home остаются после перезагрузки.")


def _page_arg() -> str:
    argv = sys.argv
    if "--page" in argv:
        i = argv.index("--page")
        if i + 1 < len(argv):
            return argv[i + 1]
    for a in argv:
        if a.startswith("--page="):
            return a.split("=", 1)[1]
    return ""


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = Main("--first-run" in sys.argv, _page_arg())
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
