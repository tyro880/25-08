from PyQt5.QtCore import QObject, pyqtSignal, QTimer, QDateTime, QUrl
from PyQt5.QtMultimedia import QSound
from datetime import datetime, timedelta
import threading


class AlertEngine(QObject):
    alert_triggered = pyqtSignal(str, str, float)
    sound_alert = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._threshold_pct = 3.0
        self._five_min_window = 300
        self._dedup_window_seconds = 900
        
        self._stock_data = {}
        self._last_alert = {}
        self._lock = threading.Lock()
        
        self._is_enabled = True

    def enable(self, enabled):
        self._is_enabled = enabled

    def set_threshold(self, pct):
        self._threshold_pct = pct

    def update_price(self, code, name, current_price):
        if not self._is_enabled:
            return
        
        with self._lock:
            now = datetime.now()
            
            if code not in self._stock_data:
                self._stock_data[code] = []
            
            self._stock_data[code].append({"time": now, "price": current_price})
            
            cutoff_time = now - timedelta(seconds=self._five_min_window)
            self._stock_data[code] = [
                p for p in self._stock_data[code]
                if p["time"] > cutoff_time
            ]
            
            prices = self._stock_data[code]
            if len(prices) < 2:
                return
            
            prices_sorted = sorted(prices, key=lambda x: x["time"])
            earliest_price = prices_sorted[0]["price"]
            latest_price = prices_sorted[-1]["price"]
            
            if earliest_price == 0:
                return
            
            change_pct = ((latest_price - earliest_price) / earliest_price) * 100
            
            if abs(change_pct) >= self._threshold_pct:
                if self._check_dedup(code, now):
                    self._trigger_alert(code, name, change_pct, latest_price)
                    self._last_alert[code] = now

    def _check_dedup(self, code, now):
        if code not in self._last_alert:
            return True
        
        last_time = self._last_alert[code]
        time_diff = (now - last_time).total_seconds()
        
        return time_diff >= self._dedup_window_seconds

    def _trigger_alert(self, code, name, change_pct, current_price):
        direction = "上涨" if change_pct > 0 else "下跌"
        abs_pct = abs(change_pct)
        
        message = f"{code} {name} 5分钟内{direction}{abs_pct:.2f}%\n当前价格: {current_price:.2f}"
        
        self.alert_triggered.emit(code, message, change_pct)
        self.sound_alert.emit()

    def clear_stock(self, code):
        with self._lock:
            if code in self._stock_data:
                del self._stock_data[code]
            if code in self._last_alert:
                del self._last_alert[code]

    def clear_all(self):
        with self._lock:
            self._stock_data.clear()
            self._last_alert.clear()


class AlertPopup(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._popup_windows = []

    def show_alert(self, title, message, change_pct):
        from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QHBoxLayout, QPushButton
        from PyQt5.QtCore import Qt, QTimer
        from PyQt5.QtGui import QColor, QPalette
        
        popup = QWidget()
        popup.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
        )
        popup.setAttribute(Qt.WA_TranslucentBackground)
        popup.setAttribute(Qt.WA_DeleteOnClose, True)
        
        if change_pct > 0:
            bg_color = QColor(255, 80, 80, 230)
        else:
            bg_color = QColor(80, 255, 80, 230)
        
        layout = QVBoxLayout(popup)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(8)
        
        title_label = QLabel(title)
        title_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        layout.addWidget(title_label)
        
        message_label = QLabel(message)
        message_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 12px;
            }
        """)
        message_label.setTextFormat(Qt.AutoText)
        layout.addWidget(message_label)
        
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        close_btn = QPushButton("知道了")
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 150);
                color: #333333;
                border: none;
                border-radius: 4px;
                padding: 5px 15px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 200);
            }
        """)
        close_btn.clicked.connect(popup.close)
        btn_layout.addWidget(close_btn)
        
        layout.addLayout(btn_layout)
        
        popup.setStyleSheet(f"""
            QWidget {{
                background-color: rgba({bg_color.red()}, {bg_color.green()}, {bg_color.blue()}, {bg_color.alpha()});
                border-radius: 8px;
                border: 1px solid rgba(255, 255, 255, 50);
            }}
        """)
        
        from PyQt5.QtWidgets import QApplication
        from PyQt5.QtCore import QRect
        screen = QApplication.primaryScreen()
        screen_geom = screen.availableGeometry()
        
        popup.adjustSize()
        
        x = screen_geom.right() - popup.width() - 30
        y = screen_geom.bottom() - popup.height() - 30
        
        existing_count = len(self._popup_windows)
        y_offset = existing_count * (popup.height() + 10)
        y = y - y_offset
        
        popup.setGeometry(x, y, popup.width(), popup.height())
        popup.show()
        
        self._popup_windows.append(popup)
        popup.destroyed.connect(lambda: self._remove_popup(popup))
        
        close_timer = QTimer(popup)
        close_timer.timeout.connect(popup.close)
        close_timer.start(10000)

    def _remove_popup(self, popup):
        if popup in self._popup_windows:
            self._popup_windows.remove(popup)


class SoundPlayer:
    def __init__(self):
        self._sound = None
        self._init_sound()

    def _init_sound(self):
        try:
            from PyQt5.QtMultimedia import QSound
            self._sound = QSound("")
        except:
            pass

    def play_alert(self):
        try:
            import winsound
            winsound.Beep(1000, 200)
            winsound.Beep(1500, 300)
        except:
            pass
