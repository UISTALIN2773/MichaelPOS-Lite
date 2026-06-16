import os
import sqlite3
import datetime
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

DB_NAME = "ventas_smc.db"
PURPLE = "#6A0DAD"
PURPLE_DARK = "#4B0A7A"
PURPLE_LIGHT = "#8E3FD6"
VERSION = "v1.0.0"


class Database:
    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.db_path = os.path.join(base_dir, DB_NAME)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        self._seed_demo_data()
        self._ensure_seller_column()
        self._ensure_unique_products()
        self._ensure_product_code_column()

    def _create_tables(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                category TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL DEFAULT (datetime('now','localtime')),
                total REAL NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sale_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                price REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (sale_id) REFERENCES sales(id),
                FOREIGN KEY (product_id) REFERENCES products(id)
            )
            """
        )
        self.conn.commit()

    def _seed_demo_data(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM products")
        count = cur.fetchone()["c"]
        if count == 0:
            demo = [
                ("Gaseosa 500ml", 3.5, 40, "Bebidas"),
                ("Agua 600ml", 2.0, 60, "Bebidas"),
                ("Chocolate Bar", 4.0, 25, "Snacks"),
                ("Papitas", 3.0, 50, "Snacks"),
                ("Arroz 1kg", 6.0, 30, "Abarrotes"),
                ("Aceite 1L", 12.0, 20, "Abarrotes"),
                ("Detergente 500g", 8.5, 18, "Limpieza"),
                ("Shampoo 250ml", 10.0, 15, "Higiene"),
            ]
            cur.executemany(
                "INSERT INTO products(name, price, stock, category) VALUES (?, ?, ?, ?)",
                demo,
            )
            self.conn.commit()

    def _ensure_seller_column(self):
        cur = self.conn.cursor()
        cur.execute("PRAGMA table_info(sales)")
        cols = [r["name"] for r in cur.fetchall()]
        self.has_seller = "seller" in cols
        if not self.has_seller:
            cur.execute("ALTER TABLE sales ADD COLUMN seller TEXT")
            self.conn.commit()
            self.has_seller = True

    def _ensure_unique_products(self):
        cur = self.conn.cursor()
        cur.execute("SELECT name, COUNT(*) AS c FROM products GROUP BY name HAVING c>1")
        dups = cur.fetchall()
        if dups:
            for d in dups:
                name = d["name"]
                cur.execute("SELECT id FROM products WHERE name=? ORDER BY id ASC", (name,))
                ids = [r["id"] for r in cur.fetchall()]
                for idx, pid in enumerate(ids):
                    if idx == 0:
                        continue
                    cur.execute("UPDATE products SET name=? WHERE id=?", (f"{name} ({idx+1})", pid))
            self.conn.commit()
        try:
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_products_name_unique ON products(name)")
            self.conn.commit()
        except sqlite3.Error:
            pass

    def _ensure_product_code_column(self):
        cur = self.conn.cursor()
        cur.execute("PRAGMA table_info(products)")
        cols = [r["name"] for r in cur.fetchall()]
        if "code" not in cols:
            cur.execute("ALTER TABLE products ADD COLUMN code TEXT")
            self.conn.commit()

    def add_product(self, name, price, stock, category):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO products(name, price, stock, category) VALUES (?, ?, ?, ?)",
            (name, round(float(price), 2), int(stock), category or None),
        )
        self.conn.commit()

    def update_product(self, pid, name, price, stock, category):
        cur = self.conn.cursor()
        cur.execute(
            "UPDATE products SET name=?, price=?, stock=?, category=? WHERE id=?",
            (name, round(float(price), 2), int(stock), category or None, pid),
        )
        self.conn.commit()

    def delete_product(self, pid):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM products WHERE id=?", (pid,))
        self.conn.commit()

    def get_products(self, search=""):
        cur = self.conn.cursor()
        if search:
            s = f"%{search.strip()}%"
            cur.execute(
                "SELECT * FROM products WHERE name LIKE ? OR category LIKE ? OR code LIKE ? ORDER BY name ASC",
                (s, s, s),
            )
        else:
            cur.execute("SELECT * FROM products ORDER BY name ASC")
        return cur.fetchall()

    def get_product(self, pid):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM products WHERE id=?", (pid,))
        return cur.fetchone()

    def create_sale(self, items, seller=None):
        cur = self.conn.cursor()
        total = round(sum((it["price"] * it["quantity"]) for it in items), 2)
        cur.execute("BEGIN")
        try:
            if getattr(self, "has_seller", False):
                cur.execute("INSERT INTO sales(total, seller) VALUES (?, ?)", (total, seller))
            else:
                cur.execute("INSERT INTO sales(total) VALUES (?)", (total,))
            sale_id = cur.lastrowid
            for it in items:
                cur.execute("SELECT stock FROM products WHERE id=?", (it["product_id"],))
                row = cur.fetchone()
                if not row or row["stock"] < it["quantity"]:
                    raise ValueError("Stock insuficiente")
                new_stock = row["stock"] - it["quantity"]
                cur.execute(
                    "UPDATE products SET stock=? WHERE id=?",
                    (new_stock, it["product_id"]),
                )
                subtotal = round(it["price"] * it["quantity"], 2)
                cur.execute(
                    "INSERT INTO sale_items(sale_id, product_id, quantity, price, subtotal) VALUES (?, ?, ?, ?, ?)",
                    (sale_id, it["product_id"], it["quantity"], round(it["price"], 2), subtotal),
                )
            self.conn.commit()
            return sale_id, total
        except Exception:
            self.conn.rollback()
            raise

    def get_sales(self, date_from=None, date_to=None):
        cur = self.conn.cursor()
        if date_from and date_to:
            cur.execute(
                "SELECT * FROM sales WHERE date(date) BETWEEN date(?) AND date(?) ORDER BY date DESC",
                (date_from, date_to),
            )
        elif date_from:
            cur.execute(
                "SELECT * FROM sales WHERE date(date) >= date(?) ORDER BY date DESC",
                (date_from,),
            )
        elif date_to:
            cur.execute(
                "SELECT * FROM sales WHERE date(date) <= date(?) ORDER BY date DESC",
                (date_to,),
            )
        else:
            cur.execute("SELECT * FROM sales ORDER BY date DESC")
        return cur.fetchall()

    def get_sale_items(self, sale_id):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT si.*, p.name AS product_name
            FROM sale_items si
            JOIN products p ON p.id = si.product_id
            WHERE si.sale_id=?
            ORDER BY si.id ASC
            """,
            (sale_id,),
        )
        return cur.fetchall()

    def stats_today_total(self):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT COALESCE(SUM(total),0) AS s FROM sales WHERE date(date)=date('now','localtime')"
        )
        return float(cur.fetchone()["s"])

    def stats_inventory_count(self):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM products")
        return int(cur.fetchone()["c"])

    def stats_low_stock_count(self, threshold=5):
        cur = self.conn.cursor()
        cur.execute("SELECT COUNT(*) AS c FROM products WHERE stock<=?", (threshold,))
        return int(cur.fetchone()["c"])

    def get_sales_last_days(self, days=7):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT date(date) AS d, COALESCE(SUM(total),0) AS s
            FROM sales
            WHERE date(date) >= date('now','localtime', ?)
            GROUP BY d
            ORDER BY d ASC
            """,
            (f"-{days-1} day",),
        )
        return cur.fetchall()

    def stats_top_product(self):
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT p.name AS name, COALESCE(SUM(si.quantity),0) AS qty
            FROM sale_items si
            JOIN products p ON p.id = si.product_id
            GROUP BY si.product_id
            ORDER BY qty DESC
            LIMIT 1
            """
        )
        r = cur.fetchone()
        if r:
            return r["name"], int(r["qty"])
        return None, 0

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Ventas e Inventario SMC")
        self.geometry("1000x700")
        self.db = Database()
        self.cart = {}
        self._setup_style()
        self._build_ui()
        self._refresh_all()

    def _setup_style(self):
        s = ttk.Style()
        try:
            s.theme_use("clam")
        except tk.TclError:
            pass
        s.configure("Purple.TFrame", background=PURPLE)
        s.configure("Footer.TFrame", background="#e0e0e0")
        s.configure("Card.TFrame", background="white")
        s.configure("Card.TLabel", background="white", foreground="#333", font=("Segoe UI", 11, "bold"))
        s.configure("Purple.TLabel", background=PURPLE, foreground="white", font=("Segoe UI", 12, "bold"))
        s.configure("Purple.TButton", background=PURPLE, foreground="white")
        s.map("Purple.TButton", background=[("active", PURPLE_LIGHT)])
        s.configure("Accent.TButton", background=PURPLE_DARK, foreground="white")
        s.map("Accent.TButton", background=[("active", PURPLE_LIGHT)])

    def _build_ui(self):
        top = ttk.Frame(self, style="Purple.TFrame", padding=12)
        top.pack(side=tk.TOP, fill=tk.X)
        left_header = ttk.Frame(top, style="Purple.TFrame")
        left_header.pack(side=tk.LEFT)
        ttk.Label(left_header, text="SMC SISTEMAS & HOSTING", style="Purple.TLabel").pack(side=tk.TOP, anchor="w")
        ttk.Label(left_header, text=f"Versión {VERSION}", style="Purple.TLabel").pack(side=tk.TOP, anchor="w")
        self.header_status = ttk.Label(top, text="Listo", style="Purple.TLabel")
        self.header_status.pack(side=tk.RIGHT)

        cards = ttk.Frame(self, padding=10)
        cards.pack(side=tk.TOP, fill=tk.X)
        self.card_frames = []
        for _ in range(4):
            f = ttk.Frame(cards, style="Card.TFrame", padding=10)
            f.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=6)
            self.card_frames.append(f)
        self.card1 = ttk.Label(self.card_frames[0], text="📦 Total de productos\n0", style="Card.TLabel")
        self.card2 = ttk.Label(self.card_frames[1], text="💰 Ventas del día\nS/0.00", style="Card.TLabel")
        self.card3 = ttk.Label(self.card_frames[2], text="⚠️ Stock bajo\n0", style="Card.TLabel")
        self.card4 = ttk.Label(self.card_frames[3], text="🔝 Producto más vendido\n-", style="Card.TLabel")
        self.card1.pack()
        self.card2.pack()
        self.card3.pack()
        self.card4.pack()

        nb = ttk.Notebook(self)
        nb.pack(fill=tk.BOTH, expand=True)

        self.sales_tab = ttk.Frame(nb, padding=10)
        self.inventory_tab = ttk.Frame(nb, padding=10)
        self.reports_tab = ttk.Frame(nb, padding=10)

        nb.add(self.sales_tab, text="Ventas")
        nb.add(self.inventory_tab, text="Inventario")
        nb.add(self.reports_tab, text="Reportes")

        self._build_sales_tab()
        self._build_inventory_tab()
        self._build_reports_tab()

    def _money(self, v):
        return f"S/{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    def _build_sales_tab(self):
        left = ttk.Frame(self.sales_tab)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        right = ttk.Frame(self.sales_tab)
        right.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        sf = ttk.Frame(left)
        sf.pack(fill=tk.X)
        self.scanner_label = ttk.Label(sf, text="Escáner activo", foreground="white", background="green")
        self.scanner_label.pack(side=tk.LEFT, padx=6)
        ttk.Label(sf, text="Buscar por código o nombre:").pack(side=tk.LEFT)
        self.search_var = tk.StringVar()
        se = ttk.Entry(sf, textvariable=self.search_var)
        se.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        se.bind("<KeyRelease>", lambda e: self._refresh_products())

        self.products_tv = ttk.Treeview(left, columns=("id", "name", "price", "stock", "category"), show="headings", height=18)
        for c, t, w in [
            ("id", "ID", 50),
            ("name", "Producto", 220),
            ("price", "Precio", 90),
            ("stock", "Stock", 80),
            ("category", "Categoría", 120),
        ]:
            self.products_tv.heading(c, text=t)
            self.products_tv.column(c, width=w, anchor=tk.W)
        self.products_tv.pack(fill=tk.BOTH, expand=True, pady=8)
        self.products_tv.tag_configure("zero", foreground="red")

        add_frame = ttk.Frame(left)
        add_frame.pack(fill=tk.X)
        ttk.Label(add_frame, text="Cantidad:").pack(side=tk.LEFT)
        self.qty_var = tk.StringVar(value="1")
        qty_entry = ttk.Entry(add_frame, textvariable=self.qty_var, width=8)
        qty_entry.pack(side=tk.LEFT, padx=6)
        ttk.Button(add_frame, text="Agregar al carrito", style="Accent.TButton", command=self._add_selected_to_cart).pack(side=tk.LEFT, padx=6)
        self.add_status_label = ttk.Label(add_frame, text="")
        self.add_status_label.pack(side=tk.LEFT, padx=6)

        seller_frame = ttk.Frame(right)
        seller_frame.pack(fill=tk.X)
        ttk.Label(seller_frame, text="Vendedor:").pack(side=tk.LEFT)
        self.seller_var = tk.StringVar(value="Cajero")
        ttk.Entry(seller_frame, textvariable=self.seller_var, width=20).pack(side=tk.LEFT, padx=6)

        self.cart_tv = ttk.Treeview(right, columns=("name", "qty", "price", "subtotal"), show="headings", height=16)
        for c, t, w in [
            ("name", "Producto", 220),
            ("qty", "Cant.", 70),
            ("price", "Precio", 90),
            ("subtotal", "Subtotal", 100),
        ]:
            self.cart_tv.heading(c, text=t)
            self.cart_tv.column(c, width=w, anchor=tk.W)
        self.cart_tv.pack(fill=tk.BOTH, expand=True, pady=8)

        rf = ttk.Frame(right)
        rf.pack(fill=tk.X)
        ttk.Button(rf, text="Agregar seleccionado", command=self._add_selected_to_cart).pack(side=tk.LEFT, padx=4)
        ttk.Button(rf, text="Quitar seleccionado", command=self._remove_selected_cart).pack(side=tk.LEFT, padx=4)
        ttk.Button(rf, text="Vaciar carrito", command=self._clear_cart).pack(side=tk.LEFT, padx=4)
        self.total_label = ttk.Label(rf, text="Total: S/0.00", font=("Segoe UI", 16, "bold"), foreground="darkgreen")
        self.total_label.pack(side=tk.RIGHT)

        ttk.Button(right, text="PROCESAR VENTA", style="Accent.TButton", command=self._process_sale).pack(side=tk.RIGHT, pady=8)

    def _build_inventory_tab(self):
        top = ttk.Frame(self.inventory_tab)
        top.pack(fill=tk.X)
        ttk.Label(top, text="Buscar:").pack(side=tk.LEFT)
        self.inv_search_var = tk.StringVar()
        inv_entry = ttk.Entry(top, textvariable=self.inv_search_var)
        inv_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=6)
        inv_entry.bind("<KeyRelease>", lambda e: self._refresh_inventory())

        self.inv_tv = ttk.Treeview(self.inventory_tab, columns=("id", "name", "price", "stock", "category"), show="headings", height=14)
        for c, t, w in [
            ("id", "ID", 50),
            ("name", "Producto", 220),
            ("price", "Precio", 90),
            ("stock", "Stock", 80),
            ("category", "Categoría", 120),
        ]:
            self.inv_tv.heading(c, text=t)
            self.inv_tv.column(c, width=w, anchor=tk.W)
        self.inv_tv.pack(fill=tk.BOTH, expand=True, pady=8)
        self.inv_tv.bind("<<TreeviewSelect>>", lambda e: self._fill_form_from_selection())
        self.inv_tv.tag_configure("zero", foreground="red")

        form = ttk.LabelFrame(self.inventory_tab, text="Producto")
        form.pack(fill=tk.X, pady=8)
        self.f_name = tk.StringVar()
        self.f_price = tk.StringVar()
        self.f_stock = tk.StringVar()
        self.f_category = tk.StringVar()
        ttk.Label(form, text="Nombre").grid(row=0, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.f_name).grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        ttk.Label(form, text="Precio").grid(row=0, column=2, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.f_price).grid(row=0, column=3, sticky="ew", padx=6, pady=4)
        ttk.Label(form, text="Stock").grid(row=1, column=0, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.f_stock).grid(row=1, column=1, sticky="ew", padx=6, pady=4)
        ttk.Label(form, text="Categoría").grid(row=1, column=2, sticky="w", padx=6, pady=4)
        ttk.Entry(form, textvariable=self.f_category).grid(row=1, column=3, sticky="ew", padx=6, pady=4)
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        bf = ttk.Frame(self.inventory_tab)
        bf.pack(fill=tk.X)
        ttk.Button(bf, text="Agregar", style="Accent.TButton", command=self._inv_add).pack(side=tk.LEFT, padx=4)
        ttk.Button(bf, text="Editar", command=self._inv_edit).pack(side=tk.LEFT, padx=4)
        ttk.Button(bf, text="Eliminar", command=self._inv_delete).pack(side=tk.LEFT, padx=4)

    def _build_history_tab(self):
        filt = ttk.Frame(self.history_tab)
        filt.pack(fill=tk.X)
        ttk.Label(filt, text="Desde (YYYY-MM-DD):").pack(side=tk.LEFT)
        self.h_from = tk.StringVar()
        ttk.Entry(filt, textvariable=self.h_from, width=12).pack(side=tk.LEFT, padx=6)
        ttk.Label(filt, text="Hasta (YYYY-MM-DD):").pack(side=tk.LEFT)
        self.h_to = tk.StringVar()
        ttk.Entry(filt, textvariable=self.h_to, width=12).pack(side=tk.LEFT, padx=6)
        ttk.Button(filt, text="Filtrar", command=self._refresh_history).pack(side=tk.LEFT, padx=6)

        self.sales_tv = ttk.Treeview(self.history_tab, columns=("id", "date", "total"), show="headings", height=12)
        for c, t, w in [
            ("id", "ID", 60),
            ("date", "Fecha", 200),
            ("total", "Total", 120),
        ]:
            self.sales_tv.heading(c, text=t)
            self.sales_tv.column(c, width=w, anchor=tk.W)
        self.sales_tv.pack(fill=tk.BOTH, expand=True, pady=8)
        self.sales_tv.bind("<<TreeviewSelect>>", lambda e: self._refresh_sale_items())

        self.sale_items_tv = ttk.Treeview(self.history_tab, columns=("name", "qty", "price", "subtotal"), show="headings", height=8)
        for c, t, w in [
            ("name", "Producto", 220),
            ("qty", "Cant.", 70),
            ("price", "Precio", 90),
            ("subtotal", "Subtotal", 100),
        ]:
            self.sale_items_tv.heading(c, text=t)
            self.sale_items_tv.column(c, width=w, anchor=tk.W)
        self.sale_items_tv.pack(fill=tk.BOTH, expand=True, pady=6)

    def _build_reports_tab(self):
        rf = ttk.Frame(self.reports_tab)
        rf.pack(fill=tk.X)
        ttk.Label(rf, text="Desde (YYYY-MM-DD):").pack(side=tk.LEFT)
        self.r_from = tk.StringVar()
        ttk.Entry(rf, textvariable=self.r_from, width=12).pack(side=tk.LEFT, padx=6)
        ttk.Label(rf, text="Hasta (YYYY-MM-DD):").pack(side=tk.LEFT)
        self.r_to = tk.StringVar()
        ttk.Entry(rf, textvariable=self.r_to, width=12).pack(side=tk.LEFT, padx=6)
        ttk.Button(rf, text="Exportar a CSV (Excel)", style="Accent.TButton", command=self._export_csv).pack(side=tk.LEFT, padx=6)
        ttk.Button(rf, text="Gráfico 7 días", command=self._render_sales_chart).pack(side=tk.LEFT, padx=6)
        self.chart_frame = ttk.Frame(self.reports_tab)
        self.chart_frame.pack(fill=tk.BOTH, expand=True, pady=8)

        footer = ttk.Frame(self, style="Footer.TFrame", padding=8)
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        self.footer_status = ttk.Label(footer, text="Estado del sistema: OK")
        self.footer_status.pack(side=tk.LEFT)
        ttk.Label(footer, text="SMC SISTEMAS & HOSTING • soporte@smc.com • +51 999 999 999").pack(side=tk.RIGHT)

    def _refresh_all(self):
        self._refresh_products()
        self._refresh_inventory()
        self._update_stats()
        self._refresh_cart_view()

    def _update_stats(self):
        total = self.db.stats_today_total()
        inv = self.db.stats_inventory_count()
        low = self.db.stats_low_stock_count()
        tp_name, tp_qty = self.db.stats_top_product()
        tp_text = tp_name or "-"
        self.card1.config(text=f"📦 Total de productos\n{inv}")
        self.card2.config(text=f"💰 Ventas del día\n{self._money(total)}")
        self.card3.config(text=f"⚠️ Productos con stock bajo\n{low}")
        self.card4.config(text=f"🔝 Producto más vendido\n{tp_text} ({tp_qty})")

    def _refresh_products(self):
        search = self.search_var.get()
        rows = self.db.get_products(search)
        for i in self.products_tv.get_children():
            self.products_tv.delete(i)
        for r in rows:
            tags = ("zero",) if int(r["stock"]) == 0 else ()
            self.products_tv.insert("", tk.END, values=(r["id"], r["name"], self._money(r["price"]), r["stock"], r["category"] or ""), tags=tags)

    def _add_selected_to_cart(self):
        sel = self.products_tv.selection()
        if not sel:
            return
        qty = 1
        try:
            qty = int(self.qty_var.get())
            if qty <= 0:
                raise ValueError
        except Exception:
            messagebox.showerror("Error", "Cantidad inválida")
            return
        item = self.products_tv.item(sel[0])
        vals = item["values"]
        pid = int(vals[0])
        name = str(vals[1])
        price_text = str(vals[2]).replace("S/", "").replace(".", "").replace(",", ".")
        try:
            price = float(price_text)
        except Exception:
            pr = self.db.get_product(pid)
            price = float(pr["price"])
        entry = self.cart.get(pid)
        if entry:
            entry["quantity"] += qty
        else:
            self.cart[pid] = {"product_id": pid, "name": name, "price": price, "quantity": qty}
        self._refresh_cart_view()
        self.add_status_label.config(text=f"Agregado: {name} x{qty}")
        self.after(800, lambda: self.add_status_label.config(text=""))

    def _refresh_cart_view(self):
        for i in self.cart_tv.get_children():
            self.cart_tv.delete(i)
        total = 0.0
        for pid, it in self.cart.items():
            subtotal = round(it["price"] * it["quantity"], 2)
            total += subtotal
            self.cart_tv.insert("", tk.END, values=(it["name"], it["quantity"], self._money(it["price"]), self._money(subtotal)))
        self.total_label.config(text=f"Total: {self._money(round(total,2))}")

    def _remove_selected_cart(self):
        sel = self.cart_tv.selection()
        if not sel:
            return
        item = self.cart_tv.item(sel[0])
        vals = item["values"]
        name = vals[0]
        pid_to_remove = None
        for pid, it in list(self.cart.items()):
            if it["name"] == name:
                pid_to_remove = pid
                break
        if pid_to_remove is not None:
            del self.cart[pid_to_remove]
        self._refresh_cart_view()

    def _clear_cart(self):
        self.cart = {}
        self._refresh_cart_view()

    def _process_sale(self):
        if not self.cart:
            messagebox.showwarning("Atención", "El carrito está vacío")
            return
        items = list(self.cart.values())
        try:
            seller = self.seller_var.get().strip() or None
            sale_id, total = self.db.create_sale(items, seller)
            self.cart = {}
            self._refresh_all()
            self._print_ticket(sale_id)
            messagebox.showinfo("Venta procesada", f"Venta #{sale_id} por {self._money(total)}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _refresh_inventory(self):
        search = self.inv_search_var.get()
        rows = self.db.get_products(search)
        for i in self.inv_tv.get_children():
            self.inv_tv.delete(i)
        for r in rows:
            tags = ("zero",) if int(r["stock"]) == 0 else ()
            self.inv_tv.insert("", tk.END, values=(r["id"], r["name"], self._money(r["price"]), r["stock"], r["category"] or ""), tags=tags)

    def _fill_form_from_selection(self):
        sel = self.inv_tv.selection()
        if not sel:
            return
        vals = self.inv_tv.item(sel[0])["values"]
        self.f_name.set(vals[1])
        try:
            p = str(vals[2]).replace("S/", "").replace(".", "").replace(",", ".")
            self.f_price.set(str(float(p)))
        except Exception:
            self.f_price.set("0")
        self.f_stock.set(str(vals[3]))
        self.f_category.set(str(vals[4]))

    def _inv_add(self):
        name = self.f_name.get().strip()
        price = self.f_price.get().strip()
        stock = self.f_stock.get().strip()
        cat = self.f_category.get().strip()
        if not name or not price or not stock:
            messagebox.showerror("Error", "Complete nombre, precio y stock")
            return
        try:
            float(price)
            int(stock)
        except Exception:
            messagebox.showerror("Error", "Precio/stock inválidos")
            return
        self.db.add_product(name, price, stock, cat)
        self._refresh_inventory()
        self._refresh_products()
        self._update_stats()
        self.f_name.set("")
        self.f_price.set("")
        self.f_stock.set("")
        self.f_category.set("")

    def _get_selected_product_id(self):
        sel = self.inv_tv.selection()
        if not sel:
            return None
        vals = self.inv_tv.item(sel[0])["values"]
        return int(vals[0])

    def _inv_edit(self):
        pid = self._get_selected_product_id()
        if pid is None:
            messagebox.showwarning("Atención", "Seleccione un producto")
            return
        name = self.f_name.get().strip()
        price = self.f_price.get().strip()
        stock = self.f_stock.get().strip()
        cat = self.f_category.get().strip()
        if not name or not price or not stock:
            messagebox.showerror("Error", "Complete nombre, precio y stock")
            return
        try:
            float(price)
            int(stock)
        except Exception:
            messagebox.showerror("Error", "Precio/stock inválidos")
            return
        self.db.update_product(pid, name, price, stock, cat)
        self._refresh_inventory()
        self._refresh_products()
        self._update_stats()

    def _inv_delete(self):
        pid = self._get_selected_product_id()
        if pid is None:
            messagebox.showwarning("Atención", "Seleccione un producto")
            return
        if not messagebox.askyesno("Confirmar", "¿Eliminar producto?"):
            return
        self.db.delete_product(pid)
        self._refresh_inventory()
        self._refresh_products()
        self._update_stats()

    def _refresh_history(self):
        date_from = self.h_from.get().strip() or None
        date_to = self.h_to.get().strip() or None
        rows = self.db.get_sales(date_from, date_to)
        for i in self.sales_tv.get_children():
            self.sales_tv.delete(i)
        for r in rows:
            self.sales_tv.insert("", tk.END, values=(r["id"], r["date"], self._money(r["total"])))
        self._refresh_sale_items()

    def _refresh_sale_items(self):
        for i in self.sale_items_tv.get_children():
            self.sale_items_tv.delete(i)
        sel = self.sales_tv.selection()
        if not sel:
            return
        vals = self.sales_tv.item(sel[0])["values"]
        sale_id = int(vals[0])
        items = self.db.get_sale_items(sale_id)
        for it in items:
            self.sale_items_tv.insert("", tk.END, values=(it["product_name"], it["quantity"], self._money(it["price"]), self._money(it["subtotal"])))

    def _export_csv(self):
        date_from = self.r_from.get().strip() or None
        date_to = self.r_to.get().strip() or None
        rows = self.db.get_sales(date_from, date_to)
        if not rows:
            messagebox.showwarning("Atención", "No hay ventas en el rango")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            title="Guardar reporte CSV",
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["ID Venta", "Fecha", "Total"])
            for r in rows:
                w.writerow([r["id"], r["date"], f"{r['total']:.2f}"])
            w.writerow([])
            w.writerow(["Detalle"])
            for r in rows:
                items = self.db.get_sale_items(r["id"])
                w.writerow([f"Venta {r['id']}"])
                w.writerow(["Producto", "Cantidad", "Precio", "Subtotal"])
                for it in items:
                    w.writerow([it["product_name"], it["quantity"], f"{it['price']:.2f}", f"{it['subtotal']:.2f}"])
                w.writerow([])
        messagebox.showinfo("Exportado", "Reporte exportado a CSV. Compatible con Excel.")

    def _print_ticket(self, sale_id):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        tickets_dir = os.path.join(base_dir, "tickets")
        try:
            os.makedirs(tickets_dir, exist_ok=True)
        except Exception:
            tickets_dir = base_dir
        cur = self.db.conn.cursor()
        cur.execute("SELECT * FROM sales WHERE id=?", (sale_id,))
        sale = cur.fetchone()
        items = self.db.get_sale_items(sale_id)
        dt = sale["date"]
        total = float(sale["total"])
        seller = sale["seller"] if "seller" in sale.keys() else None
        lines = []
        lines.append("SISTEMA SMC".center(32))
        lines.append(dt.center(32))
        if seller:
            lines.append(("Vendedor: " + seller)[:32])
        lines.append("-" * 32)
        for it in items:
            name = str(it["product_name"])[:32]
            qty = int(it["quantity"])
            price = float(it["price"])
            subtotal = float(it["subtotal"])
            lines.append(name)
            lines.append(f"x{qty}  S/{price:.2f}  S/{subtotal:.2f}")
        lines.append("-" * 32)
        lines.append(f"TOTAL: {self._money(total)}".rjust(32))
        lines.append("\n")
        path = os.path.join(tickets_dir, f"ticket_{sale_id}.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _render_sales_chart(self):
        for w in self.chart_frame.winfo_children():
            w.destroy()
        try:
            import matplotlib
            import matplotlib.pyplot as plt
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        except Exception:
            ttk.Label(self.chart_frame, text="Instale matplotlib para ver el gráfico").pack()
            return
        rows = self.db.get_sales_last_days(7)
        dates = [r["d"] for r in rows]
        totals = [float(r["s"]) for r in rows]
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.bar(dates, totals, color=PURPLE_LIGHT)
        ax.set_title("Ventas últimos 7 días")
        ax.set_ylabel("Total (S/)")
        ax.set_xticklabels(dates, rotation=30, ha="right")
        canvas = FigureCanvasTkAgg(fig, master=self.chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        try:
            plt.close(fig)
        except Exception:
            pass

def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
