from PyQt5.QtWidgets import (
    QWidget, QTableWidget, QTableWidgetItem, QVBoxLayout,
    QMenu, QAction, QInputDialog, QMessageBox, QHeaderView, QHBoxLayout, QLabel, QStyledItemDelegate
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer, QPoint
from PyQt5.QtGui import QColor, QFont, QCursor, QPainter


class HoverDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover_row = -1
        self._hover_color = QColor(80, 80, 80, 80)

    def set_hover_row(self, row):
        self._hover_row = row

    def paint(self, painter, option, index):
        if index.row() == self._hover_row:
            painter.save()
            painter.fillRect(option.rect, self._hover_color)
            painter.restore()
        super().paint(painter, option, index)


class StockListWidget(QWidget):
    stock_double_clicked = pyqtSignal(str)
    stocks_changed = pyqtSignal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._stocks = {}
        self._hover_row = -1
        self._init_ui()
        self._load_stocks()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(8)
        
        header_layout = QHBoxLayout()
        title_label = QLabel("自选股")
        title_label.setStyleSheet("""
            QLabel {
                color: #e0e0e0;
                font-size: 15px;
                font-weight: bold;
                padding: 0px;
            }
        """)
        header_layout.addWidget(title_label)
        header_layout.addStretch()
        
        self._status_label = QLabel("就绪")
        self._status_label.setStyleSheet("""
            QLabel {
                color: #c0c0c0;
                font-size: 13px;
                font-weight: bold;
                padding: 0px;
            }
        """)
        header_layout.addWidget(self._status_label)
        
        layout.addLayout(header_layout)
        
        self._table = QTableWidget()
        self._table.setColumnCount(6)
        self._table.setHorizontalHeaderLabels(["代码", "名称", "现价", "涨跌幅", "涨跌", "成交量"])
        
        self._table.verticalHeader().setDefaultSectionSize(34)
        self._table.verticalHeader().setVisible(False)
        
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QTableWidget.SingleSelection)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.setContextMenuPolicy(Qt.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._show_context_menu)
        self._table.itemDoubleClicked.connect(self._on_double_clicked)
        self._table.setMouseTracking(True)
        
        self._hover_delegate = HoverDelegate(self._table)
        self._table.setItemDelegate(self._hover_delegate)
        
        self._table.viewport().installEventFilter(self)
        
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Fixed)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.Fixed)
        header.setSectionResizeMode(3, QHeaderView.Fixed)
        header.setSectionResizeMode(4, QHeaderView.Fixed)
        header.setSectionResizeMode(5, QHeaderView.Fixed)
        
        self._table.setColumnWidth(0, 75)
        self._table.setColumnWidth(2, 75)
        self._table.setColumnWidth(3, 75)
        self._table.setColumnWidth(4, 75)
        self._table.setColumnWidth(5, 85)
        
        self._table.setStyleSheet("""
            QTableWidget {
                background-color: transparent;
                border: none;
                gridline-color: rgba(60, 60, 60, 80);
                selection-background-color: rgba(70, 70, 70, 150);
                selection-color: #e0e0e0;
                color: #e0e0e0;
                outline: none;
            }
            QTableWidget::item {
                padding: 8px 10px;
            }
            QTableWidget::item:selected {
                background-color: rgba(70, 70, 70, 150);
            }
            QHeaderView::section {
                background-color: rgba(45, 45, 45, 220);
                color: #d0d0d0;
                font-weight: bold;
                font-size: 13px;
                border: none;
                border-bottom: 1px solid rgba(80, 80, 80, 120);
                padding: 8px 5px;
            }
            QTableWidget QTableCornerButton::section {
                background-color: rgba(45, 45, 45, 220);
                border: none;
            }
            QScrollBar:vertical {
                background-color: rgba(40, 40, 40, 200);
                width: 10px;
                border-radius: 5px;
                margin: 2px;
            }
            QScrollBar::handle:vertical {
                background-color: rgba(100, 100, 100, 180);
                border-radius: 5px;
                min-height: 30px;
                margin: 2px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: rgba(130, 130, 130, 200);
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background-color: transparent;
            }
        """)
        
        layout.addWidget(self._table)

    def eventFilter(self, obj, event):
        if obj == self._table.viewport():
            if event.type() == event.MouseMove:
                pos = event.pos()
                index = self._table.indexAt(pos)
                row = index.row() if index.isValid() else -1
                if row != self._hover_row:
                    self._hover_row = row
                    self._hover_delegate.set_hover_row(row)
                    self._table.viewport().update()
            elif event.type() == event.Leave:
                self._hover_row = -1
                self._hover_delegate.set_hover_row(-1)
                self._table.viewport().update()
        return super().eventFilter(obj, event)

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
            code_item.setFont(QFont("Microsoft YaHei", 12))
            self._table.setItem(row, 0, code_item)
            
            name_item = QTableWidgetItem(data["name"])
            name_item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            name_item.setFont(QFont("Microsoft YaHei", 12))
            self._table.setItem(row, 1, name_item)
            
            price_item = QTableWidgetItem(data["price"])
            price_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            price_item.setFont(QFont("Microsoft YaHei", 12))
            self._table.setItem(row, 2, price_item)
            
            change_pct_item = QTableWidgetItem(data["change_pct"])
            change_pct_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            change_pct_item.setFont(QFont("Microsoft YaHei", 12, QFont.Bold))
            self._table.setItem(row, 3, change_pct_item)
            
            change_item = QTableWidgetItem(data["change"])
            change_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            change_item.setFont(QFont("Microsoft YaHei", 12))
            self._table.setItem(row, 4, change_item)
            
            volume_item = QTableWidgetItem(data["volume"])
            volume_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            volume_item.setFont(QFont("Microsoft YaHei", 11))
            self._table.setItem(row, 5, volume_item)
            
            self._apply_color(row, data)

    def _apply_color(self, row, data):
        change_pct = data.get("change_pct", "--")
        
        if change_pct == "--":
            color = QColor("#e0e0e0")
        else:
            try:
                pct_str = str(change_pct).replace("%", "").replace("+", "")
                pct = float(pct_str)
                if pct > 0:
                    color = QColor("#c0392b")
                elif pct < 0:
                    color = QColor("#27ae60")
                else:
                    color = QColor("#e0e0e0")
            except ValueError:
                if change_pct.startswith("+"):
                    color = QColor("#c0392b")
                elif change_pct.startswith("-"):
                    color = QColor("#27ae60")
                else:
                    color = QColor("#e0e0e0")
        
        for col in range(self._table.columnCount()):
            item = self._table.item(row, col)
            if item:
                item.setForeground(color)

    def _show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: rgba(45, 45, 45, 240);
                border: 1px solid rgba(80, 80, 80, 150);
                border-radius: 4px;
                padding: 4px;
            }
            QMenu::item {
                color: #e0e0e0;
                padding: 8px 28px;
                border-radius: 3px;
                font-size: 13px;
            }
            QMenu::item:selected {
                background-color: rgba(80, 80, 80, 180);
            }
            QMenu::separator {
                height: 1px;
                background-color: rgba(80, 80, 80, 100);
                margin: 4px 8px;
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
        dialog = QInputDialog(self)
        dialog.setWindowTitle("添加自选股")
        dialog.setLabelText("请输入股票代码:")
        dialog.setOkButtonText("确定")
        dialog.setCancelButtonText("取消")
        dialog.setStyleSheet("""
            QDialog {
                background-color: #2d2d2d;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit {
                background-color: #3a3a3a;
                color: #e0e0e0;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 6px;
                font-size: 13px;
            }
            QPushButton {
                background-color: #4a4a4a;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                padding: 6px 15px;
                font-size: 13px;
                min-width: 60px;
            }
            QPushButton:hover {
                background-color: #5a5a5a;
            }
            QPushButton:pressed {
                background-color: #3a3a3a;
            }
        """)
        
        if dialog.exec_() == QInputDialog.Accepted:
            code = dialog.textValue().strip().upper()
            if code:
                if self.settings.add_stock(code):
                    self._load_stocks()
                    self.stocks_changed.emit()
                else:
                    msg = QMessageBox(self)
                    msg.setWindowTitle("提示")
                    msg.setText("该股票已存在！")
                    msg.setStyleSheet("""
                        QMessageBox {
                            background-color: #2d2d2d;
                        }
                        QMessageBox QLabel {
                            color: #e0e0e0;
                            font-size: 13px;
                        }
                        QPushButton {
                            background-color: #4a4a4a;
                            color: #e0e0e0;
                            border: none;
                            border-radius: 4px;
                            padding: 6px 15px;
                            font-size: 13px;
                            min-width: 60px;
                        }
                        QPushButton:hover {
                            background-color: #5a5a5a;
                        }
                    """)
                    msg.exec_()

    def _edit_stock(self, row):
        code = self._table.item(row, 0).text()
        current_name = self._table.item(row, 1).text()
        
        dialog = QInputDialog(self)
        dialog.setWindowTitle("修改股票名称")
        dialog.setLabelText("请输入新名称:")
        dialog.setTextValue(current_name)
        dialog.setOkButtonText("确定")
        dialog.setCancelButtonText("取消")
        dialog.setStyleSheet("""
            QDialog {
                background-color: #2d2d2d;
            }
            QLabel {
                color: #e0e0e0;
                font-size: 13px;
            }
            QLineEdit {
                background-color: #3a3a3a;
                color: #e0e0e0;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 6px;
                font-size: 13px;
            }
            QPushButton {
                background-color: #4a4a4a;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                padding: 6px 15px;
                font-size: 13px;
                min-width: 60px;
            }
            QPushButton:hover {
                background-color: #5a5a5a;
            }
        """)
        
        if dialog.exec_() == QInputDialog.Accepted:
            name = dialog.textValue().strip()
            if name:
                if self.settings.update_stock(code, name):
                    self._load_stocks()
                    self.stocks_changed.emit()

    def _remove_stock(self, row):
        code = self._table.item(row, 0).text()
        name = self._table.item(row, 1).text()
        
        msg = QMessageBox(self)
        msg.setWindowTitle("确认删除")
        msg.setText(f"确定要删除 {code} {name} 吗？")
        msg.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        msg.setDefaultButton(QMessageBox.No)
        msg.setStyleSheet("""
            QMessageBox {
                background-color: #2d2d2d;
            }
            QMessageBox QLabel {
                color: #e0e0e0;
                font-size: 13px;
            }
            QPushButton {
                background-color: #4a4a4a;
                color: #e0e0e0;
                border: none;
                border-radius: 4px;
                padding: 6px 15px;
                font-size: 13px;
                min-width: 60px;
            }
            QPushButton:hover {
                background-color: #5a5a5a;
            }
        """)
        
        reply = msg.exec_()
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
