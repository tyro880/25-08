import json
import os
from pathlib import Path


class Settings:
    def __init__(self):
        self.config_dir = Path.home() / ".stock_monitor"
        self.config_file = self.config_dir / "stocks.json"
        self._ensure_config_dir()

    def _ensure_config_dir(self):
        if not self.config_dir.exists():
            self.config_dir.mkdir(parents=True)

    def load_stocks(self):
        if not self.config_file.exists():
            return self._get_default_stocks()
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return self._get_default_stocks()

    def save_stocks(self, stocks):
        with open(self.config_file, "w", encoding="utf-8") as f:
            json.dump(stocks, f, ensure_ascii=False, indent=2)

    def add_stock(self, code, name=""):
        stocks = self.load_stocks()
        for stock in stocks:
            if stock["code"] == code:
                return False
        stocks.append({"code": code, "name": name})
        self.save_stocks(stocks)
        return True

    def remove_stock(self, code):
        stocks = self.load_stocks()
        stocks = [s for s in stocks if s["code"] != code]
        self.save_stocks(stocks)

    def update_stock(self, code, name):
        stocks = self.load_stocks()
        for stock in stocks:
            if stock["code"] == code:
                stock["name"] = name
                self.save_stocks(stocks)
                return True
        return False

    def _get_default_stocks(self):
        return [
            {"code": "000001", "name": "平安银行"},
            {"code": "600519", "name": "贵州茅台"},
        ]

    def load_setting(self, key, default=None):
        config_file = self.config_dir / "settings.json"
        if not config_file.exists():
            return default
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get(key, default)
        except (json.JSONDecodeError, IOError):
            return default

    def save_setting(self, key, value):
        config_file = self.config_dir / "settings.json"
        data = {}
        if config_file.exists():
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        data[key] = value
        with open(config_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
