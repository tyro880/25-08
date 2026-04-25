import sys
from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import Qt, QTimer

from settings import Settings
from main_window import MainWindow
from stock_list import StockListWidget
from mini_chart import MiniChartWidget
from tray_icon import TrayIcon
from data_fetcher import DataFetcher
from alert_engine import AlertEngine, AlertPopup, SoundPlayer


class StockMonitorApp:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.app.setQuitOnLastWindowClosed(False)
        
        self.settings = Settings()
        
        self._init_components()
        self._connect_signals()
        self._startup()

    def _init_components(self):
        self.main_window = MainWindow()
        
        self.stock_list = StockListWidget(self.settings)
        self.main_window.set_content_widget(self.stock_list)
        
        self.chart_widget = None
        
        self.tray_icon = TrayIcon(self.settings)
        
        self.data_fetcher = DataFetcher(self.settings)
        
        self.alert_engine = AlertEngine(self.settings)
        self.alert_popup = AlertPopup()
        self.sound_player = SoundPlayer()

    def _connect_signals(self):
        self.tray_icon.show_window.connect(self._on_show_window)
        self.tray_icon.pause_fetching.connect(self._on_pause_toggle)
        self.tray_icon.pause_alert.connect(self._on_pause_alert_toggle)
        self.tray_icon.quit_app.connect(self._on_quit)
        
        self.stock_list.stock_double_clicked.connect(self._on_stock_double_clicked)
        self.stock_list.stocks_changed.connect(self._on_stocks_changed)
        
        self.data_fetcher.data_updated.connect(self._on_data_updated)
        self.data_fetcher.fetch_error.connect(self._on_fetch_error)
        self.data_fetcher.status_changed.connect(self._on_status_changed)
        
        self.alert_engine.alert_triggered.connect(self._on_alert)
        self.alert_engine.sound_alert.connect(self.sound_player.play_alert)

    def _startup(self):
        self.main_window.show()
        
        if self.tray_icon.isSystemTrayAvailable():
            self.tray_icon.show()
        
        self.data_fetcher.start()
        
        QTimer.singleShot(100, self.data_fetcher.fetch_once)

    def _on_show_window(self):
        self.main_window.show()
        self.main_window.raise_()
        self.main_window.activateWindow()
        self.main_window.force_show()

    def _on_pause_toggle(self, paused):
        self.data_fetcher.pause(paused)

    def _on_pause_alert_toggle(self, paused):
        self.alert_engine.enable(not paused)

    def _on_quit(self):
        reply = QMessageBox.question(
            None, "确认退出", "确定要退出股票监控吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self.data_fetcher.stop()
            QApplication.quit()

    def _on_stock_double_clicked(self, code):
        if self.chart_widget and self.chart_widget.get_current_code() == code:
            return
        
        stock_info = self.stock_list.get_stock_info(code)
        name = stock_info.get("name", code)
        
        if self.chart_widget:
            self.chart_widget.setParent(None)
            self.chart_widget.deleteLater()
        
        self.chart_widget = MiniChartWidget()
        self.chart_widget.set_stock(code, name)
        self.chart_widget.closed.connect(self._on_chart_closed)
        
        self.main_window.set_content_widget(self.chart_widget)

    def _on_chart_closed(self):
        if self.chart_widget:
            self.chart_widget.setParent(None)
            self.chart_widget.deleteLater()
            self.chart_widget = None
        
        self.main_window.set_content_widget(self.stock_list)

    def _on_stocks_changed(self):
        self.data_fetcher.refresh_stocks()
        self.data_fetcher.fetch_once()

    def _on_data_updated(self, code, price, change, change_pct, volume):
        self.stock_list.update_stock_data(code, price, change, change_pct, volume)
        
        stock_info = self.stock_list.get_stock_info(code)
        name = stock_info.get("name", code)
        
        try:
            current_price = float(price) if isinstance(price, (int, float)) else float(price)
            self.alert_engine.update_price(code, name, current_price)
        except (ValueError, TypeError):
            pass

    def _on_fetch_error(self, error_msg):
        pass

    def _on_status_changed(self, status):
        self.stock_list.set_status(status)

    def _on_alert(self, code, message, change_pct):
        stock_info = self.stock_list.get_stock_info(code)
        name = stock_info.get("name", code)
        
        if self.tray_icon.isSystemTrayAvailable():
            from PyQt5.QtWidgets import QSystemTrayIcon
            icon_type = QSystemTrayIcon.Warning if change_pct > 0 else QSystemTrayIcon.Information
            self.tray_icon.show_message("股票异动", message, icon_type)
        
        self.alert_popup.show_alert(f"{code} {name} 异动提醒", message, change_pct)

    def run(self):
        sys.exit(self.app.exec_())


def main():
    monitor = StockMonitorApp()
    monitor.run()


if __name__ == "__main__":
    main()
