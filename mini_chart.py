from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QSize, QRectF
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QLinearGradient


class MiniChartWidget(QWidget):
    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._code = ""
        self._name = ""
        self._data = []
        self._ma5 = []
        self._ma10 = []
        self._ma20 = []
        self._init_ui()

    def get_current_code(self):
        return self._code

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.closed.emit()
        else:
            super().keyPressEvent(event)

    def _init_ui(self):
        self.setMinimumHeight(300)
        self.setMaximumHeight(350)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        
        header = QFrame()
        header.setFixedHeight(30)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(5, 0, 5, 0)
        
        self._title_label = QLabel("K线图")
        self._title_label.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: bold;")
        header_layout.addWidget(self._title_label)
        
        header_layout.addStretch()
        
        close_btn = QPushButton("×")
        close_btn.setFixedSize(24, 24)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #ffffff;
                font-size: 18px;
                font-weight: bold;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: rgba(192, 57, 43, 200);
            }
        """)
        close_btn.clicked.connect(self.closed.emit)
        header_layout.addWidget(close_btn)
        
        layout.addWidget(header)
        
        self._chart_area = ChartArea()
        layout.addWidget(self._chart_area)

    def set_stock(self, code, name=""):
        self._code = code
        self._name = name if name else code
        self._title_label.setText(f"{code} {name} - 30日K线")
        self._load_data()

    def _load_data(self):
        try:
            import akshare as ak
            symbol = self._format_symbol(self._code)
            df = ak.stock_zh_a_hist(symbol=symbol, period="daily", adjust="qfq")
            
            if df is not None and not df.empty:
                df = df.tail(30)
                self._data = []
                for idx, row in df.iterrows():
                    self._data.append({
                        "date": str(row["日期"]),
                        "open": float(row["开盘"]),
                        "high": float(row["最高"]),
                        "low": float(row["最低"]),
                        "close": float(row["收盘"]),
                        "volume": float(row["成交量"]),
                    })
                
                self._calculate_ma()
                self._chart_area.set_data(self._data, self._ma5, self._ma10, self._ma20, self._code, self._name)
        except Exception as e:
            print(f"加载K线数据失败: {e}")
            self._chart_area.set_error(f"加载数据失败: {e}")

    def _format_symbol(self, code):
        if code.startswith("6"):
            return f"sh{code}"
        else:
            return f"sz{code}"

    def _calculate_ma(self):
        self._ma5 = []
        self._ma10 = []
        self._ma20 = []
        
        closes = [d["close"] for d in self._data]
        
        for i in range(len(self._data)):
            if i >= 4:
                self._ma5.append(sum(closes[i-4:i+1]) / 5)
            else:
                self._ma5.append(None)
            
            if i >= 9:
                self._ma10.append(sum(closes[i-9:i+1]) / 10)
            else:
                self._ma10.append(None)
            
            if i >= 19:
                self._ma20.append(sum(closes[i-19:i+1]) / 20)
            else:
                self._ma20.append(None)

    def refresh(self):
        self._load_data()


class ChartArea(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = []
        self._ma5 = []
        self._ma10 = []
        self._ma20 = []
        self._code = ""
        self._name = ""
        self._error = None
        self.setMinimumHeight(250)

    def set_data(self, data, ma5, ma10, ma20, code, name):
        self._data = data
        self._ma5 = ma5
        self._ma10 = ma10
        self._ma20 = ma20
        self._code = code
        self._name = name
        self._error = None
        self.update()

    def set_error(self, error_msg):
        self._error = error_msg
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        rect = self.rect()
        
        bg_gradient = QLinearGradient(0, 0, 0, rect.height())
        bg_gradient.setColorAt(0, QColor(40, 40, 40, 200))
        bg_gradient.setColorAt(1, QColor(30, 30, 30, 200))
        painter.fillRect(rect, bg_gradient)
        
        if self._error:
            painter.setPen(QColor(255, 100, 100))
            painter.drawText(rect, Qt.AlignCenter, self._error)
            return
        
        if not self._data:
            painter.setPen(QColor(200, 200, 200))
            painter.drawText(rect, Qt.AlignCenter, "暂无数据")
            return
        
        margin_left = 55
        margin_right = 10
        margin_top = 10
        margin_bottom = 60
        
        chart_width = rect.width() - margin_left - margin_right
        chart_height = rect.height() - margin_top - margin_bottom
        
        prices = []
        volumes = []
        for d in self._data:
            prices.extend([d["high"], d["low"]])
            volumes.append(d["volume"])
        
        if not prices:
            return
        
        price_min = min(prices)
        price_max = max(prices)
        vol_max = max(volumes) if volumes else 1
        
        price_range = price_max - price_min
        if price_range == 0:
            price_range = 0.01
        
        data_count = len(self._data)
        candle_width = max(4, (chart_width - 10) / data_count)
        candle_gap = 2 if candle_width > 6 else 1
        
        painter.setPen(QColor(80, 80, 80, 100))
        for i in range(5):
            y = margin_top + i * (chart_height / 4)
            price = price_max - (price_range * i / 4)
            painter.drawLine(margin_left, int(y), rect.width() - margin_right, int(y))
            
            painter.setPen(QColor(180, 180, 180))
            painter.setFont(QFont("Microsoft YaHei", 8))
            painter.drawText(2, int(y) + 4, f"{price:.2f}")
            painter.setPen(QColor(80, 80, 80, 100))
        
        for i, d in enumerate(self._data):
            x = margin_left + i * (candle_width + candle_gap) + candle_width / 2
            
            if i % 5 == 0 or i == data_count - 1:
                date_str = d["date"][5:]
                painter.setPen(QColor(150, 150, 150))
                painter.drawText(int(x) - 15, rect.height() - margin_bottom + 20, date_str)
        
        vol_rect_top = rect.height() - margin_bottom
        vol_height = 45
        
        for i, d in enumerate(self._data):
            x = margin_left + i * (candle_width + candle_gap)
            w = candle_width
            
            is_red = d["close"] >= d["open"]
            
            vol_h = (d["volume"] / vol_max) * vol_height
            vol_x = x + candle_width / 4
            vol_w = candle_width / 2
            
            if is_red:
                painter.fillRect(int(vol_x), int(vol_rect_top + vol_height - vol_h), 
                                 int(vol_w), int(vol_h), QColor(192, 57, 43, 180))
            else:
                painter.fillRect(int(vol_x), int(vol_rect_top + vol_height - vol_h),
                                 int(vol_w), int(vol_h), QColor(39, 174, 96, 180))
        
        painter.drawLine(margin_left, vol_rect_top, rect.width() - margin_right, vol_rect_top)
        
        for i, d in enumerate(self._data):
            x = margin_left + i * (candle_width + candle_gap)
            
            open_p = d["open"]
            close_p = d["close"]
            high_p = d["high"]
            low_p = d["low"]
            
            y_open = margin_top + (price_max - open_p) / price_range * chart_height
            y_close = margin_top + (price_max - close_p) / price_range * chart_height
            y_high = margin_top + (price_max - high_p) / price_range * chart_height
            y_low = margin_top + (price_max - low_p) / price_range * chart_height
            
            is_red = close_p >= open_p
            
            if is_red:
                body_color = QColor(192, 57, 43)
                line_color = QColor(192, 57, 43)
            else:
                body_color = QColor(39, 174, 96)
                line_color = QColor(39, 174, 96)
            
            painter.setPen(QPen(line_color, 1))
            painter.drawLine(int(x + candle_width / 2), int(y_high),
                            int(x + candle_width / 2), int(y_low))
            
            body_top = min(y_open, y_close)
            body_height = abs(y_close - y_open)
            
            if is_red:
                painter.setPen(QPen(body_color, 1))
                painter.drawRect(int(x + candle_width * 0.1), int(body_top),
                                int(candle_width * 0.8), int(max(1, body_height)))
            else:
                painter.fillRect(int(x + candle_width * 0.1), int(body_top),
                                int(candle_width * 0.8), int(max(1, body_height)), body_color)
        
        painter.setPen(QPen(QColor(255, 200, 100), 1))
        for i in range(4, len(self._ma5)):
            if self._ma5[i] is not None and self._ma5[i-1] is not None:
                x1 = margin_left + (i-1) * (candle_width + candle_gap) + candle_width / 2
                y1 = margin_top + (price_max - self._ma5[i-1]) / price_range * chart_height
                x2 = margin_left + i * (candle_width + candle_gap) + candle_width / 2
                y2 = margin_top + (price_max - self._ma5[i]) / price_range * chart_height
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        
        painter.setPen(QPen(QColor(100, 200, 255), 1))
        for i in range(9, len(self._ma10)):
            if self._ma10[i] is not None and self._ma10[i-1] is not None:
                x1 = margin_left + (i-1) * (candle_width + candle_gap) + candle_width / 2
                y1 = margin_top + (price_max - self._ma10[i-1]) / price_range * chart_height
                x2 = margin_left + i * (candle_width + candle_gap) + candle_width / 2
                y2 = margin_top + (price_max - self._ma10[i]) / price_range * chart_height
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        
        painter.setPen(QPen(QColor(200, 150, 255), 1))
        for i in range(19, len(self._ma20)):
            if self._ma20[i] is not None and self._ma20[i-1] is not None:
                x1 = margin_left + (i-1) * (candle_width + candle_gap) + candle_width / 2
                y1 = margin_top + (price_max - self._ma20[i-1]) / price_range * chart_height
                x2 = margin_left + i * (candle_width + candle_gap) + candle_width / 2
                y2 = margin_top + (price_max - self._ma20[i]) / price_range * chart_height
                painter.drawLine(int(x1), int(y1), int(x2), int(y2))
        
        legend_y = rect.height() - margin_bottom + 2
        legend_spacing = 60
        legend_x = margin_left
        
        painter.setPen(QColor(255, 200, 100))
        painter.setFont(QFont("Microsoft YaHei", 8))
        painter.drawText(legend_x, legend_y, "MA5")
        legend_x += legend_spacing
        
        painter.setPen(QColor(100, 200, 255))
        painter.drawText(legend_x, legend_y, "MA10")
        legend_x += legend_spacing
        
        painter.setPen(QColor(200, 150, 255))
        painter.drawText(legend_x, legend_y, "MA20")
