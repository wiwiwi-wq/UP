import os
import re
import sys
import sqlite3
from datetime import datetime

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

RESOURCES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resources")
DATA_MATERIALS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_materials.csv")
DATA_MATERIALSUPPLIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_materialsupplier.csv")
DATA_SUPPLIERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_suppliers.txt")
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "materials.db")

LOGO_PATH = os.path.join(RESOURCES_DIR, "logo.png")
ICON_PATH = os.path.join(RESOURCES_DIR, "app.ico")
PLACEHOLDER_PATH = os.path.join(RESOURCES_DIR, "picture.png")

COLOR_MAIN_BG = "#FFFFFF"
COLOR_ADD_BG = "#FFC1C1"
COLOR_ACCENT = "#D32B39"
COLOR_LOW_STOCK = "#f19292"
COLOR_OVER_STOCK = "#ffba01"

FONT = "Verdana"

PAGE_SIZE = 15
RGB_TO_TK = tuple



def parse_number(text):
    if text is None:
        return 0
    s = str(text).lower().strip()
    s = re.sub(r"на\s+складе\s*:?", "", s)
    s = re.sub(r"в\s+наличии", "", s)
    s = re.sub(r"наличие", "", s)
    s = re.sub(r"[^0-9.,-]", "", s)
    s = s.replace(" ", "").replace("\u00a0", "")
    if "," in s:
        s = s.replace(",", ".")
    if s == "":
        return 0
    try:
        return float(s)
    except ValueError:
        return 0


def parse_price(text):
    if text is None:
        return 0.0
    s = str(text).replace(" ", "").replace("\u00a0", "")
    s = s.replace("руб.", "").replace("рублей", "").replace("руб", "").replace("₽", "")
    s = s.replace(",", ".")
    s = re.sub(r"[^0-9.-]", "", s)
    try:
        return float(s)
    except ValueError:
        return 0.0


def parse_supplier_image(value):
    if value is None:
        return ""
    s = str(value).strip()
    key = "image_"
    idx = s.find(key)
    if idx >= 0:
        return s[idx:]
    return ""


def parse_supplier_date(text):
    if text is None:
        return "2000-01-01"
    s = str(text).strip()
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d %B %Y", "%d %B %Y г."):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return m.group(0)
    m = re.search(r"(\d{1,2})[.\s]+(\d{1,2})[.\s]+(\d{4})", s)
    if m:
        day, month, year = m.group(1), m.group(2), m.group(3)
        return "%s-%02d-%02d" % (year, int(month), int(day))
    m = re.search(r"(\d{1,2})[.\s]+([а-яё]+)[.\s]+(\d{2,4})", s)
    if m:
        months = {
            "января": 1, "февраля": 2, "марта": 3, "апреля": 4, "мая": 5, "июня": 6,
            "июля": 7, "августа": 8, "сентября": 9, "октября": 10, "ноября": 11, "декабря": 12,
        }
        month = months.get(m.group(2).lower())
        if month:
            year = m.group(3)
            if len(year) == 2:
                year = "20" + year
            return "%s-%02d-%02d" % (year, month, int(m.group(1)))
    return "2000-01-01"


def parse_supplier_rating(text):
    if text is None:
        return 0
    m = re.search(r"(\d+)", str(text))
    return int(m.group(1)) if m else 0

