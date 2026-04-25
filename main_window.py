from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QApplication, QGraphicsOpacityEffect,
    QLabel, QSpacerItem, QSizePolicy, QHBoxLayout
)
from PyQt5.QtCore import Qt, QPropertyAnimation, QPoint, QTimer, QRect, pyqtSignal, QEasingCurve
from PyQt5.QtGui import QCursor, QFont


class MainWindow(QWidget):
    about_to_show = pyqtSignal()
    about_to_hide = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_MacAlwaysShowToolWindow, True)
        
        self._is_expanded = False
        self._expanded_height = 350
        self._collapsed_height = 8
        self._animation_duration = 300
        
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self._start_collapse_animation)
        
        self._init_ui()
        self._init_animation()
        self._position_window()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        top_handle = QWidget()
        top_handle.setObjectName("topHandle")
        top_handle.setFixedHeight(8)
        top_handle.setCursor(Qt.SizeVerCursor)
        layout.addWidget(top_handle)
        
        content_container = QWidget()
        content_container.setObjectName("contentContainer")
        content_container.setMinimumHeight(self._expanded_height - 8)
        self._content_layout = QVBoxLayout(content_container)
        self._content_layout.setContentsMargins(10, 5, 10, 10)
        self._content_layout.setSpacing(5)
        layout.addWidget(content_container)
        
        self.content_widget = None
        
        self.setStyleSheet("""
            #contentContainer {
                background-color: rgba(30, 30, 30, 240);
                border-radius: 8px;
                border: 1px solid rgba(80, 80, 80, 150);
            }
            #topHandle {
                background-color: rgba(80, 80, 80, 200);
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }
        """)

    def _init_animation(self):
        self._anim = QPropertyAnimation(self, b"geometry")
        self._anim.setDuration(self._animation_duration)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def _get_screen_geometry(self):
        cursor_pos = QCursor.pos()
        screen = QApplication.screenAt(cursor_pos)
        if not screen:
            screen = QApplication.primaryScreen()
        return screen.geometry(), screen.availableGeometry()

    def _position_window(self):
        screen_geom, available_geom = self._get_screen_geometry()
        window_width = min(500, available_geom.width() - 20)
        self.setFixedWidth(window_width)
        
        x = available_geom.left() + (available_geom.width() - window_width) // 2
        y = available_geom.top() - self._expanded_height + self._collapsed_height
        
        self.setGeometry(x, y, window_width, self._collapsed_height)
        self._start_geom = QRect(x, y, window_width, self._collapsed_height)
        self._end_geom = QRect(x, available_geom.top(), window_width, self._expanded_height)

    def set_content_widget(self, widget):
        if self.content_widget:
            self._content_layout.removeWidget(self.content_widget)
            self.content_widget.setParent(None)
        
        self.content_widget = widget
        if widget:
            self._content_layout.addWidget(widget)

    def enterEvent(self, event):
        self._hide_timer.stop()
        if not self._is_expanded:
            self._start_expand_animation()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self._is_expanded:
            self._hide_timer.start(500)
        super().leaveEvent(event)

    def _start_expand_animation(self):
        if self._anim.state() == self._anim.State.Running:
            self._anim.stop()
        
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(self._end_geom)
        self._anim.start()
        self._is_expanded = True
        self.about_to_show.emit()

    def _start_collapse_animation(self):
        if self._anim.state() == self._anim.State.Running:
            self._anim.stop()
        
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(self._start_geom)
        self._anim.start()
        self._is_expanded = False
        self.about_to_hide.emit()

    def is_expanded(self):
        return self._is_expanded

    def force_show(self):
        self._hide_timer.stop()
        if not self._is_expanded:
            self._start_expand_animation()

    def force_hide(self):
        if self._is_expanded:
            self._start_collapse_animation()

    def update_position(self):
        self._position_window()
