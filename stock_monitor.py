import sys
import json
import os
import time
import threading
from datetime import datetime, time as dt_time
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView, QMenu,
    QAction, QSystemTrayIcon, QMessageBox, QInputDialog, QDialog,
    QFormLayout, QSpinBox, QCheckBox, QPushButton, QDialogButtonBox
)
from PyQt5.QtCore import Qt, QTimer, QPoint, QSize, pyqtSignal, QObject
from PyQt5.QtGui import QColor, QFont, QCursor, QIcon
import akshare as ak
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.dates as mdates
from matplotlib import rcParams

# 配置中文字体
rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
rcParams['axes.unicode_minus'] = False

# 配置文件路径
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".stock_monitor")
WATCHLIST_FILE = os.path.join(CONFIG_DIR, "watchlist.json")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

# 默认配置
DEFAULT_CONFIG = {
    "poll_interval": 10,
    "alert_threshold": 3,
    "auto_start": False,
    "window_width": 400,
    "window_height": 500,
    "kline_days": 30
}

DEFAULT_WATCHLIST = [
    {"code": "000001", "name": "平安银行", "market": "sz"},
    {"code": "600519", "name": "贵州茅台", "market": "sh"},
    {"code": "000858", "name": "五粮液", "market": "sz"}
]


class DataFetcher(QObject):
    """股票数据获取器"""
    data_updated = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self._cache = {}
        self._last_fetch = {}
    
    def get_realtime_quotes(self, stock_codes):
        """获取实时行情数据"""
        try:
            result = {}
            for code_info in stock_codes:
                code = code_info["code"]
                market = code_info.get("market", "sh")
                full_code = f"{market}{code}"
                
                try:
                    # 使用akshare获取实时行情
                    if market == "sh":
                        df = ak.stock_individual_info_em(symbol=code)
                        # 获取实时行情
                        quote_df = ak.stock_zh_a_spot_em()
                        stock_data = quote_df[quote_df['代码'] == code]
                    else:
                        quote_df = ak.stock_zh_a_spot_em()
                        stock_data = quote_df[quote_df['代码'] == code]
                    
                    if not stock_data.empty:
                        row = stock_data.iloc[0]
                        result[full_code] = {
                            "code": code,
                            "name": code_info.get("name", row.get('名称', '')),
                            "price": float(row.get('最新价', 0)),
                            "change": float(row.get('涨跌幅', 0)),
                            "change_amount": float(row.get('涨跌额', 0)),
                            "volume": float(row.get('成交量', 0)),
                            "turnover": float(row.get('成交额', 0)),
                            "high": float(row.get('最高', 0)),
                            "low": float(row.get('最低', 0)),
                            "open": float(row.get('今开', 0)),
                            "prev_close": float(row.get('昨收', 0)),
                            "fetch_time": datetime.now().isoformat()
                        }
                except Exception as e:
                    print(f"获取股票 {code} 数据失败: {e}")
                    continue
            
            self.data_updated.emit(result)
            return result
        except Exception as e:
            self.error_occurred.emit(str(e))
            return None
    
    def get_kline_data(self, code, days=30):
        """获取K线数据"""
        try:
            # 获取日K线数据
            df = ak.stock_zh_a_hist(symbol=code, period="daily", adjust="qfq")
            if df is None or df.empty:
                return None
            
            # 取最近n天的数据
            df = df.tail(days)
            df = df.sort_values('日期')
            
            return {
                "dates": df['日期'].tolist(),
                "opens": df['开盘'].tolist(),
                "highs": df['最高'].tolist(),
                "lows": df['最低'].tolist(),
                "closes": df['收盘'].tolist(),
                "volumes": df['成交量'].tolist()
            }
        except Exception as e:
            print(f"获取K线数据失败: {e}")
            return None