class Database:

    def __init__(self, path=DB_PATH):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.create_tables()

    def create_tables(self):
        cur = self.conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS MaterialType (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Title TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS Material (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Title TEXT NOT NULL,
                CountInPack INTEGER NOT NULL,
                Unit TEXT NOT NULL,
                CountInStock REAL,
                MinCount REAL NOT NULL,
                Description TEXT,
                Cost REAL NOT NULL,
                Image TEXT,
                MaterialTypeID INTEGER NOT NULL,
                FOREIGN KEY (MaterialTypeID) REFERENCES MaterialType(ID)
            );

            CREATE TABLE IF NOT EXISTS Supplier (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                Title TEXT NOT NULL,
                INN TEXT NOT NULL,
                StartDate TEXT NOT NULL,
                QualityRating INTEGER,
                SupplierType TEXT
            );

            CREATE TABLE IF NOT EXISTS MaterialSupplier (
                MaterialID INTEGER NOT NULL,
                SupplierID INTEGER NOT NULL,
                PRIMARY KEY (MaterialID, SupplierID),
                FOREIGN KEY (MaterialID) REFERENCES Material(ID) ON DELETE CASCADE,
                FOREIGN KEY (SupplierID) REFERENCES Supplier(ID) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS MaterialCountHistory (
                ID INTEGER PRIMARY KEY AUTOINCREMENT,
                MaterialID INTEGER NOT NULL,
                ChangeDate TEXT NOT NULL,
                CountValue REAL NOT NULL,
                FOREIGN KEY (MaterialID) REFERENCES Material(ID) ON DELETE CASCADE
            );
            """
        )
        self.conn.commit()

    def load_data(self):
        if self.conn.execute("SELECT COUNT(*) FROM Material").fetchone()[0] > 0:
            return
        cur = self.conn.cursor()

        materials = []
        types = {}
        with open(DATA_MATERIALS, encoding="utf-8-sig") as f:
            lines = f.readlines()
        for line in lines[1:]:
            parts = [p.strip() for p in line.strip().split(";")]
            if len(parts) < 8:
                continue
            title, mattype, img, price, stock, minc, pack, unit = parts
            if not title:
                continue
            types.setdefault(mattype, None)
            materials.append({
                "title": title,
                "type": mattype,
                "image": parse_supplier_image(img),
                "cost": parse_price(price),
                "stock": parse_number(stock),
                "min": parse_number(minc),
                "pack": int(parse_number(pack)),
                "unit": unit,
            })

        for t in types:
            cur.execute("INSERT INTO MaterialType (Title) VALUES (?)", (t,))
        type_ids = dict(cur.execute("SELECT Title, ID FROM MaterialType").fetchall())
        mat_ids = {}
        for m in materials:
            cur.execute(
                "INSERT INTO Material (Title, CountInPack, Unit, CountInStock, MinCount, "
                "Description, Cost, Image, MaterialTypeID) VALUES (?,?,?,?,?,?,?,?,?)",
                (m["title"], m["pack"], m["unit"], m["stock"], m["min"],
                 "", m["cost"], m["image"], type_ids[m["type"]]),
            )
            mat_ids[m["title"]] = cur.lastrowid

        suppliers = {}
        with open(DATA_SUPPLIERS, encoding="utf-8-sig") as f:
            slines = f.readlines()
        for line in slines[1:]:
            parts = [p.strip() for p in line.strip().split(",")]
            if len(parts) < 3:
                continue
            title, stype, inn = parts[0], parts[1], parts[2]
            rating = parse_supplier_rating(parts[3]) if len(parts) > 3 else 0
            sdate = parse_supplier_date(parts[4]) if len(parts) > 4 else "2000-01-01"
            if not title:
                continue
            cur.execute(
                "INSERT INTO Supplier (Title, INN, StartDate, QualityRating, SupplierType) "
                "VALUES (?,?,?,?,?)",
                (title, inn, sdate, rating, stype),
            )
            suppliers[title] = cur.lastrowid

        with open(DATA_MATERIALSUPPLIER, encoding="utf-8-sig") as f:
            mtr = f.readlines()
        for line in mtr[1:]:
            parts = [p.strip() for p in line.strip().split(",")]
            if len(parts) < 2:
                continue
            m_id = mat_ids.get(parts[0])
            s_id = suppliers.get(parts[1])
            if m_id is None or s_id is None:
                continue
            cur.execute(
                "INSERT OR IGNORE INTO MaterialSupplier (MaterialID, SupplierID) VALUES (?,?)",
                (m_id, s_id),
            )
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        rows = cur.execute("SELECT ID, CountInStock FROM Material").fetchall()
        for row in rows:
            cur.execute(
                "INSERT INTO MaterialCountHistory (MaterialID, ChangeDate, CountValue) VALUES (?,?,?)",
                (row[0], now, row[1]),
            )

        self.conn.commit()

    def get_material_types(self):
        return [r[0] for r in self.conn.execute(
            "SELECT Title FROM MaterialType ORDER BY Title").fetchall()]

    def get_total_count(self):
        return self.conn.execute("SELECT COUNT(*) FROM Material").fetchone()[0]

    def fetch_page(self, search="", mtype="all", sort_field="Title", sort_asc=True, offset=0):
        q = "SELECT M.ID, M.Title, M.CountInStock, M.MinCount, M.Cost, M.Unit, M.Image, MT.Title AS Type FROM Material M JOIN MaterialType MT ON MT.ID = M.MaterialTypeID"
        cond = []
        params = []
        if search:
            cond.append("(M.Title LIKE ? OR M.Description LIKE ?)")
            params += ["%" + search + "%", "%" + search + "%"]
        if mtype != "all":
            cond.append("MT.Title = ?")
            params.append(mtype)
        if cond:
            q += " WHERE " + " AND ".join(cond)
        sortable = {
            "Title": "M.Title",
            "CountInStock": "M.CountInStock",
            "Cost": "M.Cost",
        }
        q += " ORDER BY " + sortable.get(sort_field, "M.Title") + (" ASC" if sort_asc else " DESC")
        total = self.conn.execute(
            "SELECT COUNT(*) FROM (" + q + ")", params).fetchone()[0]
        q += " LIMIT ? OFFSET ?"
        rows = self.conn.execute(q, params + [PAGE_SIZE, offset]).fetchall()
        return total, rows

    def get_suppliers_for_material(self, material_id):
        return [r[0] for r in self.conn.execute(
            "SELECT S.Title FROM Supplier S JOIN MaterialSupplier MS ON MS.SupplierID = S.ID "
            "WHERE MS.MaterialID = ? ORDER BY S.Title", (material_id,)).fetchall()]

    def format_suppliers(self, material_id):
        return ", ".join(self.get_suppliers_for_material(material_id))

    def get_material(self, material_id):
        return self.conn.execute(
            "SELECT M.*, MT.Title AS Type FROM Material M JOIN MaterialType MT "
            "ON MT.ID = M.MaterialTypeID WHERE M.ID = ?", (material_id,)).fetchone()

    def update_min_counts(self, material_ids, new_value):
        for mid in material_ids:
            self.conn.execute("UPDATE Material SET MinCount = ? WHERE ID = ?", (new_value, mid))
        self.conn.commit()

    def insert_material(self, title, mtype_id, stock, unit, pack, minc, cost, image, desc):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO Material (Title, CountInPack, Unit, CountInStock, MinCount, "
            "Description, Cost, Image, MaterialTypeID) VALUES (?,?,?,?,?,?,?,?,?)",
            (title, pack, unit, stock, minc, desc, cost, image, mtype_id),
        )
        mid = cur.lastrowid
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur.execute(
            "INSERT INTO MaterialCountHistory (MaterialID, ChangeDate, CountValue) VALUES (?,?,?)",
            (mid, now, stock),
        )
        self.conn.commit()
        return mid

    def update_material(self, mid, title, mtype_id, stock, unit, pack, minc, cost, image, desc):
        cur = self.conn.cursor()
        old = cur.execute("SELECT CountInStock FROM Material WHERE ID = ?", (mid,)).fetchone()
        cur.execute(
            "UPDATE Material SET Title=?, CountInPack=?, Unit=?, CountInStock=?, MinCount=?, "
            "Description=?, Cost=?, Image=?, MaterialTypeID=? WHERE ID=?",
            (title, pack, unit, stock, minc, desc, cost, image, mtype_id, mid),
        )
        if old and (old[0] is None or abs(old[0] - (stock or 0)) > 0.0001):
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO MaterialCountHistory (MaterialID, ChangeDate, CountValue) VALUES (?,?,?)",
                (mid, now, stock),
            )
        self.conn.commit()

    def replace_suppliers(self, material_id, supplier_ids):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM MaterialSupplier WHERE MaterialID = ?", (material_id,))
        for sid in supplier_ids:
            cur.execute(
                "INSERT OR IGNORE INTO MaterialSupplier (MaterialID, SupplierID) VALUES (?,?)",
                (material_id, sid),
            )
        self.conn.commit()

    def material_in_product(self, material_id):
        return self.conn.execute(
            "SELECT COUNT(*) FROM ProductMaterial WHERE MaterialID = ?", (material_id,)).fetchone()[0] > 0

    def delete_material(self, material_id):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM Material WHERE ID = ?", (material_id,))
        self.conn.commit()



def format_cost(value):
    text = format(value, ".2f").rstrip("0").rstrip(".")
    if text == "":
        text = "0"
    return text + " ₽"


class MaterialListWindow:
    def __init__(self, root, db):
        self.root = root
        self.db = db
        self.current_page = 0
        self.search_var = tk.StringVar()
        self.sort_var = tk.StringVar(value="Title")
        self.sort_order_var = tk.StringVar(value="asc")
        self.filter_var = tk.StringVar(value="all")
        self.session_page = 0

        root.title("Большая пачка — Материалы")
        root.configure(bg=COLOR_MAIN_BG)
        try:
            root.iconbitmap(ICON_PATH)
        except tk.TclError:
            pass

        self._build_header()
        self._build_controls()
        self._build_tree()
        self._build_pagination()

        self.search_var.trace_add("write", lambda *a: self._on_filter_change())
        self.filter_var.trace_add("write", lambda *a: self._on_filter_change())

        self._refresh()

    def _build_header(self):
        header = tk.Frame(self.root, bg=COLOR_ADD_BG)
        header.pack(fill=tk.X)
        logo = tk.PhotoImage(file=LOGO_PATH)
        logo = logo.subsample(logo.width() // 48, logo.height() // 48) if logo.width() > 48 else logo
        self.logo_img = logo
        lb = tk.Label(header, image=self.logo_img, bg=COLOR_ADD_BG)
        lb.pack(side=tk.LEFT, padx=10, pady=6)
        tk.Label(header, text="Материалы", font=(FONT, 16, "bold"),
                 bg=COLOR_ADD_BG, fg="#000000").pack(side=tk.LEFT)

    def _build_controls(self):
        bar = tk.Frame(self.root, bg=COLOR_MAIN_BG)
        bar.pack(fill=tk.X, padx=12, pady=8)

        tk.Label(bar, text="Поиск:", font=(FONT, 10), bg=COLOR_MAIN_BG).pack(side=tk.LEFT)
        entry = tk.Entry(bar, textvariable=self.search_var, font=(FONT, 10), width=32)
        entry.pack(side=tk.LEFT, padx=6)

        tk.Label(bar, text="Сортировка:", font=(FONT, 10), bg=COLOR_MAIN_BG).pack(side=tk.LEFT, padx=(14, 4))
        self.sort_combo = ttk.Combobox(bar, textvariable=self.sort_var, width=18, state="readonly",
                                       values=["Наименование", "Остаток на складе", "Стоимость"])
        self.sort_combo.bind("<<ComboboxSelected>>", lambda e: self._apply_sort())
        self.sort_combo.pack(side=tk.LEFT)

        self.order_combo = ttk.Combobox(bar, textvariable=self.sort_order_var, width=8, state="readonly",
                                        values=["asc", "desc"])
        self.order_combo.bind("<<ComboboxSelected>>", lambda e: self._apply_sort())
        self.order_combo.pack(side=tk.LEFT, padx=6)

        self.filter_combo = ttk.Combobox(bar, textvariable=self.filter_var, state="readonly",
                                         values=[], width=18)
        self.filter_combo.pack(side=tk.LEFT, padx=(14, 6))

        tk.Button(bar, text="Добавить материал", font=(FONT, 10, "bold"), bg=COLOR_ACCENT, fg="white",
                  command=self.open_add).pack(side=tk.RIGHT)

        btn_change = tk.Button(bar, text="Изменить минимальное количество на ...", font=(FONT, 10),
                               bg=COLOR_MAIN_BG, command=self.change_min_counts)
        btn_change.pack(side=tk.RIGHT, padx=6)

        self.count_label = tk.Label(bar, text="", font=(FONT, 10), bg=COLOR_MAIN_BG)
        self.count_label.pack(side=tk.RIGHT, padx=12)

    def _apply_sort(self):
        self.current_page = 0
        self._refresh()

    def _on_filter_change(self):
        self.current_page = 0
        self._refresh()

    def _build_tree(self):
        frame = tk.Frame(self.root, bg=COLOR_MAIN_BG)
        frame.pack(fill=tk.BOTH, expand=True, padx=12)
        columns = ("select", "type", "title", "stock", "min", "unit", "suppliers", "cost")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings", selectmode="extended",
                                 style="Material.Treeview")
        headings = {
            "select": ("Выбор", 60),
            "type": ("Тип", 150),
            "title": ("Наименование", 240),
            "stock": ("Остаток", 90),
            "min": ("Мин. кол-во", 90),
            "unit": ("Ед.", 50),
            "suppliers": ("Поставщики", 320),
            "cost": ("Стоимость", 100),
        }
        for col, (text, width) in headings.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor="w", stretch=False)
        self.tree.column("cost", anchor="e")
        self.tree.column("stock", anchor="center")
        self.tree.column("min", anchor="center")
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        sb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.tree.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.configure(yscrollcommand=sb.set)

        self.tree.tag_configure("low", background=COLOR_LOW_STOCK)
        self.tree.tag_configure("high", background=COLOR_OVER_STOCK)
        self.tree.tag_configure("normal", background=COLOR_MAIN_BG)

        self.tree.bind("<Double-1>", self.on_double_click)

    def _build_pagination(self):
        self.pagination = tk.Frame(self.root, bg=COLOR_MAIN_BG)
        self.pagination.pack(fill=tk.X, padx=12, pady=8)

    def _redraw_pagination(self, total_items):
        for w in self.pagination.winfo_children():
            w.destroy()
        total_pages = max(1, (total_items + PAGE_SIZE - 1) // PAGE_SIZE)
        if self.current_page >= total_pages:
            self.current_page = total_pages - 1
        btn = tk.Button(self.pagination, text="<", font=(FONT, 10), bg=COLOR_MAIN_BG,
                        command=lambda: self._go_page(self.current_page - 1))
        btn.pack(side=tk.RIGHT, padx=2)
        start = max(0, self.current_page - 2)
        end = min(total_pages, start + 5)
        for p in range(start, end):
            txt = str(p + 1)
            bg = COLOR_ACCENT if p == self.current_page else COLOR_MAIN_BG
            fg = "white" if p == self.current_page else "black"
            tk.Button(self.pagination, text=txt, font=(FONT, 10), bg=bg, fg=fg,
                      command=lambda pp=p: self._go_page(pp)).pack(side=tk.RIGHT, padx=2)
        self._go_page(self.current_page, in_pager=True)

    def _go_page(self, page, in_pager=False):
        if page < 0:
            return
        self.current_page = page
        self._refresh()

    def _refresh(self):
        sort_map = {
            "Наименование": "Title",
            "Остаток на складе": "CountInStock",
            "Стоимость": "Cost",
        }
        sort_field = sort_map.get(self.sort_var.get(), "Title")
        sort_asc = self.sort_order_var.get() == "asc"
        search = self.search_var.get().strip()
        mtype = self.filter_var.get()

        total_in_db = self.db.get_total_count()
        total_found, rows = self.db.fetch_page(
            search=search, mtype=mtype, sort_field=sort_field,
            sort_asc=sort_asc, offset=self.current_page * PAGE_SIZE)

        self.count_label.config(text="%d из %d" % (total_found, total_in_db))

        types = ["Все типы"] + self.db.get_material_types()
        current = self.filter_combo["values"]
        if tuple(current) != tuple(types):
            self.filter_combo["values"] = types
        if self.filter_var.get() == "":
            self.filter_var.set("Все типы")

        for iid in self.tree.get_children():
            self.tree.delete(iid)

        for row in rows:
            mid = row["ID"]
            mtype_name = row["Type"]
            title = row["Title"]
            stock = row["CountInStock"] if row["CountInStock"] is not None else 0
            minc = row["MinCount"]
            unit = row["Unit"]
            suppliers = self.db.format_suppliers(mid)
            cost = format_cost(row["Cost"])

            if minc and stock < minc:
                tag = "low"
            elif minc and stock >= minc * 3:
                tag = "high"
            else:
                tag = "normal"

            self.tree.insert("", "end", iid=str(mid),
                             values=("☐", mtype_name, title, int(stock), int(minc), unit, suppliers, cost),
                             tags=(tag,))

        self._redraw_pagination_pages(total_found)

    def _redraw_pagination_pages(self, total_items):
        for w in self.pagination.winfo_children():
            w.destroy()
        total_pages = max(1, (total_items + PAGE_SIZE - 1) // PAGE_SIZE)
        tk.Button(self.pagination, text="<", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self._prev).pack(side=tk.RIGHT, padx=2)
        start = max(0, self.current_page - 2)
        end = min(total_pages, max(start + 1, start + 5))
        for p in range(start, end):
            txt = str(p + 1)
            bg = COLOR_ACCENT if p == self.current_page else COLOR_MAIN_BG
            fg = "white" if p == self.current_page else "black"
            tk.Button(self.pagination, text=txt, font=(FONT, 10), bg=bg, fg=fg,
                      command=lambda pp=p: self._go_page(pp)).pack(side=tk.RIGHT, padx=2)
        tk.Button(self.pagination, text=">", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self._next).pack(side=tk.RIGHT, padx=2)

    def _prev(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._refresh()

    def _next(self):
        self.current_page += 1
        self._refresh()

    def open_add(self):
        if EditWindow.current_editor is not None:
            messagebox.showinfo("Внимание", "Окно редактирования уже открыто.", parent=self.root)
            return
        EditWindow(self.root, self.db, self.on_data_changed, None)

    def on_double_click(self, event):
        iid = self.tree.focus()
        if not iid:
            return
        if EditWindow.current_editor is not None:
            messagebox.showinfo("Внимание", "Окно редактирования уже открыто.", parent=self.root)
            return
        EditWindow(self.root, self.db, self.on_data_changed, int(iid))

    def on_data_changed(self):
        self._refresh()

    def change_min_counts(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Внимание", "Выберите хотя бы один материал.", parent=self.root)
            return
        ids = [int(i) for i in sel]
        cur_max = max(int(self.db.get_material(i)["MinCount"]) for i in ids)
        dlg = tk.Toplevel(self.root)
        dlg.title("Изменить минимальное количество")
        dlg.configure(bg=COLOR_MAIN_BG)
        dlg.transient(self.root)
        dlg.grab_set()
        tk.Label(dlg, text="Новое минимальное количество:", font=(FONT, 10),
                 bg=COLOR_MAIN_BG).pack(padx=16, pady=(12, 4))
        var = tk.StringVar(value=str(cur_max))
        ent = tk.Entry(dlg, textvariable=var, font=(FONT, 10))
        ent.pack(padx=16, pady=4)

        def apply():
            try:
                val = float(var.get())
                if val < 0:
                    raise ValueError
            except ValueError:
                messagebox.showerror("Ошибка", "Введите неотрицательное число.", parent=dlg)
                return
            self.db.update_min_counts(ids, val)
            self._refresh()
            dlg.destroy()

        tk.Button(dlg, text="Изменить", font=(FONT, 10), bg=COLOR_ACCENT, fg="white",
                  command=apply).pack(pady=10)
        dlg.update_idletasks()
        dlg.geometry("+%d+%d" % (self.root.winfo_rootx() + 200, self.root.winfo_rooty() + 220))


class EditWindow:
    current_editor = None

    def __init__(self, root, db, on_close, material_id):
        EditWindow.current_editor = self
        self.db = db
        self.on_close = on_close
        self.material_id = material_id
        self.image_path = tk.StringVar()

        self.win = tk.Toplevel(root)
        self.win.title("Редактирование материала" if material_id else "Добавление материала")
        self.win.configure(bg=COLOR_MAIN_BG)
        self.win.transient(root)
        self.win.grab_set()
        self.win.protocol("WM_DELETE_WINDOW", self._close)

        self.material_types = self.db.get_material_types()

        self._build_form()
        self._load_data()
        for var in (self.pack_var, self.stock_var, self.min_var, self.cost_var):
            var.trace_add("write", lambda *a: self._update_purchase_info())

    def _build_form(self):
        w = self.win
        form = tk.Frame(w, bg=COLOR_MAIN_BG)
        form.pack(padx=16, pady=10, fill=tk.BOTH, expand=True)

        row1 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row1.pack(fill=tk.X, pady=3)
        tk.Label(row1, text="Наименование:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.title_var = tk.StringVar()
        tk.Entry(row1, textvariable=self.title_var, font=(FONT, 10), width=40).pack(side=tk.LEFT)

        row2 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row2.pack(fill=tk.X, pady=3)
        tk.Label(row2, text="Тип материала:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.type_var = tk.StringVar(value=self.material_types[0] if self.material_types else "")
        ttk.Combobox(row2, textvariable=self.type_var, values=self.material_types,
                     state="readonly", width=38).pack(side=tk.LEFT)

        row3 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row3.pack(fill=tk.X, pady=3)
        tk.Label(row3, text="Количество на складе:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.stock_var = tk.StringVar(value="0")
        tk.Entry(row3, textvariable=self.stock_var, font=(FONT, 10), width=15).pack(side=tk.LEFT)
        tk.Label(row3, text="Ед. измерения:", font=(FONT, 10), bg=COLOR_MAIN_BG).pack(side=tk.LEFT, padx=(15, 4))
        self.unit_var = tk.StringVar()
        tk.Entry(row3, textvariable=self.unit_var, font=(FONT, 10), width=10).pack(side=tk.LEFT)

        row4 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row4.pack(fill=tk.X, pady=3)
        tk.Label(row4, text="Количество в упаковке:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.pack_var = tk.StringVar(value="0")
        tk.Entry(row4, textvariable=self.pack_var, font=(FONT, 10), width=15).pack(side=tk.LEFT)
        tk.Label(row4, text="Мин. количество:", font=(FONT, 10), bg=COLOR_MAIN_BG).pack(side=tk.LEFT, padx=(15, 4))
        self.min_var = tk.StringVar(value="0")
        tk.Entry(row4, textvariable=self.min_var, font=(FONT, 10), width=10).pack(side=tk.LEFT)

        row5 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row5.pack(fill=tk.X, pady=3)
        tk.Label(row5, text="Стоимость за единицу:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.cost_var = tk.StringVar(value="0")
        tk.Entry(row5, textvariable=self.cost_var, font=(FONT, 10), width=15).pack(side=tk.LEFT)

        row6 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row6.pack(fill=tk.X, pady=3)
        tk.Label(row6, text="Изображение:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="w").pack(side=tk.LEFT)
        self.image_entry = tk.Entry(row6, textvariable=self.image_path, font=(FONT, 10), width=28,
                                    state="readonly")
        self.image_entry.pack(side=tk.LEFT)
        tk.Button(row6, text="Выбрать", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self.choose_image).pack(side=tk.LEFT, padx=4)

        row7 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row7.pack(fill=tk.X, pady=3)
        tk.Label(row7, text="Подробное описание:", font=(FONT, 10), bg=COLOR_MAIN_BG, width=22,
                 anchor="nw").pack(side=tk.LEFT, anchor="n")
        self.desc_text = tk.Text(row7, font=(FONT, 10), width=40, height=4)
        self.desc_text.pack(side=tk.LEFT)

        row8 = tk.Frame(form, bg=COLOR_MAIN_BG)
        row8.pack(fill=tk.X, pady=(10, 3))
        tk.Label(row8, text="Поставщики:", font=(FONT, 10, "bold"), bg=COLOR_MAIN_BG).pack(side=tk.LEFT)
        self.supplier_combo_var = tk.StringVar()
        self._suppliers = [r[0] for r in self.db.conn.execute(
            "SELECT Title FROM Supplier ORDER BY Title").fetchall()]
        ttk.Combobox(row8, textvariable=self.supplier_combo_var, values=self._suppliers,
                     width=30).pack(side=tk.LEFT, padx=6)
        tk.Button(row8, text="Добавить", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self.add_supplier).pack(side=tk.LEFT)
        tk.Button(row8, text="Удалить", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self.remove_supplier).pack(side=tk.LEFT, padx=4)

        self.supplier_list = tk.Listbox(form, font=(FONT, 10), height=5, width=50)
        self.supplier_list.pack(fill=tk.X, pady=4)

        self.purchase_info = tk.Label(form, text="", font=(FONT, 10, "bold"),
                                      bg=COLOR_ADD_BG, fg="#000000", anchor="w", justify="left")
        self.purchase_info.pack(fill=tk.X, pady=6)

        actions = tk.Frame(w, bg=COLOR_MAIN_BG)
        actions.pack(fill=tk.X, padx=16, pady=10)
        tk.Button(actions, text="Сохранить", font=(FONT, 10, "bold"), bg=COLOR_ACCENT, fg="white",
                  command=self.save).pack(side=tk.RIGHT)
        if self.material_id:
            tk.Button(actions, text="Удалить", font=(FONT, 10, "bold"), bg=COLOR_MAIN_BG,
                      command=self.delete_material).pack(side=tk.RIGHT, padx=8)
        tk.Button(actions, text="Отмена", font=(FONT, 10), bg=COLOR_MAIN_BG,
                  command=self._close).pack(side=tk.RIGHT)

    def _load_data(self):
        if self.material_id:
            m = self.db.get_material(self.material_id)
            if m:
                self.title_var.set(m["Title"])
                self.type_var.set(m["Type"])
                self.stock_var.set(str(int(m["CountInStock"])) if m["CountInStock"] is not None else "0")
                self.unit_var.set(m["Unit"])
                self.pack_var.set(str(int(m["CountInPack"])))
                self.min_var.set(str(int(m["MinCount"])))
                self.cost_var.set(str(m["Cost"]))
                self.image_path.set(m["Image"] or "")
                self.desc_text.insert("1.0", m["Description"] or "")
                for s in self.db.get_suppliers_for_material(self.material_id):
                    self.supplier_list.insert(tk.END, s)
        self._update_purchase_info()

    def choose_image(self):
        path = filedialog.askopenfilename(
            title="Выберите изображение",
            filetypes=[("Изображения", "*.png *.jpg *.jpeg *.gif *.bmp")])
        if path:
            name = os.path.basename(path)
            self.image_path.set(name)

    def add_supplier(self):
        val = self.supplier_combo_var.get().strip()
        if not val:
            return
        existing = list(self.supplier_list.get(0, tk.END))
        if val in existing:
            return
        self.supplier_list.insert(tk.END, val)

    def remove_supplier(self):
        sel = self.supplier_list.curselection()
        for i in reversed(sel):
            self.supplier_list.delete(i)

    def _update_purchase_info(self):
        try:
            stock = float(self.stock_var.get() or 0)
            minc = float(self.min_var.get() or 0)
            pack = float(self.pack_var.get() or 1)
            cost = float(self.cost_var.get() or 0)
        except ValueError:
            self.purchase_info.config(text="Введите корректные числа для расчёта закупки.")
            return
        if pack <= 0:
            pack = 1
        if stock >= minc:
            self.purchase_info.config(text="Закупка не требуется: материалов достаточно на складе.")
            return
        diff = minc - stock
        needed_packs = int(-(-diff // pack))
        needed_qty = int(needed_packs * pack)
        amount = needed_qty * cost
        self.purchase_info.config(
            text=("Минимальная партия для закупки:\n"
                  "необходимо %d шт (это %d упаковок по %d шт), сумма закупки = %s") %
                 (needed_qty, needed_packs, int(pack), format_cost(amount)))

    def _validate(self):
        title = self.title_var.get().strip()
        if not title:
            return "Укажите наименование материала."
        try:
            cost = float(self.cost_var.get())
            if cost < 0:
                raise ValueError
        except ValueError:
            return "Стоимость должна быть неотрицательным числом."
        try:
            minc = float(self.min_var.get())
            if minc < 0:
                raise ValueError
        except ValueError:
            return "Минимальное количество не может быть отрицательным."
        if not self.type_var.get():
            return "Выберите тип материала."
        return None

    def save(self):
        err = self._validate()
        if err:
            messagebox.showerror("Ошибка", err, parent=self.win)
            return
        title = self.title_var.get().strip()
        mtype_row = self.db.conn.execute(
            "SELECT ID FROM MaterialType WHERE Title = ?", (self.type_var.get(),)).fetchone()
        mtype_id = mtype_row[0]
        try:
            stock = float(self.stock_var.get() or 0)
        except ValueError:
            stock = 0
        unit = self.unit_var.get().strip()
        try:
            pack = int(float(self.pack_var.get() or 0))
        except ValueError:
            pack = 0
        minc = float(self.min_var.get())
        cost = float(self.cost_var.get())
        image = self.image_path.get().strip()
        desc = self.desc_text.get("1.0", tk.END).strip()

        if self.material_id:
            self.db.update_material(self.material_id, title, mtype_id, stock, unit,
                                    pack, minc, cost, image, desc)
            supplier_names = list(self.supplier_list.get(0, tk.END))
            supplier_ids = self.db.conn.execute(
                "SELECT ID FROM Supplier WHERE Title IN (%s)"
                % ",".join("?" * len(supplier_names)), supplier_names).fetchall()
            self.db.replace_suppliers(self.material_id, [r[0] for r in supplier_ids])
        else:
            new_id = self.db.insert_material(title, mtype_id, stock, unit, pack, minc, cost, image, desc)
            supplier_names = list(self.supplier_list.get(0, tk.END))
            supplier_ids = self.db.conn.execute(
                "SELECT ID FROM Supplier WHERE Title IN (%s)"
                % ",".join("?" * len(supplier_names)), supplier_names).fetchall()
            self.db.replace_suppliers(new_id, [r[0] for r in supplier_ids])

        self._close()

    def delete_material(self):
        if not self.material_id:
            return
        if self.db.material_in_product(self.material_id):
            messagebox.showerror(
                "Невозможно удалить",
                "Материал используется при производстве продукции и не может быть удалён.",
                parent=self.win)
            return
        if messagebox.askyesno("Удаление",
                               "Удалить материал из базы данных?", parent=self.win):
            self.db.delete_material(self.material_id)
            self._close()

    def _close(self):
        EditWindow.current_editor = None
        self.on_close()
        self.win.destroy()


def main():
    db = Database()
    db.load_data()
    root = tk.Tk()

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Material.Treeview", rowheight=24, font=(FONT, 9),
                    background=COLOR_MAIN_BG, fieldbackground=COLOR_MAIN_BG)
    style.configure("Material.Treeview.Heading", font=(FONT, 9, "bold"),
                    background=COLOR_MAIN_BG)

    total = db.get_total_count()
    rows = min(15, max(total, 5))
    height = 220 + rows * 30
    root.geometry("1280x%d" % height)

    MaterialListWindow(root, db)
    root.mainloop()


if __name__ == "__main__":
    main()