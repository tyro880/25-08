import sys
import os
from PyQt5.QtWidgets import (
    QSystemTrayIcon, QMenu, QAction, QApplication, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QCoreApplication
from PyQt5.QtGui import QIcon


class TrayIcon(QSystemTrayIcon):
    show_window = pyqtSignal()
    pause_fetching = pyqtSignal(bool)
    pause_alert = pyqtSignal(bool)
    quit_app = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._is_paused = False
        self._is_alert_paused = False
        self._init_icon()
        self._init_menu()
        self._setup_click_handlers()

    def _init_icon(self):
        self._create_tray_icon()
        self.setToolTip("股票监控")

    def _create_tray_icon(self):
        from PyQt5.QtGui import QPainter, QColor, QFont, QPen
        from PyQt5.QtCore import Qt, QSize
        
        size = 64
        pixmap = self._create_colored_icon(QColor(192, 57, 43), "股")
        self._default_icon = QIcon(pixmap)
        
        pixmap_paused = self._create_colored_icon(QColor(150, 150, 150), "股")
        self._paused_icon = QIcon(pixmap_paused)
        
        self.setIcon(self._default_icon)

    def _create_colored_icon(self, color, text):
        from PyQt5.QtGui import QPainter, QColor, QFont, QPen
        from PyQt5.QtCore import Qt, QSize, QRect
        
        size = 64
        from PyQt5.QtGui import QPixmap
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        
        painter.setBrush(color)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(4, 4, size-8, size-8, 10, 10)
        
        painter.setPen(QColor(255, 255, 255))
        font = QFont("Microsoft YaHei", 30, QFont.Bold)
        painter.setFont(font)
        painter.drawText(QRect(0, 0, size, size), Qt.AlignCenter, text)
        
        painter.end()
        return pixmap

    def _init_menu(self):
        self._menu = QMenu()
        self._menu.setStyleSheet("""
            QMenu {
                background-color: rgba(40, 40, 40, 240);
                border: 1px solid rgba(80, 80, 80, 150);
                border-radius: 4px;
            }
            QMenu::item {
                color: #ffffff;
                padding: 8px 30px;
                border-radius: 2px;
            }
            QMenu::item:selected {
                background-color: rgba(60, 60, 60, 200);
            }
            QMenu::item:disabled {
                color: #888888;
            }
            QMenu::separator {
                height: 1px;
                background-color: rgba(80, 80, 80, 150);
                margin: 5px 10px;
            }
        """)
        
        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self._on_show_window)
        self._menu.addAction(show_action)
        
        self._menu.addSeparator()
        
        self._pause_action = QAction("暂停更新", self)
        self._pause_action.setCheckable(True)
        self._pause_action.triggered.connect(self._on_pause_toggle)
        self._menu.addAction(self._pause_action)
        
        self._pause_alert_action = QAction("暂停告警", self)
        self._pause_alert_action.setCheckable(True)
        self._pause_alert_action.triggered.connect(self._on_pause_alert_toggle)
        self._menu.addAction(self._pause_alert_action)
        
        self._menu.addSeparator()
        
        self._autostart_action = QAction("开机自启", self)
        self._autostart_action.setCheckable(True)
        self._autostart_action.setChecked(self._is_autostart_enabled())
        self._autostart_action.triggered.connect(self._on_autostart_toggle)
        self._menu.addAction(self._autostart_action)
        
        self._menu.addSeparator()
        
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._on_quit)
        self._menu.addAction(quit_action)
        
        self.setContextMenu(self._menu)

    def _setup_click_handlers(self):
        self.activated.connect(self._on_activated)

    def _on_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:
            self.show_window.emit()
        elif reason == QSystemTrayIcon.DoubleClick:
            self.show_window.emit()

    def _on_show_window(self):
        self.show_window.emit()

    def _on_pause_toggle(self, checked):
        self._is_paused = checked
        if checked:
            self._pause_action.setText("继续更新")
            self.setIcon(self._paused_icon)
        else:
            self._pause_action.setText("暂停更新")
            self.setIcon(self._default_icon)
        self.pause_fetching.emit(checked)

    def _on_pause_alert_toggle(self, checked):
        self._is_alert_paused = checked
        if checked:
            self._pause_alert_action.setText("继续告警")
        else:
            self._pause_alert_action.setText("暂停告警")
        self.pause_alert.emit(checked)

    def _on_quit(self):
        self.quit_app.emit()

    def _is_autostart_enabled(self):
        try:
            if sys.platform == "win32":
                import winreg
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                    0, winreg.KEY_READ
                )
                try:
                    winreg.QueryValueEx(key, "StockMonitor")
                    return True
                except FileNotFoundError:
                    return False
                finally:
                    winreg.CloseKey(key)
            else:
                return False
        except Exception:
            return False

    def _on_autostart_toggle(self, checked):
        if sys.platform != "win32":
            QMessageBox.warning(None, "提示", "开机自启仅支持Windows系统")
            self._autostart_action.setChecked(False)
            return
        
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE
            )
            
            if checked:
                exe_path = sys.executable
                if "python.exe" in exe_path:
                    script_path = os.path.abspath(sys.argv[0])
                    value = f'"{exe_path}" "{script_path}"'
                else:
                    value = f'"{exe_path}"'
                
                winreg.SetValueEx(key, "StockMonitor", 0, winreg.REG_SZ, value)
            else:
                try:
                    winreg.DeleteValue(key, "StockMonitor")
                except FileNotFoundError:
                    pass
            
            winreg.CloseKey(key)
            
        except Exception as e:
            QMessageBox.warning(None, "错误", f"设置开机自启失败: {e}")
            self._autostart_action.setChecked(not checked)

    def set_paused(self, paused):
        self._is_paused = paused
        self._pause_action.setChecked(paused)
        if paused:
            self._pause_action.setText("继续更新")
            self.setIcon(self._paused_icon)
        else:
            self._pause_action.setText("暂停更新")
            self.setIcon(self._default_icon)

    def show_message(self, title, message, icon_type=QSystemTrayIcon.Information):
        self.showMessage(title, message, icon_type, 3000)