class WatchlistManager:
    """自选股管理器"""
    
    def __init__(self):
        self._ensure_dir()
        self.watchlist = self._load_watchlist()
        self.config = self._load_config()
    
    def _ensure_dir(self):
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)
    
    def _load_watchlist(self):
        if os.path.exists(WATCHLIST_FILE):
            try:
                with open(WATCHLIST_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return DEFAULT_WATCHLIST
        return DEFAULT_WATCHLIST
    
    def _save_watchlist(self):
        with open(WATCHLIST_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.watchlist, f, ensure_ascii=False, indent=2)
    
    def _load_config(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # 合并默认配置
                    for key, value in DEFAULT_CONFIG.items():
                        if key not in config:
                            config[key] = value
                    return config
            except:
                return DEFAULT_CONFIG.copy()
        return DEFAULT_CONFIG.copy()
    
    def _save_config(self):
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)
    
    def add_stock(self, code, name, market="sh"):
        """添加股票到自选股"""
        # 检查是否已存在
        for stock in self.watchlist:
            if stock["code"] == code:
                return False
        
        self.watchlist.append({
            "code": code,
            "name": name,
            "market": market
        })
        self._save_watchlist()
        return True
    
    def remove_stock(self, code):
        """从自选股移除股票"""
        for i, stock in enumerate(self.watchlist):
            if stock["code"] == code:
                del self.watchlist[i]
                self._save_watchlist()
                return True
        return False
    
    def get_watchlist(self):
        return self.watchlist
    
    def update_config(self, key, value):
        self.config[key] = value
        self._save_config()
    
    def get_config(self):
        return self.config


class KlineCanvas(FigureCanvas):
    """K线图画布"""
    
    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = self.fig.add_subplot(111)
        super().__init__(self.fig)
        self.fig.tight_layout()
    
    def plot_kline(self, data, stock_name):
        """绘制K线图"""
        self.axes.clear()
        
        if not data or not data.get('dates'):
            self.axes.text(0.5, 0.5, '暂无数据', transform=self.axes.transAxes,
                          ha='center', va='center', fontsize=12)
            self.draw()
            return
        
        dates = data['dates']
        opens = data['opens']
        highs = data['highs']
        lows = data['lows']
        closes = data['closes']
        
        # 绘制K线
        for i in range(len(dates)):
            open_price = opens[i]
            close_price = closes[i]
            high_price = highs[i]
            low_price = lows[i]
            
            # 确定颜色：涨红跌绿
            if close_price >= open_price:
                color = 'red'
            else:
                color = 'green'
            
            # 绘制实体
            self.axes.bar(i, abs(close_price - open_price), 
                         bottom=min(open_price, close_price),
                         color=color, width=0.6)
            
            # 绘制上下影线
            self.axes.plot([i, i], [low_price, high_price], color=color, linewidth=1)
        
        # 设置标题
        self.axes.set_title(f'{stock_name} - 最近{len(dates)}天K线', fontsize=12)
        self.axes.set_ylabel('价格 (元)')
        
        # 设置X轴标签
        tick_positions = range(0, len(dates), max(1, len(dates) // 5))
        self.axes.set_xticks(list(tick_positions))
        self.axes.set_xticklabels([dates[i].strftime('%m-%d') if hasattr(dates[i], 'strftime') else str(dates[i])[5:] 
                                   for i in tick_positions], rotation=45, ha='right')
        
        # 网格
        self.axes.grid(True, alpha=0.3)
        
        self.fig.tight_layout()
        self.draw()


class SettingsDialog(QDialog):
    """设置对话框"""
    
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("设置")
        self.setMinimumWidth(300)
        self._init_ui()
    
    def _init_ui(self):
        layout = QFormLayout(self)
        
        # 轮询间隔
        self.poll_interval = QSpinBox()
        self.poll_interval.setRange(5, 300)
        self.poll_interval.setValue(self.config.get("poll_interval", 10))
        self.poll_interval.setSuffix(" 秒")
        layout.addRow("数据刷新间隔:", self.poll_interval)
        
        # 提醒阈值
        self.alert_threshold = QSpinBox()
        self.alert_threshold.setRange(1, 20)
        self.alert_threshold.setValue(self.config.get("alert_threshold", 3))
        self.alert_threshold.setSuffix(" %")
        layout.addRow("异动提醒阈值:", self.alert_threshold)
        
        # K线天数
        self.kline_days = QSpinBox()
        self.kline_days.setRange(7, 120)
        self.kline_days.setValue(self.config.get("kline_days", 30))
        self.kline_days.setSuffix(" 天")
        layout.addRow("K线展示天数:", self.kline_days)
        
        # 开机自启
        self.auto_start = QCheckBox("开机自启")
        self.auto_start.setChecked(self.config.get("auto_start", False))
        layout.addRow(self.auto_start)
        
        # 按钮
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel,
            Qt.Horizontal, self
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def get_settings(self):
        return {
            "poll_interval": self.poll_interval.value(),
            "alert_threshold": self.alert_threshold.value(),
            "kline_days": self.kline_days.value(),
            "auto_start": self.auto_start.isChecked()
        }


class StockMonitorWindow(QMainWindow):
    """股票监控主窗口"""
    
    def __init__(self):
        super().__init__()
        self.watchlist_manager = WatchlistManager()
        self.data_fetcher = DataFetcher()
        
        # 窗口状态
        self._is_expanded = False
        self._hover_timer = QTimer()
        self._hover_timer.setSingleShot(True)
        self._hover_timer.timeout.connect(self._expand_window)
        
        self._leave_timer = QTimer()
        self._leave_timer.setSingleShot(True)
        self._leave_timer.timeout.connect(self._collapse_window)
        
        # 数据缓存
        self._stock_data = {}
        self._previous_prices = {}
        self._expanded_row = None
        
        # 定时器
        self._poll_timer = QTimer()
        self._poll_timer.timeout.connect(self._poll_data)
        
        self._init_ui()
        self._setup_tray()
        self._start_polling()
        
        # 初始加载数据
        self._poll_data()
    
    def _init_ui(self):
        """初始化UI"""
        self.setWindowTitle("股票监控")
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        
        # 获取配置
        config = self.watchlist_manager.get_config()
        self._window_width = config.get("window_width", 400)
        self._collapsed_height = 5
        self._expanded_height = config.get("window_height", 500)
        
        # 设置初始位置（屏幕顶部中央）
        screen = QApplication.primaryScreen().geometry()
        self._normal_width = self._window_width
        self.setGeometry(
            (screen.width() - self._normal_width) // 2,
            0,
            self._normal_width,
            self._collapsed_height
        )
        
        # 中央部件
        central_widget = QWidget()
        central_widget.setStyleSheet("""
            QWidget {
                background-color: #2b2b2b;
                color: #ffffff;
                border-radius: 5px;
            }
        """)
        self.setCentralWidget(central_widget)
        
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(5)
        
        # 标题栏
        title_bar = QWidget()
        title_bar.setMaximumHeight(30)
        title_bar.setStyleSheet("""
            QWidget {
                background-color: #1e1e1e;
                border-radius: 3px;
            }
        """)
        title_layout = QHBoxLayout(title_bar)
        title_layout.setContentsMargins(10, 5, 10, 5)
        
        title_label = QLabel("股票监控")
        title_label.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
        title_layout.addWidget(title_label)
        
        title_layout.addStretch()
        
        # 最小化按钮
        min_btn = QPushButton("—")
        min_btn.setFixedSize(25, 20)
        min_btn.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3a;
                color: #ffffff;
                border: none;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #4a4a4a;
            }
        """)
        min_btn.clicked.connect(self._minimize_to_tray)
        title_layout.addWidget(min_btn)
        
        # 关闭按钮
        close_btn = QPushButton("×")
        close_btn.setFixedSize(25, 20)
        close_btn.setStyleSheet("""
            QPushButton {
                background-color: #3a3a3a;
                color: #ffffff;
                border: none;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #e74c3c;
            }
        """)
        close_btn.clicked.connect(self._close_application)
        title_layout.addWidget(close_btn)
        
        layout.addWidget(title_bar)
        
        # 股票表格
        self.stock_table = QTableWidget()
        self.stock_table.setColumnCount(5)
        self.stock_table.setHorizontalHeaderLabels(["股票名称", "当前价", "涨跌幅", "成交量", "操作"])
        self.stock_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.stock_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Fixed)
        self.stock_table.setColumnWidth(4, 60)
        self.stock_table.verticalHeader().setVisible(False)
        self.stock_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.stock_table.setSelectionMode(QTableWidget.SingleSelection)
        self.stock_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stock_table.setAlternatingRowColors(True)
        self.stock_table.setStyleSheet("""
            QTableWidget {
                background-color: #2b2b2b;
                color: #ffffff;
                border: none;
                gridline-color: #3a3a3a;
            }
            QTableWidget::item {
                padding: 5px;
            }
            QTableWidget::item:selected {
                background-color: #3a3a3a;
            }
            QHeaderView::section {
                background-color: #1e1e1e;
                color: #ffffff;
                padding: 5px;
                border: none;
                font-weight: bold;
            }
            QScrollBar:vertical {
                background-color: #2b2b2b;
                width: 10px;
            }
            QScrollBar::handle:vertical {
                background-color: #4a4a4a;
                border-radius: 5px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        
        # 双击事件
        self.stock_table.itemDoubleClicked.connect(self._on_item_double_clicked)
        
        # 右键菜单
        self.stock_table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.stock_table.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self.stock_table)
        
        # K线图区域（初始隐藏）
        self.kline_widget = QWidget()
        kline_layout = QVBoxLayout(self.kline_widget)
        kline_layout.setContentsMargins(0, 0, 0, 0)
        
        self.kline_canvas = KlineCanvas(self, width=5, height=3, dpi=100)
        kline_layout.addWidget(self.kline_canvas)
        
        self.kline_widget.hide()
        layout.addWidget(self.kline_widget)
        
        # 状态栏
        status_bar = QWidget()
        status_bar.setMaximumHeight(25)
        status_layout = QHBoxLayout(status_bar)
        status_layout.setContentsMargins(5, 2, 5, 2)
        
        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet("color: #888888; font-size: 11px;")
        status_layout.addWidget(self.status_label)
        
        status_layout.addStretch()
        
        self.update_time_label = QLabel("")
        self.update_time_label.setStyleSheet("color: #888888; font-size: 11px;")
        status_layout.addWidget(self.update_time_label)
        
        layout.addWidget(status_bar)
    
    def _setup_tray(self):
        """设置系统托盘"""
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(self.style().standardIcon(self.style().SP_ComputerIcon))
        
        # 托盘菜单
        tray_menu = QMenu()
        
        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self._show_window)
        tray_menu.addAction(show_action)
        
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self._show_settings)
        tray_menu.addAction(settings_action)
        
        add_stock_action = QAction("添加股票", self)
        add_stock_action.triggered.connect(self._add_stock_dialog)
        tray_menu.addAction(add_stock_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._close_application)
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._tray_icon_activated)
        self.tray_icon.show()
    
    def _tray_icon_activated(self, reason):
        """托盘图标激活"""
        if reason == QSystemTrayIcon.DoubleClick:
            self._show_window()
    
    def _show_window(self):
        """显示窗口"""
        self.show()
        self.raise_()
        self.activateWindow()
    
    def _minimize_to_tray(self):
        """最小化到托盘"""
        self.hide()
        self.tray_icon.showMessage("股票监控", "已最小化到系统托盘", QSystemTrayIcon.Information, 2000)
    
    def _close_application(self):
        """关闭应用"""
        self._poll_timer.stop()
        self.tray_icon.hide()
        QApplication.quit()
    
    def _expand_window(self):
        """展开窗口"""
        if self._is_expanded:
            return
        
        self._is_expanded = True
        screen = QApplication.primaryScreen().geometry()
        
        # 动画展开
        current_geometry = self.geometry()
        target_height = self._expanded_height
        
        self.setGeometry(
            current_geometry.x(),
            0,
            current_geometry.width(),
            target_height
        )
    
    def _collapse_window(self):
        """收起窗口"""
        if not self._is_expanded:
            return
        
        # 检查鼠标是否还在窗口内
        if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            return
        
        self._is_expanded = False
        current_geometry = self.geometry()
        
        self.setGeometry(
            current_geometry.x(),
            0,
            current_geometry.width(),
            self._collapsed_height
        )
    
    def enterEvent(self, event):
        """鼠标进入窗口"""
        self._leave_timer.stop()
        if not self._is_expanded:
            self._hover_timer.start(200)  # 200ms延迟展开
        super().enterEvent(event)
    
    def leaveEvent(self, event):
        """鼠标离开窗口"""
        self._hover_timer.stop()
        if self._is_expanded:
            self._leave_timer.start(500)  # 500ms延迟收起
        super().leaveEvent(event)
    
    def _start_polling(self):
        """开始轮询数据"""
        config = self.watchlist_manager.get_config()
        interval = config.get("poll_interval", 10) * 1000
        self._poll_timer.start(interval)
    
    def _is_trading_time(self):
        """检查是否为交易时间"""
        now = datetime.now()
        current_time = now.time()
        
        # 检查是否为工作日（周一到周五）
        if now.weekday() >= 5:
            return False
        
        # 早盘：9:30-11:30
        morning_start = dt_time(9, 30)
        morning_end = dt_time(11, 30)
        
        # 午盘：13:00-15:00
        afternoon_start = dt_time(13, 0)
        afternoon_end = dt_time(15, 0)
        
        is_morning = morning_start <= current_time <= morning_end
        is_afternoon = afternoon_start <= current_time <= afternoon_end
        
        return is_morning or is_afternoon
    
    def _poll_data(self):
        """轮询数据"""
        # 非交易时段暂停
        if not self._is_trading_time():
            self.status_label.setText("非交易时段，暂停更新")
            return
        
        watchlist = self.watchlist_manager.get_watchlist()
        if not watchlist:
            self.status_label.setText("暂无自选股")
            return
        
        self.status_label.setText("正在刷新数据...")
        
        # 在后台线程获取数据
        def fetch_data():
            try:
                result = self.data_fetcher.get_realtime_quotes(watchlist)
                # 回到主线程更新UI
                QTimer.singleShot(0, lambda: self._update_stock_data(result))
            except Exception as e:
                print(f"获取数据失败: {e}")
                self.status_label.setText(f"获取数据失败: {str(e)}")
        
        thread = threading.Thread(target=fetch_data)
        thread.daemon = True
        thread.start()
    
    def _update_stock_data(self, data):
        """更新股票数据"""
        if not data:
            self.status_label.setText("暂无数据")
            return
        
        self._stock_data = data
        
        # 检查价格异动
        self._check_price_alerts(data)
        
        # 更新表格
        self._refresh_table()
        
        # 更新状态
        now = datetime.now().strftime("%H:%M:%S")
        self.update_time_label.setText(f"最后更新: {now}")
        self.status_label.setText(f"已更新 {len(data)} 只股票")
    
    def _check_price_alerts(self, current_data):
        """检查价格异动"""
        config = self.watchlist_manager.get_config()
        threshold = config.get("alert_threshold", 3)
        
        for full_code, stock_info in current_data.items():
            code = stock_info["code"]
            name = stock_info["name"]
            current_change = stock_info["change"]
            current_price = stock_info["price"]
            
            # 检查涨跌幅是否超过阈值
            if abs(current_change) >= threshold:
                # 检查是否已经提醒过（避免重复提醒）
                alert_key = f"{code}_{current_change:.2f}"
                if not hasattr(self, '_alerted_stocks'):
                    self._alerted_stocks = set()
                
                if alert_key not in self._alerted_stocks:
                    self._alerted_stocks.add(alert_key)
                    self._show_alert(name, code, current_change, current_price)
            
            # 清理过期的提醒记录（保留最近100个）
            if hasattr(self, '_alerted_stocks') and len(self._alerted_stocks) > 100:
                self._alerted_stocks = set(list(self._alerted_stocks)[-50:])
    
    def _show_alert(self, name, code, change, price):
        """显示异动提醒"""
        direction = "上涨" if change > 0 else "下跌"
        abs_change = abs(change)
        
        message = f"{name} ({code})\n当前价: {price:.2f}元\n{direction}: {abs_change:.2f}%"
        
        # 显示托盘提示
        if self.tray_icon:
            self.tray_icon.showMessage(
                f"价格异动提醒 - {name}",
                message,
                QSystemTrayIcon.Warning,
                5000
            )
        
        # 播放提示音（使用系统默认提示音）
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except:
            pass
    
    def _refresh_table(self):
        """刷新股票表格"""
        watchlist = self.watchlist_manager.get_watchlist()
        self.stock_table.setRowCount(len(watchlist))
        
        for row, stock_info in enumerate(watchlist):
            code = stock_info["code"]
            market = stock_info.get("market", "sh")
            full_code = f"{market}{code}"
            
            stock_data = self._stock_data.get(full_code, {})
            
            # 股票名称
            name_item = QTableWidgetItem(stock_info.get("name", code))
            name_item.setData(Qt.UserRole, {"code": code, "market": market, "name": stock_info.get("name")})
            self.stock_table.setItem(row, 0, name_item)
            
            # 当前价
            price = stock_data.get("price", 0)
            price_item = QTableWidgetItem(f"{price:.2f}" if price > 0 else "--")
            self.stock_table.setItem(row, 1, price_item)
            
            # 涨跌幅
            change = stock_data.get("change", 0)
            change_item = QTableWidgetItem(f"{change:+.2f}%" if change != 0 else "--")
            
            # 设置颜色：涨红跌绿
            if change > 0:
                change_item.setForeground(QColor(255, 80, 80))  # 红色
            elif change < 0:
                change_item.setForeground(QColor(80, 255, 80))  # 绿色
            
            self.stock_table.setItem(row, 2, change_item)
            
            # 成交量
            volume = stock_data.get("volume", 0)
            volume_text = self._format_volume(volume)
            volume_item = QTableWidgetItem(volume_text)
            self.stock_table.setItem(row, 3, volume_item)
            
            # 操作按钮
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(5, 2, 5, 2)
            
            del_btn = QPushButton("删除")
            del_btn.setFixedSize(50, 22)
            del_btn.setStyleSheet("""
                QPushButton {
                    background-color: #e74c3c;
                    color: white;
                    border: none;
                    border-radius: 3px;
                    font-size: 11px;
                }
                QPushButton:hover {
                    background-color: #c0392b;
                }
            """)
            del_btn.clicked.connect(lambda checked, c=code: self._remove_stock(c))
            action_layout.addWidget(del_btn)
            
            self.stock_table.setCellWidget(row, 4, action_widget)
        
        # 调整行高
        self.stock_table.resizeRowsToContents()
    
    def _format_volume(self, volume):
        """格式化成交量"""
        if volume >= 100000000:
            return f"{volume/100000000:.2f}亿"
        elif volume >= 10000:
            return f"{volume/10000:.2f}万"
        else:
            return str(int(volume))
    
    def _on_item_double_clicked(self, item):
        """双击事件处理"""
        row = item.row()
        item_data = self.stock_table.item(row, 0).data(Qt.UserRole)
        code = item_data["code"]
        name = item_data["name"]
        
        # 切换K线图显示
        if self._expanded_row == row:
            # 收起K线图
            self.kline_widget.hide()
            self._expanded_row = None
        else:
            # 展开K线图
            self._show_kline(code, name)
            self._expanded_row = row
    
    def _show_kline(self, code, name):
        """显示K线图"""
        config = self.watchlist_manager.get_config()
        days = config.get("kline_days", 30)
        
        # 在后台线程获取K线数据
        def fetch_kline():
            try:
                kline_data = self.data_fetcher.get_kline_data(code, days)
                # 回到主线程更新UI
                QTimer.singleShot(0, lambda: self._update_kline_ui(kline_data, name))
            except Exception as e:
                print(f"获取K线数据失败: {e}")
                self.status_label.setText(f"获取K线数据失败: {str(e)}")
        
        thread = threading.Thread(target=fetch_kline)
        thread.daemon = True
        thread.start()
        
        # 显示K线区域
        self.kline_widget.show()
    
    def _update_kline_ui(self, kline_data, stock_name):
        """更新K线UI"""
        if kline_data:
            self.kline_canvas.plot_kline(kline_data, stock_name)
        else:
            self.kline_canvas.axes.clear()
            self.kline_canvas.axes.text(0.5, 0.5, '暂无K线数据', 
                                        transform=self.kline_canvas.axes.transAxes,
                                        ha='center', va='center', fontsize=12)
            self.kline_canvas.draw()
    
    def _show_context_menu(self, position):
        """显示右键菜单"""
        menu = QMenu()
        
        add_action = QAction("添加股票", self)
        add_action.triggered.connect(self._add_stock_dialog)
        menu.addAction(add_action)
        
        # 如果点击了某一行，显示删除选项
        item = self.stock_table.itemAt(position)
        if item:
            row = item.row()
            item_data = self.stock_table.item(row, 0).data(Qt.UserRole)
            code = item_data["code"]
            name = item_data["name"]
            
            menu.addSeparator()
            
            remove_action = QAction(f"删除 {name}", self)
            remove_action.triggered.connect(lambda: self._remove_stock(code))
            menu.addAction(remove_action)
            
            refresh_action = QAction("刷新数据", self)
            refresh_action.triggered.connect(self._poll_data)
            menu.addAction(refresh_action)
        
        menu.addSeparator()
        
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self._show_settings)
        menu.addAction(settings_action)
        
        menu.exec_(self.stock_table.viewport().mapToGlobal(position))
    
    def _add_stock_dialog(self):
        """添加股票对话框"""
        code, ok = QInputDialog.getText(self, "添加股票", "请输入股票代码（如：000001）:")
        if not ok or not code.strip():
            return
        
        code = code.strip()
        
        # 简单的市场判断
        if code.startswith("6"):
            market = "sh"
        else:
            market = "sz"
        
        # 尝试获取股票名称
        try:
            # 使用akshare获取股票信息
            quote_df = ak.stock_zh_a_spot_em()
            stock_data = quote_df[quote_df['代码'] == code]
            
            if not stock_data.empty:
                name = stock_data.iloc[0]['名称']
            else:
                name, ok = QInputDialog.getText(self, "输入股票名称", f"请输入股票 {code} 的名称:")
                if not ok or not name.strip():
                    return
                name = name.strip()
        except:
            name, ok = QInputDialog.getText(self, "输入股票名称", f"请输入股票 {code} 的名称:")
            if not ok or not name.strip():
                return
            name = name.strip()
        
        # 添加到自选股
        if self.watchlist_manager.add_stock(code, name, market):
            self._poll_data()  # 立即刷新数据
            QMessageBox.information(self, "成功", f"已添加 {name} ({code}) 到自选股")
        else:
            QMessageBox.warning(self, "提示", f"股票 {code} 已在自选股列表中")
    
    def _remove_stock(self, code):
        """删除股票"""
        watchlist = self.watchlist_manager.get_watchlist()
        stock_info = next((s for s in watchlist if s["code"] == code), None)
        
        if stock_info:
            reply = QMessageBox.question(
                self, "确认删除",
                f"确定要删除 {stock_info.get('name', code)} 吗？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No
            )
            
            if reply == QMessageBox.Yes:
                self.watchlist_manager.remove_stock(code)
                self._refresh_table()
                QMessageBox.information(self, "成功", "已从自选股中移除")
    
    def _show_settings(self):
        """显示设置对话框"""
        config = self.watchlist_manager.get_config()
        dialog = SettingsDialog(config, self)
        
        if dialog.exec_() == QDialog.Accepted:
            new_settings = dialog.get_settings()
            
            # 更新配置
            for key, value in new_settings.items():
                self.watchlist_manager.update_config(key, value)
            
            # 重启轮询定时器
            self._poll_timer.stop()
            self._start_polling()
            
            QMessageBox.information(self, "成功", "设置已保存")
    
    def closeEvent(self, event):
        """窗口关闭事件"""
        event.ignore()
        self._minimize_to_tray()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    
    window = StockMonitorWindow()
    window.show()
    
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()