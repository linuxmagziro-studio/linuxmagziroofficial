// Linux Magziro — панель рабочего стола на Quickshell.
// Верхняя панель, меню приложений, центр уведомлений, быстрые настройки, трей.
// Управление: qs ipc call launcher toggle | notifications toggle | quicksettings toggle
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Services.SystemTray
import Quickshell.Services.Pipewire
import Quickshell.Services.UPower
import Quickshell.Services.Notifications

ShellRoot {
    id: root

    // ---- Тема: читается из ~/.config/magziro/theme.json (пишет MagziroCustomer) ----
    property color bg: "#cc000000"
    property color fg: "#ffffff"
    property color dim: "#8a8a8a"
    property color accent: "#ffffff"
    property real panelOpacity: 0.8
    property int panelRadius: 14

    FileView {
        id: themeFile
        path: Quickshell.env("HOME") + "/.config/magziro/theme.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: {
            try {
                const t = JSON.parse(text());
                if (t.bg) root.bg = t.bg;
                if (t.fg) root.fg = t.fg;
                if (t.dim) root.dim = t.dim;
                if (t.accent) root.accent = t.accent;
                if (t.panelRadius !== undefined) root.panelRadius = t.panelRadius;
            } catch (e) { console.warn("theme.json: " + e); }
        }
    }

    property bool launcherOpen: false
    property bool notificationsOpen: false
    property bool quickOpen: false
    property bool clipOpen: false

    // ---- История буфера обмена (cliphist), Win+V ----
    property var clipItems: []
    Process {
        id: clipList
        command: ["cliphist", "list"]
        stdout: StdioCollector {
            onStreamFinished: root.clipItems = text.split("\n").filter(l => l.length > 0).slice(0, 300)
        }
    }
    onClipOpenChanged: if (clipOpen) { launcherOpen = false; clipList.running = true; }
    onLauncherOpenChanged: if (launcherOpen) clipOpen = false

    // Копирует запись обратно в буфер, закрывает панель и нажимает Ctrl+V в прежнем окне
    function clipPaste(line) {
        root.clipOpen = false;
        Quickshell.execDetached(["bash", "-c",
            "printf '%s' \"$1\" | cliphist decode | wl-copy; sleep 0.2; command -v wtype >/dev/null && wtype -M ctrl v -m ctrl",
            "_", line]);
    }
    function clipDelete(line) {
        Quickshell.execDetached(["bash", "-c", "printf '%s' \"$1\" | cliphist delete", "_", line]);
        root.clipItems = root.clipItems.filter(l => l !== line);
    }

    IpcHandler {
        target: "clipboard"
        function toggle(): void { root.clipOpen = !root.clipOpen; }
    }
    IpcHandler {
        target: "launcher"
        function toggle(): void { root.launcherOpen = !root.launcherOpen; }
    }
    IpcHandler {
        target: "notifications"
        function toggle(): void { root.notificationsOpen = !root.notificationsOpen; }
    }
    IpcHandler {
        target: "quicksettings"
        function toggle(): void { root.quickOpen = !root.quickOpen; }
    }

    // ---- Сервер уведомлений ----
    NotificationServer {
        id: notifServer
        keepOnReload: true
        bodySupported: true
        actionsSupported: true
        imageSupported: true
        onNotification: n => { n.tracked = true; popupTimer.restart(); }
    }

    // ---- Сеть (nmcli) ----
    property string wifiText: "—"
    Process {
        id: wifiProc
        command: ["bash", "-c", "nmcli -t -f TYPE,STATE,CONNECTION device | awk -F: '$2==\"connected\"{print $1\":\"$3; exit}'"]
        stdout: StdioCollector {
            onStreamFinished: {
                const s = text.trim();
                if (s === "") root.wifiText = "Offline";
                else if (s.startsWith("wifi:")) root.wifiText = "Wi-Fi " + s.substring(5);
                else root.wifiText = "Ethernet";
            }
        }
    }
    Timer { interval: 5000; running: true; repeat: true; triggeredOnStart: true; onTriggered: wifiProc.running = true }

    // ---- Статистика системы (C++ демон magziro-sysstat) ----
    property string statsText: ""
    Process {
        id: statsProc
        running: true
        command: ["magziro-sysstat", "2000"]
        stdout: SplitParser {
            onRead: data => {
                try {
                    const j = JSON.parse(data);
                    root.statsText = "CPU " + j.cpu + "%  RAM " + j.ram + "%" + (j.temp >= 0 ? "  " + j.temp + "°C" : "");
                } catch (e) { }
            }
        }
    }

    // ---- Звук ----
    readonly property var sink: Pipewire.defaultAudioSink
    PwObjectTracker { objects: [root.sink] }
    readonly property int volumePct: sink && sink.audio ? Math.round(sink.audio.volume * 100) : 0
    readonly property bool muted: sink && sink.audio ? sink.audio.muted : false

    SystemClock { id: clock; precision: SystemClock.Minutes }

    // ================= Верхняя панель =================
    Variants {
        model: Quickshell.screens
        PanelWindow {
            required property var modelData
            screen: modelData
            anchors { top: true; left: true; right: true }
            implicitHeight: 40
            color: "transparent"
            margins { top: 6; left: 10; right: 10 }

            Rectangle {
                anchors.fill: parent
                radius: root.panelRadius
                color: root.bg
                border.width: 1
                border.color: "#22ffffff"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    spacing: 14

                    // Меню приложений
                    Text {
                        text: "Magziro"
                        color: root.fg
                        font { pixelSize: 14; bold: true; letterSpacing: 1.2 }
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.launcherOpen = !root.launcherOpen }
                    }

                    // Рабочие столы
                    Row {
                        spacing: 6
                        Repeater {
                            model: 6
                            Rectangle {
                                required property int index
                                readonly property int wsId: index + 1
                                readonly property bool active: Hyprland.focusedWorkspace && Hyprland.focusedWorkspace.id === wsId
                                width: active ? 26 : 10
                                height: 10
                                radius: 5
                                color: active ? root.accent : root.dim
                                Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                MouseArea { anchors.fill: parent; onClicked: Hyprland.dispatch("workspace " + parent.wsId) }
                            }
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Часы и дата
                    Text {
                        text: Qt.formatDateTime(clock.date, "ddd d MMM  HH:mm")
                        color: root.fg
                        font.pixelSize: 14
                        MouseArea { anchors.fill: parent; onClicked: root.notificationsOpen = !root.notificationsOpen }
                    }

                    Item { Layout.fillWidth: true }

                    // Системный трей
                    Row {
                        spacing: 8
                        Repeater {
                            model: SystemTray.items
                            Image {
                                required property var modelData
                                source: modelData.icon
                                width: 18; height: 18
                                sourceSize: Qt.size(18, 18)
                                MouseArea {
                                    anchors.fill: parent
                                    acceptedButtons: Qt.LeftButton | Qt.RightButton
                                    onClicked: mouse => {
                                        if (mouse.button === Qt.LeftButton) modelData.activate();
                                        else if (modelData.hasMenu) modelData.display(parent, mouse.x, mouse.y);
                                    }
                                }
                            }
                        }
                    }

                    // Загрузка CPU/RAM/температура
                    Text { visible: root.statsText !== ""; text: root.statsText; color: root.dim; font.pixelSize: 13 }

                    // Wi-Fi
                    Text { text: root.wifiText; color: root.fg; font.pixelSize: 13 }

                    // Громкость
                    Text {
                        text: root.muted ? "Vol mute" : "Vol " + root.volumePct + "%"
                        color: root.fg
                        font.pixelSize: 13
                        MouseArea {
                            anchors.fill: parent
                            onClicked: if (root.sink && root.sink.audio) root.sink.audio.muted = !root.sink.audio.muted
                            onWheel: w => {
                                if (!root.sink || !root.sink.audio) return;
                                const v = root.sink.audio.volume + (w.angleDelta.y > 0 ? 0.05 : -0.05);
                                root.sink.audio.volume = Math.max(0, Math.min(1, v));
                            }
                        }
                    }

                    // Батарея (только ноутбуки)
                    Text {
                        visible: UPower.displayDevice.isLaptopBattery
                        text: "Bat " + Math.round(UPower.displayDevice.percentage * 100) + "%"
                        color: UPower.displayDevice.percentage < 0.15 ? "#ff6b6b" : root.fg
                        font.pixelSize: 13
                    }

                    // Быстрые настройки
                    Text {
                        text: "⚙"
                        color: root.fg
                        font.pixelSize: 16
                        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.quickOpen = !root.quickOpen }
                    }
                }
            }
        }
    }

    // ================= Меню приложений =================
    PanelWindow {
        id: launcher
        visible: root.launcherOpen
        anchors { top: true; left: true }
        margins { top: 54; left: 10 }
        implicitWidth: 420
        implicitHeight: 520
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        // Exclusive: иначе после Win+Space печать не попадает в поиск, пока не кликнешь мышью
        WlrLayershell.keyboardFocus: root.launcherOpen ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        exclusiveZone: 0

        Rectangle {
            anchors.fill: parent
            radius: root.panelRadius
            color: root.bg
            border.width: 1
            border.color: "#22ffffff"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                Rectangle {
                    Layout.fillWidth: true
                    height: 40
                    radius: 10
                    color: "#22ffffff"
                    TextInput {
                        id: search
                        anchors.fill: parent
                        anchors.margins: 10
                        color: root.fg
                        font.pixelSize: 15
                        focus: root.launcherOpen
                        onVisibleChanged: if (visible) { text = ""; forceActiveFocus(); }
                        Keys.onEscapePressed: root.launcherOpen = false
                        Keys.onReturnPressed: if (appList.count > 0) { appList.model[0].execute(); root.launcherOpen = false; }
                    }
                }

                ListView {
                    id: appList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 2
                    model: {
                        const q = search.text.toLowerCase();
                        return DesktopEntries.applications.values
                            .filter(e => !e.noDisplay && e.name.toLowerCase().includes(q))
                            .sort((a, b) => a.name.localeCompare(b.name));
                    }
                    delegate: Rectangle {
                        required property var modelData
                        width: appList.width
                        height: 40
                        radius: 8
                        color: hover.containsMouse ? "#22ffffff" : "transparent"
                        Row {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            spacing: 12
                            Image { source: Quickshell.iconPath(modelData.icon, "application-x-executable"); width: 24; height: 24; sourceSize: Qt.size(24, 24) }
                            Text { text: modelData.name; color: root.fg; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter }
                        }
                        MouseArea {
                            id: hover
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: { modelData.execute(); root.launcherOpen = false; }
                        }
                    }
                }
            }
        }
    }

    // ================= История буфера обмена (Win+V) =================
    PanelWindow {
        id: clipPanel
        visible: root.clipOpen
        anchors { top: true; left: true }
        margins { top: 54; left: 10 }
        implicitWidth: 460
        implicitHeight: 520
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: root.clipOpen ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        exclusiveZone: 0

        Rectangle {
            anchors.fill: parent
            radius: root.panelRadius
            color: root.bg
            border.width: 1
            border.color: "#22ffffff"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Буфер обмена"; color: root.fg; font { pixelSize: 15; bold: true } Layout.fillWidth: true }
                    Text {
                        text: "Очистить всё"; color: root.dim; font.pixelSize: 12
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { Quickshell.execDetached(["cliphist", "wipe"]); root.clipItems = []; }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 40
                    radius: 10
                    color: "#22ffffff"
                    TextInput {
                        id: clipSearch
                        anchors.fill: parent
                        anchors.margins: 10
                        color: root.fg
                        font.pixelSize: 15
                        focus: root.clipOpen
                        onVisibleChanged: if (visible) { text = ""; forceActiveFocus(); }
                        onTextChanged: clipView.currentIndex = 0
                        Keys.onEscapePressed: root.clipOpen = false
                        Keys.onDownPressed: clipView.incrementCurrentIndex()
                        Keys.onUpPressed: clipView.decrementCurrentIndex()
                        Keys.onReturnPressed: if (clipView.count > 0) root.clipPaste(clipView.model[clipView.currentIndex])
                        Keys.onEnterPressed: if (clipView.count > 0) root.clipPaste(clipView.model[clipView.currentIndex])
                    }
                }

                ListView {
                    id: clipView
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 2
                    currentIndex: 0
                    model: {
                        const q = clipSearch.text.toLowerCase();
                        return root.clipItems.filter(l => l.toLowerCase().includes(q));
                    }
                    delegate: Rectangle {
                        required property var modelData
                        required property int index
                        width: clipView.width
                        height: 40
                        radius: 8
                        color: (clipHover.containsMouse || ListView.isCurrentItem) ? "#22ffffff" : "transparent"
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            // формат строки cliphist: "<id>\t<текст>"
                            text: {
                                const t = modelData.substring(modelData.indexOf("\t") + 1);
                                return t.startsWith("[[ binary data") ? "🖼  Изображение" : t.replace(/\s+/g, " ");
                            }
                            color: root.fg
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                        MouseArea {
                            id: clipHover
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onClicked: mouse => {
                                if (mouse.button === Qt.RightButton) root.clipDelete(modelData);
                                else root.clipPaste(modelData);
                            }
                        }
                    }
                }

                Text {
                    text: "Enter / клик — вставить · ПКМ — удалить запись · Esc — закрыть"
                    color: root.dim
                    font.pixelSize: 11
                }
            }
        }
    }

    // ================= Центр уведомлений =================
    PanelWindow {
        visible: root.notificationsOpen
        anchors { top: true; right: true }
        margins { top: 54; right: 10 }
        implicitWidth: 380
        implicitHeight: 480
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        exclusiveZone: 0

        Rectangle {
            anchors.fill: parent
            radius: root.panelRadius
            color: root.bg
            border.width: 1
            border.color: "#22ffffff"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 14
                spacing: 8
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Уведомления"; color: root.fg; font { pixelSize: 15; bold: true } Layout.fillWidth: true }
                    Text {
                        text: "Очистить"; color: root.dim; font.pixelSize: 12
                        MouseArea { anchors.fill: parent; onClicked: notifServer.trackedNotifications.values.forEach(n => n.dismiss()) }
                    }
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    spacing: 6
                    model: notifServer.trackedNotifications
                    delegate: Rectangle {
                        required property var modelData
                        width: ListView.view.width
                        height: col.implicitHeight + 20
                        radius: 10
                        color: "#22ffffff"
                        Column {
                            id: col
                            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                            spacing: 2
                            Text { text: modelData.summary; color: root.fg; font { pixelSize: 13; bold: true } width: parent.width; elide: Text.ElideRight }
                            Text { text: modelData.body; color: root.dim; font.pixelSize: 12; width: parent.width; wrapMode: Text.Wrap }
                        }
                        MouseArea { anchors.fill: parent; onClicked: modelData.dismiss() }
                    }
                }
            }
        }
    }

    // Всплывающее уведомление (последнее) на 5 секунд
    Timer { id: popupTimer; interval: 5000 }
    PanelWindow {
        visible: popupTimer.running && notifServer.trackedNotifications.values.length > 0 && !root.notificationsOpen
        anchors { top: true; right: true }
        margins { top: 54; right: 10 }
        implicitWidth: 340
        implicitHeight: 76
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        exclusiveZone: 0
        Rectangle {
            anchors.fill: parent
            radius: root.panelRadius
            color: root.bg
            border.width: 1
            border.color: "#33ffffff"
            property var last: {
                const v = notifServer.trackedNotifications.values;
                return v.length ? v[v.length - 1] : null;
            }
            Column {
                anchors.fill: parent
                anchors.margins: 12
                Text { text: parent.parent.last ? parent.parent.last.summary : ""; color: root.fg; font { pixelSize: 13; bold: true } width: parent.width; elide: Text.ElideRight }
                Text { text: parent.parent.last ? parent.parent.last.body : ""; color: root.dim; font.pixelSize: 12; width: parent.width; elide: Text.ElideRight }
            }
        }
    }

    // ================= Быстрые настройки =================
    PanelWindow {
        visible: root.quickOpen
        anchors { top: true; right: true }
        margins { top: 54; right: 10 }
        implicitWidth: 320
        implicitHeight: 380
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        exclusiveZone: 0

        Rectangle {
            anchors.fill: parent
            radius: root.panelRadius
            color: root.bg
            border.width: 1
            border.color: "#22ffffff"

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                Text { text: root.wifiText; color: root.fg; font.pixelSize: 14 }

                Text { text: "Громкость " + root.volumePct + "%"; color: root.dim; font.pixelSize: 12 }
                Rectangle {
                    Layout.fillWidth: true
                    height: 8
                    radius: 4
                    color: "#33ffffff"
                    Rectangle { width: parent.width * Math.min(1, root.volumePct / 100); height: parent.height; radius: 4; color: root.accent }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: m => { if (root.sink && root.sink.audio) root.sink.audio.volume = m.x / width; }
                    }
                }

                RowLayout {
                    spacing: 8
                    Repeater {
                        model: [
                            { t: "HyDE Customization", c: ["magziro-customer"] },
                            { t: "Сеть", c: ["kitty", "-e", "nmtui"] },
                            { t: "Задачи", c: ["missioncenter"] }
                        ]
                        Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: 36
                            radius: 10
                            color: "#22ffffff"
                            Text { anchors.centerIn: parent; text: modelData.t; color: root.fg; font.pixelSize: 12 }
                            MouseArea { anchors.fill: parent; onClicked: { Quickshell.execDetached(modelData.c); root.quickOpen = false; } }
                        }
                    }
                }

                RowLayout {
                    spacing: 8
                    Repeater {
                        model: [
                            { t: "Игры", c: ["steam"] },
                            { t: "Монитор", c: ["magziro-customer", "--page", "display"] },
                            { t: "Store", c: ["magziro-customer", "--page", "store"] }
                        ]
                        Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: 36
                            radius: 10
                            color: "#22ffffff"
                            Text { anchors.centerIn: parent; text: modelData.t; color: root.fg; font.pixelSize: 12 }
                            MouseArea { anchors.fill: parent; onClicked: { Quickshell.execDetached(modelData.c); root.quickOpen = false; } }
                        }
                    }
                }

                RowLayout {
                    spacing: 8
                    Repeater {
                        model: [
                            { t: "btop", c: ["kitty", "-e", "btop"] },
                            { t: "Backup", c: ["magziro-customer", "--page", "backup"] },
                            { t: "Gaming", c: ["magziro-customer", "--page", "gaming"] }
                        ]
                        Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: 36
                            radius: 10
                            color: "#22ffffff"
                            Text { anchors.centerIn: parent; text: modelData.t; color: root.fg; font.pixelSize: 12 }
                            MouseArea { anchors.fill: parent; onClicked: { Quickshell.execDetached(modelData.c); root.quickOpen = false; } }
                        }
                    }
                }

                RowLayout {
                    spacing: 8
                    Repeater {
                        model: [
                            { t: "Блокировка", c: ["loginctl", "lock-session"] },
                            { t: "Перезагрузка", c: ["systemctl", "reboot"] },
                            { t: "Выключить", c: ["systemctl", "poweroff"] }
                        ]
                        Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            height: 36
                            radius: 10
                            color: "#22ffffff"
                            Text { anchors.centerIn: parent; text: modelData.t; color: root.fg; font.pixelSize: 12 }
                            MouseArea { anchors.fill: parent; onClicked: { Quickshell.execDetached(modelData.c); root.quickOpen = false; } }
                        }
                    }
                }
            }
        }
    }
}
