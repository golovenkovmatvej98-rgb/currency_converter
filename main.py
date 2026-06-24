import tkinter as tk
from tkinter import ttk, messagebox
import requests
import os
import json
from datetime import datetime

# Жёстко прописанные курсы (страховка, если API не ответит)
FIXED_RATES = {
    "USD": 1.0,
    "EUR": 0.92,
    "RUB": 90.5,
    "GBP": 0.79,
    "JPY": 149.0,
    "CNY": 7.2,
    "KZT": 445.0,
    "UAH": 36.6,
    "BYN": 3.2,
    "TRY": 32.1
}

API_URL_LATEST = "https://api.exchangerate.host/latest?base={base}"
HISTORY_FILE = "history.json"

class CurrencyConverterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Currency Converter (API + Offline)")
        self.root.geometry("750x600")

        self.history = self.load_history()
        self.available_currencies = []
        self.rates_source = "loading"  # loading / api / offline

        self._create_widgets()

        # Сначала ставим «Loading...», потом пробуем API
        self.from_combo["values"] = ["Loading..."]
        self.to_combo["values"] = ["Loading..."]

        # Запускаем загрузку в фоне, чтобы интерфейс не завис
        self.root.after(100, self.fetch_currencies)

    def _create_widgets(self):
        input_frame = ttk.Frame(self.root, padding=15)
        input_frame.pack(fill="x")

        ttk.Label(input_frame, text="From:").grid(row=0, column=0, sticky="w", pady=5)
        self.from_combo = ttk.Combobox(input_frame, values=[], state="readonly", width=10)
        self.from_combo.grid(row=0, column=1, padx=10, pady=5)

        ttk.Label(input_frame, text="To:").grid(row=0, column=2, sticky="w", pady=5)
        self.to_combo = ttk.Combobox(input_frame, values=[], state="readonly", width=10)
        self.to_combo.grid(row=0, column=3, padx=10, pady=5)

        ttk.Label(input_frame, text="Amount:").grid(row=1, column=0, sticky="w", pady=5)
        self.amount_entry = ttk.Entry(input_frame, width=12)
        self.amount_entry.grid(row=1, column=1, padx=10, pady=5)

        self.convert_btn = ttk.Button(input_frame, text="Convert", command=self.convert)
        self.convert_btn.grid(row=1, column=2, columnspan=2, sticky="ew", pady=15)

        self.result_label = ttk.Label(self.root, text="", font=("Arial", 16, "bold"), foreground="#2c3e50")
        self.result_label.pack(pady=10)

        self.status_label = ttk.Label(self.root, text="Status: Loading...", foreground="gray")
        self.status_label.pack(anchor="w", padx=15)

        ttk.Label(self.root, text="Conversion History:").pack(anchor="w", padx=15)

        history_frame = ttk.Frame(self.root)
        history_frame.pack(fill="both", expand=True, padx=15, pady=5)

        columns = ("date", "from_curr", "to_curr", "amount", "result")
        self.history_tree = ttk.Treeview(history_frame, columns=columns, show="headings", height=8)

        self.history_tree.heading("date", text="Date")
        self.history_tree.heading("from_curr", text="From")
        self.history_tree.heading("to_curr", text="To")
        self.history_tree.heading("amount", text="Amount")
        self.history_tree.heading("result", text="Result")

        self.history_tree.column("date", width=120)
        self.history_tree.column("from_curr", width=60)
        self.history_tree.column("to_curr", width=60)
        self.history_tree.column("amount", width=80)
        self.history_tree.column("result", width=100)

        scrollbar = ttk.Scrollbar(history_frame, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=scrollbar.set)

        self.history_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        refresh_frame = ttk.Frame(self.root, padding=10)
        refresh_frame.pack(anchor="e")
        ttk.Button(refresh_frame, text="Refresh Rates", command=self.fetch_currencies).pack()

    def load_history(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_history(self, record):
        self.history.append(record)
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)
        self.update_history_table()

    def update_history_table(self):
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        for record in reversed(self.history[-10:]):
            self.history_tree.insert("", "end", values=(
                record["date"], record["from_curr"], record["to_curr"],
                record["amount"], record["result"]
            ))

    def fetch_currencies(self):
        self.from_combo["values"] = ["Loading..."]
        self.to_combo["values"] = ["Loading..."]
        self.status_label.config(text="Status: Trying API...")

        try:
            url = API_URL_LATEST.format(base="USD")
            response = requests.get(url, timeout=8)
            response.raise_for_status()
            data = response.json()
            rates = data.get("rates", {})

            if not rates:
                raise ValueError("No rates in API response")

            # Успех: используем API
            self.available_currencies = sorted(rates.keys())
            self.rates_source = "api"
            self.status_label.config(text="Status: Live rates from API")

        except Exception:
            # Сбой: используем офлайн‑курсы
            self.available_currencies = sorted(FIXED_RATES.keys())
            self.rates_source = "offline"
            self.status_label.config(text="Status: Offline rates (API unavailable)")

        # Заполняем комбобоксы
        self.from_combo["values"] = self.available_currencies
        self.to_combo["values"] = self.available_currencies

        if "USD" in self.available_currencies:
            self.from_combo.set("USD")
            self.to_combo.set("EUR")
        elif self.available_currencies:
            self.from_combo.set(self.available_currencies[0])
            self.to_combo.set(self.available_currencies[1] if len(self.available_currencies) > 1 else self.available_currencies[0])

    def convert(self):
        from_curr = self.from_combo.get()
        to_curr = self.to_combo.get()
        amount_str = self.amount_entry.get()

        if not from_curr or not to_curr:
            messagebox.showwarning("Warning", "Пожалуйста, выберите валюты.")
            return
        if not amount_str:
            messagebox.showwarning("Warning", "Пожалуйста, введите сумму.")
            return

        try:
            amount = float(amount_str.replace(",", "."))
        except ValueError:
            messagebox.showerror("Invalid Input", "Сумма должна быть числом (например, 100 или 100.5).")
            return

        # Выбираем, откуда брать курсы
        if self.rates_source == "api":
            # Для API нужно сделать отдельный запрос, чтобы получить курс к целевой валюте
            try:
                url = API_URL_LATEST.format(base=from_curr)
                response = requests.get(url, timeout=8)
                response.raise_for_status()
                data = response.json()
                rates = data.get("rates", {})
                if to_curr not in rates:
                    raise ValueError("Rate not found")
                rate_from = 1.0  # база
                rate_to = rates[to_curr]
            except Exception:
                # Если во время конвертации API упал — быстро переключаемся на офлайн
                self.rates_source = "offline"
                self.status_label.config(text="Status: Switched to offline rates")
                rate_from = FIXED_RATES[from_curr]
                rate_to = FIXED_RATES[to_curr]
        else:
            # Офлайн: берём из словаря
            rate_from = FIXED_RATES[from_curr]
            rate_to = FIXED_RATES[to_curr]

        # Конвертация: (сумма / курс_исходной) * курс_целевой
        amount_in_usd = amount / rate_from
        result = amount_in_usd * rate_to

        result_text = f"{amount:.2f} {from_curr} = {result:.2f} {to_curr}"
        self.result_label.config(text=result_text)

        record = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "from_curr": from_curr,
            "to_curr": to_curr,
            "amount": amount,
            "result": f"{result:.2f}"
        }
        self.save_history(record)

if __name__ == "__main__":
    root = tk.Tk()
    app = CurrencyConverterApp(root)
    root.mainloop()