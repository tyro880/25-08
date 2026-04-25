from PyQt5.QtCore import QObject, QTimer, pyqtSignal, QThread
from datetime import datetime, time
import threading
import random


class DataFetcher(QObject):
    data_updated = pyqtSignal(str, float, float, float, str)
    fetch_error = pyqtSignal(str)
    status_changed = pyqtSignal(str)

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._interval = 10000
        self._is_running = False
        self._is_paused = False
        self._stock_codes = []
        self._fetch_thread = None
        self._lock = threading.Lock()
        
        self._mock_prices = {}
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._do_fetch)
        
        self._load_stock_codes()

    def _load_stock_codes(self):
        stocks = self.settings.load_stocks()
        self._stock_codes = [s["code"] for s in stocks]
        self._init_mock_data()

    def _init_mock_data(self):
        for code in self._stock_codes:
            if code not in self._mock_prices:
                if code.startswith("6"):
                    base = random.uniform(10, 100)
                else:
                    base = random.uniform(5, 50)
                self._mock_prices[code] = {
                    "base": base,
                    "current": base,
                    "prev_close": base * (1 - random.uniform(-0.02, 0.02))
                }

    def start(self):
        self._is_running = True
        self._is_paused = False
        self._load_stock_codes()
        self._timer.start(self._interval)
        self.status_changed.emit("开始获取中...")

    def stop(self):
        self._is_running = False
        self._timer.stop()
        self.status_changed.emit("已停止")

    def pause(self, paused):
        self._is_paused = paused
        if paused:
            self.status_changed.emit("已暂停")
        else:
            self.status_changed.emit("恢复获取中...")

    def refresh_stocks(self):
        self._load_stock_codes()

    def set_interval(self, seconds):
        self._interval = seconds * 1000
        if self._timer.isActive():
            self._timer.start(self._interval)

    def _is_trading_time(self):
        now = datetime.now()
        weekday = now.weekday()
        
        if weekday >= 5:
            return False
        
        current_time = now.time()
        
        morning_start = time(9, 30)
        morning_end = time(11, 30)
        afternoon_start = time(13, 0)
        afternoon_end = time(15, 0)
        
        in_morning = morning_start <= current_time <= morning_end
        in_afternoon = afternoon_start <= current_time <= afternoon_end
        
        return in_morning or in_afternoon

    def _do_fetch(self):
        if not self._is_running or self._is_paused:
            return
        
        if not self._stock_codes:
            return
        
        is_trading = self._is_trading_time()
        
        if is_trading:
            self.status_changed.emit("获取中...")
            success_count = 0
            
            import akshare as ak
            
            for code in self._stock_codes:
                try:
                    symbol = self._format_symbol(code)
                    df = ak.stock_individual_info_em(symbol=symbol)
                    
                    if df is not None and not df.empty:
                        info_dict = dict(zip(df['item'], df['value']))
                        
                        price = self._safe_float(info_dict.get("现价", 0))
                        change = self._safe_float(info_dict.get("涨跌额", 0))
                        change_pct = self._safe_float(str(info_dict.get("涨跌幅", 0)).replace("%", ""))
                        volume = info_dict.get("成交量", "--")
                        
                        if volume != "--":
                            try:
                                volume = float(volume)
                                if volume >= 100000000:
                                    volume = f"{volume/100000000:.2f}亿"
                                elif volume >= 10000:
                                    volume = f"{volume/10000:.2f}万"
                            except:
                                pass
                        
                        self.data_updated.emit(code, price, change, change_pct, str(volume))
                        success_count += 1
                        
                except Exception as e:
                    self.fetch_error.emit(f"{code}: {str(e)[:50]}")
            
            if success_count == 0:
                self.status_changed.emit("网络异常，使用模拟数据")
                self._generate_mock_data()
        else:
            self.status_changed.emit("非交易时段，模拟数据")
            self._generate_mock_data()

    def _generate_mock_data(self):
        for code in self._stock_codes:
            if code not in self._mock_prices:
                self._init_mock_data()
            
            mock_data = self._mock_prices[code]
            
            change_pct = random.uniform(-1.5, 1.5)
            mock_data["current"] = mock_data["current"] * (1 + change_pct / 100)
            mock_data["current"] = max(mock_data["current"], 1.0)
            
            price = mock_data["current"]
            prev_close = mock_data["prev_close"]
            change = price - prev_close
            change_pct_real = (change / prev_close) * 100 if prev_close > 0 else 0
            
            volumes = [random.randint(10000, 10000000) for _ in range(1)]
            volume = volumes[0]
            if volume >= 100000000:
                volume_str = f"{volume/100000000:.2f}亿"
            elif volume >= 10000:
                volume_str = f"{volume/10000:.2f}万"
            else:
                volume_str = str(volume)
            
            self.data_updated.emit(code, price, change, change_pct_real, volume_str)

    def _format_symbol(self, code):
        if code.startswith("6"):
            return f"sh{code}"
        else:
            return f"sz{code}"

    def _safe_float(self, value, default=0.0):
        try:
            if value is None:
                return default
            s = str(value).strip()
            if s == "--" or s == "":
                return default
            return float(s)
        except (ValueError, TypeError):
            return default

    def fetch_once(self):
        self._do_fetch()

    def is_running(self):
        return self._is_running

    def is_paused(self):
        return self._is_paused
