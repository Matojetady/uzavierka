import datetime
import toga
from toga.style import Pack
from toga.style.pack import BOLD, COLUMN, ROW

BANKNOTES = [
    (500.0, "500 €", "#6D4AFF"),
    (200.0, "200 €", "#B8860B"),
    (100.0, "100 €", "#1F8A5B"),
    (50.0,  "50 €",  "#D97706"),
    (20.0,  "20 €",  "#1D4ED8"),
    (10.0,  "10 €",  "#B91C1C"),
    (5.0,   "5 €",   "#4B5563"),
]

# Zámerne bez 0,02 € a 0,01 €
COINS = [
    (2.0,  "2 €",    "#C9A227"),
    (1.0,  "1 €",    "#A17C1A"),
    (0.5,  "0,50 €", "#B58900"),
    (0.2,  "0,20 €", "#B58900"),
    (0.1,  "0,10 €", "#B58900"),
    (0.05, "0,05 €", "#9A5B2C"),
]


class UzavierkaApp(toga.App):
    def startup(self):
        self.banknote_counts = {v: 0 for v, _, _ in BANKNOTES}
        self.coin_counts = {v: 0 for v, _, _ in COINS}
        self.banknote_ui = {}
        self.coin_ui = {}

        self.incomes = []        # list of [desc, amount]
        self.expenses = []       # list of [desc, amount]
        self.card_payments = []  # list of [desc, amount]

        # --- 1. BANKOVKY ---
        bank_rows = toga.Box(style=Pack(direction=COLUMN, margin=12, gap=8))
        bank_rows.add(self._section_header("Bankovky (EUR)", "Zadaj počet kusov alebo použi - / +"))
        for val, label, color in BANKNOTES:
            bank_rows.add(self._make_denom_row(val, label, color, is_coin=False))

        self.bank_total_lbl = toga.Label("Spolu bankovky: 0,00 €", style=Pack(font_weight=BOLD, margin_top=8))
        bank_rows.add(self.bank_total_lbl)

        # --- 2. MINCE ---
        coin_rows = toga.Box(style=Pack(direction=COLUMN, margin=12, gap=8))
        coin_rows.add(self._section_header("Mince (EUR)", "Bez 0,02 € a 0,01 €"))
        for val, label, color in COINS:
            coin_rows.add(self._make_denom_row(val, label, color, is_coin=True))

        self.coin_total_lbl = toga.Label("Spolu mince: 0,00 €", style=Pack(font_weight=BOLD, margin_top=8))
        coin_rows.add(self.coin_total_lbl)

        # --- 3. STAV, PRÍJMY, VÝDAVKY A KARTY ---
        moves_box = toga.Box(style=Pack(direction=COLUMN, margin=12, gap=12))
        moves_box.add(self._section_header("Starý zostatok a pohyby", "Hotovosť aj platby kartou (POS)"))

        moves_box.add(toga.Label("Starý zostatok v pokladni (€)", style=Pack(font_weight=BOLD)))
        self.old_balance_inp = toga.TextInput(value="0", on_change=lambda w: self.recalc())
        moves_box.add(self.old_balance_inp)

        self.inc_desc, self.inc_amt, self.inc_list = self._make_movement_section(
            moves_box, "Hotovostné príjmy (+)", "Napr. vklad / tržba", self.add_income
        )
        self.exp_desc, self.exp_amt, self.exp_list = self._make_movement_section(
            moves_box, "Hotovostné výdavky (−)", "Napr. nákup / odvod", self.add_expense
        )
        self.card_desc, self.card_amt, self.card_list = self._make_movement_section(
            moves_box, "Platby kartou (terminál)", "Napr. POS 1 / batch", self.add_card
        )

        # --- 4. VÝSLEDOK ---
        res_box = toga.Box(style=Pack(direction=COLUMN, margin=16, gap=10))
        res_box.add(self._section_header("Výsledok uzávierky", "Kontrola hotovosti + prehľad kariet"))

        self.status_banner = toga.Button(
            "0,00 € — V PORIADKU",
            enabled=False,
            style=Pack(background_color="#16A34A", color="#FFFFFF", font_size=18, font_weight=BOLD, margin=14),
        )
        res_box.add(self.status_banner)

        self.lbl_old = toga.Label("Starý zostatok: 0,00 €")
        self.lbl_inc = toga.Label("Hotovostné príjmy: +0,00 €")
        self.lbl_exp = toga.Label("Hotovostné výdavky: −0,00 €")
        self.lbl_expected = toga.Label("Očakávaná hotovosť: 0,00 €", style=Pack(font_weight=BOLD))
        self.lbl_counted = toga.Label("Spočítaná hotovosť (bankovky + mince): 0,00 €", style=Pack(font_weight=BOLD))
        self.lbl_cards = toga.Label("Platby kartou (mimo zásuvky): 0,00 €")
        self.lbl_turnover = toga.Label("Celkový obrat (hotovosť + karty): 0,00 €", style=Pack(font_weight=BOLD, margin_top=4))

        for lbl in (
            self.lbl_old, self.lbl_inc, self.lbl_exp,
            self.lbl_expected, self.lbl_counted, self.lbl_cards, self.lbl_turnover
        ):
            res_box.add(lbl)

        self.summary_text = toga.MultilineTextInput(readonly=True, style=Pack(height=150, margin_top=8))
        res_box.add(self.summary_text)

        btn_row = toga.Box(style=Pack(direction=ROW, gap=8, margin_top=8))
        btn_refresh = toga.Button("Obnoviť súhrn", on_press=lambda w: self.recalc(), style=Pack(flex=1))
        btn_reset = toga.Button("Vynulovať všetko", on_press=self.reset_all, style=Pack(flex=1))
        btn_row.add(btn_refresh, btn_reset)
        res_box.add(btn_row)

        tabs = toga.OptionContainer(content=[
            ("Bankovky", toga.ScrollContainer(content=bank_rows)),
            ("Mince", toga.ScrollContainer(content=coin_rows)),
            ("Pohyby", toga.ScrollContainer(content=moves_box)),
            ("Výsledok", toga.ScrollContainer(content=res_box)),
        ])

        self.main_window = toga.MainWindow(title="Uzávierka")
        self.main_window.content = tabs
        self.main_window.show()
        self.recalc()

    @staticmethod
    def _section_header(title: str, subtitle: str) -> toga.Box:
        box = toga.Box(style=Pack(direction=COLUMN, margin_bottom=4))
        box.add(toga.Label(title, style=Pack(font_size=18, font_weight=BOLD)))
        box.add(toga.Label(subtitle, style=Pack(color="#6B7280")))
        return box

    def _make_denom_row(self, value: float, label: str, color: str, is_coin: bool) -> toga.Box:
        row = toga.Box(style=Pack(direction=ROW, align_items="center", gap=6))
        badge = toga.Button(
            label,
            enabled=False,
            style=Pack(width=76 if not is_coin else 66, background_color=color, color="#FFFFFF", font_weight=BOLD),
        )
        btn_minus = toga.Button("-", on_press=lambda w, v=value, c=is_coin: self._step(v, c, -1), style=Pack(width=36))
        cnt_lbl = toga.Label("0", style=Pack(width=36, text_align="center", font_weight=BOLD))
        btn_plus = toga.Button("+", on_press=lambda w, v=value, c=is_coin: self._step(v, c, +1), style=Pack(width=36))
        sub_lbl = toga.Label("0,00 €", style=Pack(flex=1, text_align="right"))

        target_ui = self.coin_ui if is_coin else self.banknote_ui
        target_ui[value] = (cnt_lbl, sub_lbl)

        row.add(badge, btn_minus, cnt_lbl, btn_plus, sub_lbl)
        return row

    def _step(self, value: float, is_coin: bool, delta: int):
        store = self.coin_counts if is_coin else self.banknote_counts
        store[value] = max(0, store[value] + delta)
        self.recalc()

    def _make_movement_section(self, parent: toga.Box, title: str, placeholder: str, handler):
        parent.add(toga.Label(title, style=Pack(font_weight=BOLD)))
        row = toga.Box(style=Pack(direction=ROW, gap=6))
        desc = toga.TextInput(placeholder=placeholder, style=Pack(flex=2))
        amt = toga.TextInput(placeholder="Suma €", style=Pack(flex=1))
        btn = toga.Button("Pridať", on_press=handler, style=Pack(width=76))
        row.add(desc, amt, btn)
        parent.add(row)
        list_box = toga.Box(style=Pack(direction=COLUMN, gap=4))
        parent.add(list_box)
        return desc, amt, list_box

    @staticmethod
    def _parse_float(text: str) -> float:
        cleaned = (text or "0").replace(" ", "").replace(",", ".")
        try:
            return float(cleaned)
        except ValueError:
            return 0.0

    @staticmethod
    def _fmt_eur(val: float, signed: bool = False) -> str:
        prefix = ""
        if signed:
            prefix = "+" if val > 0.004 else ("−" if val < -0.004 else "")
        return f"{prefix}{abs(val):.2f} €".replace(".", ",")

    def add_income(self, widget):
        amt = self._parse_float(self.inc_amt.value)
        if amt > 0:
            self.incomes.append([self.inc_desc.value.strip() or "Príjem", amt])
            self.inc_desc.value = ""
            self.inc_amt.value = ""
            self._rebuild_lists()
            self.recalc()

    def add_expense(self, widget):
        amt = self._parse_float(self.exp_amt.value)
        if amt > 0:
            self.expenses.append([self.exp_desc.value.strip() or "Výdavok", amt])
            self.exp_desc.value = ""
            self.exp_amt.value = ""
            self._rebuild_lists()
            self.recalc()

    def add_card(self, widget):
        amt = self._parse_float(self.card_amt.value)
        if amt > 0:
            self.card_payments.append([self.card_desc.value.strip() or "Platba kartou", amt])
            self.card_desc.value = ""
            self.card_amt.value = ""
            self._rebuild_lists()
            self.recalc()

    def _rebuild_lists(self):
        for box, items, sign in (
            (self.inc_list, self.incomes, "+"),
            (self.exp_list, self.expenses, "−"),
            (self.card_list, self.card_payments, "POS"),
        ):
            box.clear()
            for idx, (desc, amt) in enumerate(items):
                r = toga.Box(style=Pack(direction=ROW, align_items="center"))
                r.add(toga.Label(f"[{sign}] {desc}: {self._fmt_eur(amt)}", style=Pack(flex=1)))
                btn = toga.Button("×", on_press=lambda w, arr=items, i=idx: self._remove_item(arr, i), style=Pack(width=36))
                r.add(btn)
                box.add(r)

    def _remove_item(self, arr, idx: int):
        arr.pop(idx)
        self._rebuild_lists()
        self.recalc()

    def reset_all(self, widget):
        for k in self.banknote_counts:
            self.banknote_counts[k] = 0
        for k in self.coin_counts:
            self.coin_counts[k] = 0
        self.old_balance_inp.value = "0"
        self.incomes.clear()
        self.expenses.clear()
        self.card_payments.clear()
        self._rebuild_lists()
        self.recalc()

    def recalc(self):
        bank_sum = 0.0
        for val, (cnt_lbl, sub_lbl) in self.banknote_ui.items():
            cnt = self.banknote_counts[val]
            sub = cnt * val
            bank_sum += sub
            cnt_lbl.text = str(cnt)
            sub_lbl.text = self._fmt_eur(sub)

        coin_sum = 0.0
        for val, (cnt_lbl, sub_lbl) in self.coin_ui.items():
            cnt = self.coin_counts[val]
            sub = cnt * val
            coin_sum += sub
            cnt_lbl.text = str(cnt)
            sub_lbl.text = self._fmt_eur(sub)

        counted_cash = bank_sum + coin_sum
        old_bal = self._parse_float(self.old_balance_inp.value)
        inc_sum = sum(a for _, a in self.incomes)
        exp_sum = sum(a for _, a in self.expenses)
        card_sum = sum(a for _, a in self.card_payments)

        expected_cash = old_bal + inc_sum - exp_sum
        diff = round(counted_cash - expected_cash, 2)
        turnover = counted_cash + card_sum

        self.bank_total_lbl.text = f"Spolu bankovky: {self._fmt_eur(bank_sum)}"
        self.coin_total_lbl.text = f"Spolu mince: {self._fmt_eur(coin_sum)}"

        self.lbl_old.text = f"Starý zostatok: {self._fmt_eur(old_bal)}"
        self.lbl_inc.text = f"Hotovostné príjmy: +{self._fmt_eur(inc_sum)}"
        self.lbl_exp.text = f"Hotovostné výdavky: −{self._fmt_eur(exp_sum)}"
        self.lbl_expected.text = f"Očakávaná hotovosť: {self._fmt_eur(expected_cash)}"
        self.lbl_counted.text = f"Spočítaná hotovosť (bankovky + mince): {self._fmt_eur(counted_cash)}"
        self.lbl_cards.text = f"Platby kartou (mimo zásuvky): {self._fmt_eur(card_sum)}"
        self.lbl_turnover.text = f"Celkový obrat (hotovosť + karty): {self._fmt_eur(turnover)}"

        if abs(diff) < 0.005:
            self.status_banner.text = "0,00 € — V PORIADKU"
            self.status_banner.style.background_color = "#16A34A"
            status_txt = "0,00 € (zhoda)"
        elif diff > 0:
            self.status_banner.text = f"{self._fmt_eur(diff, signed=True)} — PREBYTOK"
            self.status_banner.style.background_color = "#2563EB"
            status_txt = f"{self._fmt_eur(diff, signed=True)} (prebytok)"
        else:
            self.status_banner.text = f"{self._fmt_eur(diff, signed=True)} — STRATA / MANKO"
            self.status_banner.style.background_color = "#DC2626"
            status_txt = f"{self._fmt_eur(diff, signed=True)} (strata / manko)"

        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        self.summary_text.value = (
            f"UZÁVIERKA {now}\n"
            f"Starý zostatok: {self._fmt_eur(old_bal)}\n"
            f"Príjmy (+):     {self._fmt_eur(inc_sum)}\n"
            f"Výdavky (−):    {self._fmt_eur(exp_sum)}\n"
            f"Očakávaná hot.: {self._fmt_eur(expected_cash)}\n"
            f"Spočítaná hot.: {self._fmt_eur(counted_cash)}\n"
            f"Rozdiel:        {status_txt}\n"
            f"Karty (POS):    {self._fmt_eur(card_sum)}\n"
            f"Obrat spolu:    {self._fmt_eur(turnover)}"
        )


def main():
    return UzavierkaApp("Uzávierka", "sk.elextronic.uzavierka")