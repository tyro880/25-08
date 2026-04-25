from PyQt5.QtWidgets import (
    QWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QMenu, QAction, QInputDialog, QMessageBox, QHeaderView, QHBoxLayout, QLabel
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QColor, QFont, QCursor


class StockListWidget(QWidget):
    stock_double_clicked = pyqtSignal(str)
    stocks_changed = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._stocks = {}
        self._init_ui()
        self._load_stocks()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 5, 0, 0)
        layout.setSpacing(5)
        
        header_layout = QHBoxLayout()
        title_label = QLabel("自选股")
        title_label.setStyleSheet("""
            QLabel {
                color: #ffffff;
                font-size: 14px;
                font-weight: bold;
            }
        """)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet("""
            QLabel {
                color: #aaaaaa;
                font-size: 11px;
            }
        """)
        header_layout.addWidget(self._status_label)
        
        layout.addLayout(header_layout)
        
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(["代码", "名称", "现价", "涨跌幅", "涨跌", "成交量"])
        self._table.verticalHeader().setDefaultSectionSize(24)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QTableWidget.SingleSelection)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setContextMenuPolicy(Qt.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_context_menu)
        self._table.itemDoubleClicked.connect(self._on_double_clicked)
        self._table.setMouseTracking(True)
        
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        
        self._table.setColumnWidth(0, 70)
        self._table.setColumnWidth(2, 70)
        self._table.setColumnWidth(3, 70)
        self._table.setColumnWidth(4, 70)
        self._table.setColumnWidth(5, 80)
        
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: transparent;
                border: none;
                gridline-color: rgba(80, 80, 80, 100);
                selection-background-color: rgba(60, 60, 60, 200);
                color: #ffffff;
            }
            QTableWidget::item {
                padding: 2px 5px;
            }
            QHeaderView::section {
                background-color: rgba(50, 50, 50, 200);
                color: #ffffff;
                font-weight: bold;
                border: none;
                border-bottom: 1px solid rgba(80, 80, 80, 150);
                padding: 4px;
            }
            QTableWidget QTableCornerButton::section {
                background-color: rgba(50, 50, 50, 200);
                border: none;
            }
            QScrollBar:vertical {
                background-color: rgba(40, 40, 40, 200);
                width: 12px;
                border-radius: 6px;
            }
            QScrollBar::handle:vertical {
                background-color: rgba(100, 100, 100, 200);
                border-radius: 6px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)
        
        layout.addWidget(self._table)

    def _load_stocks(self):
        self._stocks = {}
        stocks_list = self.settings.load_stocks()
        for stock in stocks_list:
            code = stock["code"]
            self._stocks[code] = {
                "code": code,
                "name": stock.get("name", code),
                "price": "--",
                "change": "--",
                "change_pct": "--",
                "volume": "--",
                "prev_price": None,
                "five_min_prices": [],
            }
        self._refresh_table()

    def _refresh_table(self):
        self._table.setRowCount(len(self._stocks))
        for row, (code, data) in enumerate(self._stocks.items()):
            code_item = QTableWidgetItem(data["code"])
            code_item.setTextAlignment(Qt.AlignCenter | Qt.AlignVCenter)
            self._table.setItem(row, 0, code_item)
            
            name_item = QTableWidgetItem(data["name"])
            name_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self._table.setItem(row, 1, name_item)
            
            price_item = QTableWidgetItem(data["price"])
            price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 2, price_item)
            
            change_pct_item = QTableWidgetItem(data["change_pct"])
            change_pct_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 3, change_pct_item)
            
            change_item = QTableWidgetItem(data["change"])
            change_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 4, change_item)
            
            volume_item = QTableWidgetItem(data["volume"])
            volume_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self._table.setItem(row, 5, volume_item)
            
            self._apply_color(row, data)

    def _apply_color(self, row, data):
        change_pct = data.get("change_pct", "--")
        if change_pct == "--":
            color = QColor("#ffffff")
        elif change_pct.startswith("+") or (isinstance(change_pct, str) and "-" not in change_pct and float(change_pct.replace("%", "")) > 0):
            color = QColor("#ff5555")
        elif change_pct.startswith("-"):
            color = QColor("#55ff55")
        else:
            try:
                pct = float(change_pct.replace("%", ""))
                if pct > 0:
                    color = QColor("#ff5555")
                elif pct < 0:
                    color = QColor("#55ff55")
                else:
                    color = QColor("#ffffff")
            except ValueError:
                color = QColor("#ffffff")
        
        for col in range(self._table.columnCount()):
            item = self._table.item(row, col)
            if item:
                item.setForeground(color)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: rgba(40, 40, 40, 240);
                border: 1px solid rgba(80, 80, 80, 150);
                border-radius: 4px;
            }
            QMenu::item {
                color: #ffffff;
                padding: 6px 25px;
                border-radius: 2px;
            }
            QMenu::item:selected {
                background-color: rgba(60, 60, 60, 200);
            }
        """)
        
        add_action = QAction("添加自选股", self)
        add_action.triggered.connect(self._add_stock)
        menu.addAction(add_action)
        
        item = self._table.itemAt(pos)
        if item:
            menu.addSeparator()
            edit_action = QAction("修改名称", self)
            edit_action.triggered.connect(lambda: self._edit_stock(item.row()))
            menu.addAction(edit_action)
            
            remove_action = QAction("删除自选股", self)
            remove_action.triggered.connect(lambda: self._remove_stock(item.row()))
            menu.addAction(remove_action)
        
        menu.exec_(self._table.viewport().mapToGlobal(pos))

    def _add_stock(self):
        code, ok = QInputDialog.getText(self, "添加自选股", "请输入股票代码:")
        if ok and code.strip():
            code = code.strip().upper()
            if self.settings.add_stock(code):
                self._load_stocks()
                self.stocks_changed.emit()
            else:
                QMessageBox.information(self, "提示", "该股票已存在！")

    def _edit_stock(self, row):
        code = self._table.item(row, 0).text()
        current_name = self._table.item(row, 1).text()
        
        name, ok = QInputDialog.getText(self, "修改股票名称", "请输入新名称:", text=current_name)
        if ok and name.strip():
            if self.settings.update_stock(code, name.strip()):
                self._load_stocks()
                self.stocks_changed.emit()

    def _remove_stock(self, row):
        code = self._table.item(row, 0).text()
        name = self._table.item(row, 1).text()
        
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除 {code} {name} 吗？",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.settings.remove_stock(code)
            self._load_stocks()
            self.stocks_changed.emit()

    def _on_double_clicked(self, item):
        row = item.row()
        code = self._table.item(row, 0).text()
        self.stock_double_clicked.emit(code)

    def update_stock_data(self, code, price, change, change_pct, volume):
        if code in self._stocks:
            stock = self._stocks[code]
            prev_price = stock.get("price")
            
            if prev_price and prev_price != "--":
                try:
                    stock["prev_price"] = float(prev_price)
                except ValueError:
                    pass
            
            stock["price"] = f"{float(price):.2f}" if isinstance(price, (int, float)) else price
            stock["change"] = f"{float(change):+.2f}" if isinstance(change, (int, float)) else change
            stock["change_pct"] = f"{float(change_pct):+.2f}%" if isinstance(change_pct, (int, float)) else change_pct
            stock["volume"] = volume
            
            try:
                current_price = float(stock["price"])
                prices = stock.setdefault("five_min_prices", [])
                prices.append({"time": self._get_timestamp(), "price": current_price})
                while len(prices) > 300:
                    prices.pop(0)
            except ValueError:
                pass
            
            self._refresh_table()

    def _get_timestamp(self):
        from datetime import datetime
        return datetime.now()

    def get_stock_info(self, code):
        return self._stocks.get(code, {})

    def get_all_stocks(self):
        return list(self._stocks.keys())

    def set_status(self, text):
        self._status_label.setText(text)

    def reload_stocks(self):
        self._load_stocks()
