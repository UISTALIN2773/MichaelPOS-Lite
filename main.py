#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SMC SISTEMAS & HOSTING
Sistema de Ventas e Inventario con Escáner
Versión 1.0.0
"""

import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sqlite3
from datetime import datetime, timedelta
import os
import shutil
import sys

# Agregar path para imports
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

try:
    from config import *
    from database.db_manager import DatabaseManager
    from utils.scanner import ScannerListener
    from utils.reports import ReportGenerator, TicketGenerator
except ImportError:
    # Fallback si no existen los módulos
    COLORES = {
        'primario': '#6B46C1',
        'exito': '#10B981',
        'error': '#EF4444',
        'warning': '#F59E0B'
    }
    EMPRESA = {
        'nombre': 'SMC Sistemas & Hosting',
        'telefono': '943 626 496'
    }

class SistemaSMC:
    def __init__(self, root):
        self.root = root
        self.root.title("SMC Sistemas & Hosting - Sistema de Ventas")
        self.root.geometry("1366x768")
        self.root.minsize(1280, 720)
        self.root.configure(bg="#f0f0f0")
        self.is_fullscreen = False
        
        # Base de datos
        try:
            self.migrar_bd_si_necesario()
            self.db = DatabaseManager()
        except:
            self.init_simple_database()
        
        # Variables
        self.carrito = []
        self.total_venta = 0.0
        self.producto_seleccionado = None
        self.escaner_activo = True
        
        # Crear interfaz
        self.crear_interfaz()
        self.cargar_datos()
        
        # Activar escáner
        self.activar_escaner()
        
        # Mostrar mensaje de bienvenida
        self.mostrar_mensaje_inicio()
        
        # Backup automático
        self.ejecutar_backup_automatico()
    
    def init_simple_database(self):
        """Inicializar BD simple si no existe el módulo"""
        self.conn = sqlite3.connect('smc_ventas.db')
        self.cursor = self.conn.cursor()
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo_barras TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                precio_compra REAL,
                precio_venta REAL NOT NULL,
                stock INTEGER NOT NULL DEFAULT 0,
                stock_minimo INTEGER DEFAULT 5,
                categoria TEXT,
                proveedor TEXT,
                fecha_registro TEXT NOT NULL,
                activo INTEGER DEFAULT 1
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                total REAL NOT NULL,
                metodo_pago TEXT DEFAULT 'Efectivo',
                cliente TEXT
            )
        ''')
        
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS detalle_ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER,
                producto_nombre TEXT,
                cantidad INTEGER,
                precio_unitario REAL,
                subtotal REAL
            )
        ''')
        
        self.conn.commit()
    
    def crear_interfaz(self):
        """Crear interfaz principal"""
        # Header
        self.crear_header()
        
        # Estadísticas
        self.crear_panel_estadisticas()
        
        # Notebook con pestañas
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Pestañas
        self.crear_tab_ventas()
        self.crear_tab_inventario()
        self.crear_tab_reportes()
        
        # Barra de estado
        self.crear_barra_estado()
        
        # Modo pantalla completa
        self.root.bind('<F11>', lambda e: self.toggle_fullscreen())
        self.root.bind('<Escape>', lambda e: self.exit_fullscreen())
    
    def crear_header(self):
        """Crear encabezado"""
        frame = tk.Frame(self.root, bg=COLORES['primario'], height=100)
        frame.pack(fill="x")
        frame.pack_propagate(False)
        
        tk.Label(
            frame,
            text="💻 SMC SISTEMAS & HOSTING",
            font=("Arial", 24, "bold"),
            bg=COLORES['primario'],
            fg="white"
        ).pack(pady=10)
        
        tk.Label(
            frame,
            text="Sistema de Ventas e Inventario con Escáner • Versión 1.0",
            font=("Arial", 11),
            bg=COLORES['primario'],
            fg="#E9D5FF"
        ).pack()
    
    def crear_panel_estadisticas(self):
        """Panel de estadísticas"""
        frame = tk.Frame(self.root, bg="#f0f0f0")
        frame.pack(fill="x", padx=20, pady=15)
        
        stats = [
            ("📦 Total Productos", "lbl_total_productos", "0"),
            ("💰 Ventas Hoy", "lbl_ventas_hoy", "S/ 0.00"),
            ("⚠️ Stock Bajo", "lbl_stock_bajo", "0"),
            ("🔝 Más Vendido", "lbl_mas_vendido", "-")
        ]
        
        for i, (titulo, var, valor) in enumerate(stats):
            card = tk.Frame(frame, bg="white", relief="solid", borderwidth=1)
            card.grid(row=0, column=i, padx=5, sticky="ew")
            frame.columnconfigure(i, weight=1)
            
            tk.Label(
                card,
                text=titulo,
                font=("Arial", 10),
                bg="white",
                fg="#666"
            ).pack(pady=(15,5))
            
            lbl = tk.Label(
                card,
                text=valor,
                font=("Arial", 18, "bold"),
                bg="white",
                fg=COLORES['primario']
            )
            lbl.pack(pady=(0,15))
            setattr(self, var, lbl)
    
    def crear_tab_ventas(self):
        """Pestaña de ventas con soporte para escáner"""
        tab = tk.Frame(self.notebook, bg="white")
        self.notebook.add(tab, text="🛒 Ventas (F2)")
        
        paned = ttk.PanedWindow(tab, orient='horizontal')
        paned.pack(fill="both", expand=True, padx=10, pady=10)
        
        frame_izq = tk.Frame(paned, bg="white")
        frame_der = tk.Frame(paned, bg="#f8f8f8")
        paned.add(frame_izq, weight=3)
        paned.add(frame_der, weight=2)
        self.frame_ventas_izq = frame_izq
        self.frame_ventas_der = frame_der
        self.paned_ventas = paned
        
        # Indicador de escáner
        self.frame_escaner = tk.Frame(frame_izq, bg="#ECFDF5", relief="solid", borderwidth=2)
        self.frame_escaner.pack(fill="x", pady=(0,10))
        
        tk.Label(
            self.frame_escaner,
            text="📡 ESCÁNER ACTIVO - Escanee el código de barras",
            font=("Arial", 11, "bold"),
            bg="#ECFDF5",
            fg="#059669"
        ).pack(pady=10)
        
        # Búsqueda manual
        frame_buscar = tk.LabelFrame(frame_izq, text="Búsqueda Manual", font=("Arial", 10, "bold"), bg="white", padx=10, pady=10)
        frame_buscar.pack(fill="x", pady=(0,10))
        
        tk.Label(frame_buscar, text="Código/Nombre:", bg="white").grid(row=0, column=0, sticky="w", padx=5)
        self.entry_buscar = tk.Entry(frame_buscar, font=("Arial", 11), width=30)
        self.entry_buscar.grid(row=0, column=1, padx=5)
        self.entry_buscar.bind('<Return>', lambda e: self.buscar_producto_manual())
        
        tk.Button(
            frame_buscar,
            text="🔍 Buscar",
            command=self.buscar_producto_manual,
            bg=COLORES['primario'],
            fg="white",
            font=("Arial", 9, "bold"),
            cursor="hand2"
        ).grid(row=0, column=2, padx=5)
        
        # Entrada rápida de cantidad
        tk.Label(frame_buscar, text="Cantidad:", bg="white").grid(row=1, column=0, sticky="w", padx=5, pady=(10,0))
        self.entry_cantidad = tk.Entry(frame_buscar, font=("Arial", 11), width=10)
        self.entry_cantidad.grid(row=1, column=1, padx=5, pady=(10,0), sticky="w")
        self.entry_cantidad.insert(0, "1")
        
        # Productos disponibles
        tk.Label(frame_izq, text="Productos Disponibles:", font=("Arial", 11, "bold"), bg="white").pack(anchor="w", pady=(10,5))
        
        frame_tree = tk.Frame(frame_izq)
        frame_tree.pack(fill="both", expand=True)
        
        scroll_y = tk.Scrollbar(frame_tree)
        scroll_y.pack(side="right", fill="y")
        
        self.tree_productos = ttk.Treeview(
            frame_tree,
            columns=("id", "codigo", "nombre", "precio", "stock"),
            show="headings",
            yscrollcommand=scroll_y.set
        )
        scroll_y.config(command=self.tree_productos.yview)
        
        self.tree_productos.heading("id", text="ID")
        self.tree_productos.heading("codigo", text="Código")
        self.tree_productos.heading("nombre", text="Producto")
        self.tree_productos.heading("precio", text="Precio")
        self.tree_productos.heading("stock", text="Stock")
        
        self.tree_productos.column("id", width=50)
        self.tree_productos.column("codigo", width=120)
        self.tree_productos.column("nombre", width=300)
        self.tree_productos.column("precio", width=80)
        self.tree_productos.column("stock", width=70)
        
        self.tree_productos.pack(fill="both", expand=True)
        self.tree_productos.bind('<Double-1>', lambda e: self.agregar_al_carrito())
        
        # Panel derecho - Carrito
        frame_der.pack_propagate(False)
        
        tk.Label(
            frame_der,
            text="🛍️ Carrito de Compras",
            font=("Arial", 14, "bold"),
            bg="#f8f8f8"
        ).pack(pady=10)
        
        # Botones (arriba del carrito para máxima visibilidad)
        frame_botones = tk.Frame(frame_der, bg="#f8f8f8")
        frame_botones.pack(fill="x", padx=10, pady=(0,5))
        
        tk.Button(
            frame_botones,
            text="➕ Agregar (F5)",
            command=self.agregar_al_carrito,
            bg=COLORES['exito'],
            fg="white",
            font=("Arial", 9, "bold"),
            height=1,
            cursor="hand2"
        ).pack(side="left", fill="x", expand=True, padx=2)
        
        tk.Button(
            frame_botones,
            text="➖ Quitar (F6)",
            command=self.quitar_del_carrito,
            bg=COLORES['error'],
            fg="white",
            font=("Arial", 9, "bold"),
            height=1,
            cursor="hand2"
        ).pack(side="left", fill="x", expand=True, padx=2)
        
        tk.Button(
            frame_botones,
            text="🗑️ Vaciar (F7)",
            command=self.vaciar_carrito,
            bg=COLORES['warning'],
            fg="white",
            font=("Arial", 9, "bold"),
            height=1,
            cursor="hand2"
        ).pack(side="left", fill="x", expand=True, padx=2)
        
        # Carrito
        frame_carrito = tk.Frame(frame_der, bg="#f8f8f8")
        frame_carrito.pack(fill="both", expand=True, padx=10)
        
        scroll_carr = tk.Scrollbar(frame_carrito)
        scroll_carr.pack(side="right", fill="y")
        
        self.tree_carrito = ttk.Treeview(
            frame_carrito,
            columns=("producto", "cantidad", "precio", "subtotal"),
            show="headings",
            yscrollcommand=scroll_carr.set
        )
        scroll_carr.config(command=self.tree_carrito.yview)
        
        self.tree_carrito.heading("producto", text="Producto")
        self.tree_carrito.heading("cantidad", text="Cant.")
        self.tree_carrito.heading("precio", text="Precio")
        self.tree_carrito.heading("subtotal", text="Subtotal")
        
        self.tree_carrito.column("producto", width=200)
        self.tree_carrito.column("cantidad", width=60)
        self.tree_carrito.column("precio", width=80)
        self.tree_carrito.column("subtotal", width=90)
        
        self.tree_carrito.pack(fill="both", expand=True)
        
        # Total
        frame_total = tk.Frame(frame_der, bg=COLORES['primario'], height=80)
        frame_total.pack(fill="x", pady=10)
        frame_total.pack_propagate(False)
        
        tk.Label(
            frame_total,
            text="TOTAL A PAGAR:",
            font=("Arial", 12),
            bg=COLORES['primario'],
            fg="white"
        ).pack(pady=(15,0))
        
        self.lbl_total = tk.Label(
            frame_total,
            text="S/ 0.00",
            font=("Arial", 24, "bold"),
            bg=COLORES['primario'],
            fg="white"
        )
        self.lbl_total.pack()
        
        # Botón de procesar (debajo del total)
        tk.Button(
            frame_der,
            text="✅ PROCESAR VENTA (F9)",
            command=self.procesar_venta,
            bg=COLORES['primario'],
            fg="white",
            font=("Arial", 13, "bold"),
            height=2,
            cursor="hand2"
        ).pack(fill="x", padx=10, pady=(10,0))
        
        # Atajos de teclado
        self.root.bind('<F2>', lambda e: self.notebook.select(0))
        self.root.bind('<F5>', lambda e: self.agregar_al_carrito())
        self.root.bind('<F6>', lambda e: self.quitar_del_carrito())
        self.root.bind('<F7>', lambda e: self.vaciar_carrito())
        self.root.bind('<F9>', lambda e: self.procesar_venta())
        self.root.bind('<Configure>', lambda e: self.ajustar_layout())
        self.ajustar_layout()
    
    def crear_tab_inventario(self):
        """Pestaña de inventario"""
        tab = tk.Frame(self.notebook, bg="white")
        self.notebook.add(tab, text="📦 Inventario (F3)")
        
        # Formulario de producto
        frame_form = tk.LabelFrame(tab, text="Agregar/Editar Producto", font=("Arial", 11, "bold"), bg="white", padx=20, pady=15)
        frame_form.pack(fill="x", padx=20, pady=10)
        
        campos = [
            ("Código de Barras:", "inv_codigo"),
            ("Nombre del Producto:", "inv_nombre"),
            ("Descripción:", "inv_descripcion"),
            ("Precio de Compra (S/):", "inv_precio_compra"),
            ("Precio de Venta (S/):", "inv_precio_venta"),
            ("Stock Actual:", "inv_stock"),
            ("Stock Mínimo:", "inv_stock_min"),
            ("Categoría:", "inv_categoria"),
            ("Proveedor:", "inv_proveedor")
        ]
        
        self.campos_inv = {}
        for i, (label, var) in enumerate(campos):
            row = i // 2
            col = (i % 2) * 2
            
            tk.Label(frame_form, text=label, bg="white", font=("Arial", 10)).grid(
                row=row, column=col, sticky="w", padx=5, pady=8
            )
            
            entry = tk.Entry(frame_form, font=("Arial", 10), width=35)
            entry.grid(row=row, column=col+1, padx=5, pady=8, sticky="ew")
            self.campos_inv[var] = entry
        
        frame_form.columnconfigure(1, weight=1)
        frame_form.columnconfigure(3, weight=1)
        
        # Botones del formulario
        frame_btn_form = tk.Frame(frame_form, bg="white")
        frame_btn_form.grid(row=5, column=0, columnspan=4, pady=15)
        
        tk.Button(
            frame_btn_form,
            text="💾 Guardar Producto",
            command=self.guardar_producto,
            bg=COLORES['exito'],
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2",
            width=20
        ).pack(side="left", padx=5)
        
        tk.Button(
            frame_btn_form,
            text="📝 Actualizar",
            command=self.actualizar_producto,
            bg=COLORES['warning'],
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2",
            width=15
        ).pack(side="left", padx=5)
        
        tk.Button(
            frame_btn_form,
            text="🔄 Limpiar",
            command=self.limpiar_form_inventario,
            bg=COLORES['primario'],
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2",
            width=15
        ).pack(side="left", padx=5)
        
        tk.Button(
            frame_btn_form,
            text="📊 Exportar Excel",
            command=self.exportar_inventario_excel,
            bg="#059669",
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2",
            width=15
        ).pack(side="left", padx=5)
        
        # Lista de productos
        frame_lista = tk.Frame(tab, bg="white")
        frame_lista.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Filtros
        frame_filtros = tk.Frame(frame_lista, bg="white")
        frame_filtros.pack(fill="x", pady=(0,10))
        
        tk.Label(frame_filtros, text="Filtrar por:", bg="white", font=("Arial", 10)).pack(side="left", padx=5)
        
        self.filtro_categoria = ttk.Combobox(frame_filtros, width=20, state="readonly")
        self.filtro_categoria.pack(side="left", padx=5)
        self.filtro_categoria.bind('<<ComboboxSelected>>', lambda e: self.filtrar_inventario())
        
        tk.Button(
            frame_filtros,
            text="🔄 Mostrar Todos",
            command=self.cargar_inventario,
            bg=COLORES['primario'],
            fg="white",
            font=("Arial", 9),
            cursor="hand2"
        ).pack(side="left", padx=5)
        
        # Tree
        scroll_inv = tk.Scrollbar(frame_lista)
        scroll_inv.pack(side="right", fill="y")
        
        self.tree_inventario = ttk.Treeview(
            frame_lista,
            columns=("id", "codigo", "nombre", "precio_v", "stock", "stock_min", "categoria"),
            show="headings",
            yscrollcommand=scroll_inv.set
        )
        scroll_inv.config(command=self.tree_inventario.yview)
        
        headers = [
            ("id", "ID", 50),
            ("codigo", "Código", 120),
            ("nombre", "Producto", 300),
            ("precio_v", "Precio Venta", 100),
            ("stock", "Stock", 80),
            ("stock_min", "Stock Mín", 80),
            ("categoria", "Categoría", 120)
        ]
        
        for col, text, width in headers:
            self.tree_inventario.heading(col, text=text)
            self.tree_inventario.column(col, width=width)
        
        self.tree_inventario.pack(fill="both", expand=True)
        self.tree_inventario.bind('<Double-1>', lambda e: self.cargar_producto_a_formulario())
        
        self.root.bind('<F3>', lambda e: self.notebook.select(1))
    
    def crear_tab_reportes(self):
        """Pestaña de reportes"""
        tab = tk.Frame(self.notebook, bg="white")
        self.notebook.add(tab, text="📊 Reportes (F4)")
        
        # Panel de reportes
        frame_reportes = tk.LabelFrame(tab, text="Generar Reportes", font=("Arial", 12, "bold"), bg="white", padx=20, pady=20)
        frame_reportes.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Ventas
        frame_ventas = tk.Frame(frame_reportes, bg="white")
        frame_ventas.pack(fill="x", pady=10)
        
        tk.Label(frame_ventas, text="Reporte de Ventas:", font=("Arial", 11, "bold"), bg="white").pack(anchor="w")
        
        frame_filtro = tk.Frame(frame_ventas, bg="white")
        frame_filtro.pack(fill="x", pady=10)
        
        tk.Label(frame_filtro, text="Desde:", bg="white").pack(side="left", padx=5)
        self.fecha_inicio = tk.Entry(frame_filtro, width=15)
        self.fecha_inicio.pack(side="left", padx=5)
        self.fecha_inicio.insert(0, datetime.now().strftime('%Y-%m-%d'))
        
        tk.Label(frame_filtro, text="Hasta:", bg="white").pack(side="left", padx=5)
        self.fecha_fin = tk.Entry(frame_filtro, width=15)
        self.fecha_fin.pack(side="left", padx=5)
        self.fecha_fin.insert(0, datetime.now().strftime('%Y-%m-%d'))
        
        tk.Button(
            frame_filtro,
            text="📊 Ver Ventas",
            command=self.ver_reporte_ventas,
            bg=COLORES['primario'],
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2"
        ).pack(side="left", padx=10)
        
        tk.Button(
            frame_filtro,
            text="📥 Exportar Excel",
            command=self.exportar_ventas_excel,
            bg=COLORES['exito'],
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2"
        ).pack(side="left", padx=5)
        
        tk.Button(
            frame_filtro,
            text="🏆 Top Productos",
            command=self.exportar_top_productos_excel,
            bg="#10B981",
            fg="white",
            font=("Arial", 10, "bold"),
            cursor="hand2"
        ).pack(side="left", padx=5)
        
        # Tabla de ventas
        scroll_rep = tk.Scrollbar(frame_reportes)
        scroll_rep.pack(side="right", fill="y")
        
        self.tree_reportes = ttk.Treeview(
            frame_reportes,
            columns=("id", "fecha", "total", "metodo", "cliente"),
            show="headings",
            yscrollcommand=scroll_rep.set
        )
        scroll_rep.config(command=self.tree_reportes.yview)
        
        headers = [
            ("id", "ID", 60),
            ("fecha", "Fecha", 180),
            ("total", "Total", 100),
            ("metodo", "Método Pago", 120),
            ("cliente", "Cliente", 200)
        ]
        
        for col, text, width in headers:
            self.tree_reportes.heading(col, text=text)
            self.tree_reportes.column(col, width=width)
        
        self.tree_reportes.pack(fill="both", expand=True, pady=10)
        
        # Resumen
        self.frame_resumen = tk.Frame(frame_reportes, bg="#F3F4F6", relief="solid", borderwidth=1)
        self.frame_resumen.pack(fill="x", pady=10)
        
        tk.Label(
            self.frame_resumen,
            text="RESUMEN DEL PERÍODO",
            font=("Arial", 11, "bold"),
            bg="#F3F4F6"
        ).pack(pady=10)
        
        self.lbl_resumen = tk.Label(
            self.frame_resumen,
            text="Total ventas: 0 | Monto total: S/ 0.00",
            font=("Arial", 10),
            bg="#F3F4F6"
        )
        self.lbl_resumen.pack(pady=(0,10))
        
        self.root.bind('<F4>', lambda e: self.notebook.select(2))
    
    def crear_barra_estado(self):
        """Barra de estado inferior"""
        self.barra_estado = tk.Frame(self.root, bg="#374151", height=30)
        self.barra_estado.pack(side="bottom", fill="x")
        
        self.lbl_estado = tk.Label(
            self.barra_estado,
            text="✓ Sistema listo",
            bg="#374151",
            fg="white",
            font=("Arial", 9)
        )
        self.lbl_estado.pack(side="left", padx=10)
        
        tk.Label(
            self.barra_estado,
            text=f"SMC v1.0 | {EMPRESA['telefono']}",
            bg="#374151",
            fg="#9CA3AF",
            font=("Arial", 9)
        ).pack(side="right", padx=10)
        
        tk.Button(
            self.barra_estado,
            text="Pantalla Completa (F11)",
            command=self.toggle_fullscreen,
            bg="#4B5563",
            fg="white",
            font=("Arial", 9)
        ).pack(side="right", padx=10)
    
    def ajustar_layout(self):
        """Ajustar anchos según tamaño de ventana"""
        try:
            if hasattr(self, 'frame_ventas_izq') and hasattr(self, 'tree_productos'):
                w = self.frame_ventas_izq.winfo_width()
                if w > 0:
                    self.tree_productos.column("id", width=int(w * 0.06))
                    self.tree_productos.column("codigo", width=int(w * 0.18))
                    self.tree_productos.column("nombre", width=int(w * 0.50))
                    self.tree_productos.column("precio", width=int(w * 0.12))
                    self.tree_productos.column("stock", width=int(w * 0.10))
            if hasattr(self, 'frame_ventas_der') and hasattr(self, 'tree_carrito'):
                w2 = self.frame_ventas_der.winfo_width()
                if w2 > 0:
                    self.tree_carrito.column("producto", width=int(w2 * 0.60))
                    self.tree_carrito.column("cantidad", width=int(w2 * 0.10))
                    self.tree_carrito.column("precio", width=int(w2 * 0.15))
                    self.tree_carrito.column("subtotal", width=int(w2 * 0.15))
            if hasattr(self, 'paned_ventas'):
                total = self.paned_ventas.winfo_width()
                if total > 0:
                    min_der = 520
                    pos = max(int(total * 0.50), total - min_der)
                    self.paned_ventas.sashpos(0, pos)
        except:
            pass
    
    def activar_escaner(self):
        """Activar listener del escáner"""
        try:
            from utils.scanner import ScannerListener
            self.scanner_listener = ScannerListener(self.root, self.on_codigo_escaneado)
            self.actualizar_estado("📡 Escáner activo - Listo para escanear")
        except:
            self.actualizar_estado("⚠️ Escáner no disponible - Use búsqueda manual")
    
    def toggle_fullscreen(self):
        try:
            self.is_fullscreen = not self.is_fullscreen
            self.root.attributes('-fullscreen', self.is_fullscreen)
        except:
            if self.is_fullscreen:
                self.root.state('zoomed')
            else:
                self.root.state('normal')
    
    def exit_fullscreen(self):
        try:
            self.is_fullscreen = False
            self.root.attributes('-fullscreen', False)
        except:
            self.root.state('normal')
    
    def on_codigo_escaneado(self, codigo):
        """Callback cuando se escanea un código"""
        self.actualizar_estado(f"🔍 Código escaneado: {codigo}")
        
        # Buscar producto
        try:
            if hasattr(self, 'db'):
                producto = self.db.buscar_producto_por_codigo(codigo)
            else:
                self.cursor.execute('SELECT * FROM productos WHERE codigo_barras = ? AND activo = 1', (codigo,))
                producto = self.cursor.fetchone()
            
            if producto:
                # Agregar al carrito automáticamente
                cantidad = int(self.entry_cantidad.get() or 1)
                
                self.carrito.append({
                    'id': producto[0],
                    'codigo': producto[1],
                    'nombre': producto[2],
                    'precio': float(producto[5]),
                    'cantidad': cantidad,
                    'subtotal': float(producto[5]) * cantidad
                })
                
                self.actualizar_carrito()
                self.actualizar_estado(f"✅ Producto agregado: {producto[2]}")
                
                # Sonido de confirmación (opcional)
                try:
                    if SCANNER_CONFIG.get('sonido_beep', False):
                        self.root.bell()
                except:
                    pass
                self.reproducir_sonido_exito()
            else:
                self.actualizar_estado(f"❌ Producto no encontrado: {codigo}")
                messagebox.showwarning("Producto No Encontrado", f"No se encontró ningún producto con el código:\n{codigo}")
        
        except Exception as e:
            self.actualizar_estado(f"❌ Error: {str(e)}")
            messagebox.showerror("Error", f"Error al buscar producto:\n{str(e)}")
    
    def buscar_producto_manual(self):
        """Búsqueda manual de producto"""
        busqueda = self.entry_buscar.get().strip()
        if not busqueda:
            return
        
        for item in self.tree_productos.get_children():
            self.tree_productos.delete(item)
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, codigo_barras, nombre, precio_venta, stock
                FROM productos
                WHERE (codigo_barras LIKE ? OR nombre LIKE ?) AND activo = 1 AND stock > 0
            ''', (f'%{busqueda}%', f'%{busqueda}%'))
            
            productos = cursor.fetchall()
            
            for prod in productos:
                self.tree_productos.insert('', 'end', values=prod)
            
            if hasattr(self, 'db'):
                conn.close()
            
            if not productos:
                messagebox.showinfo("Sin Resultados", "No se encontraron productos con ese criterio")
        
        except Exception as e:
            messagebox.showerror("Error", f"Error en la búsqueda:\n{str(e)}")
    
    def agregar_al_carrito(self):
        """Agregar producto al carrito"""
        seleccion = self.tree_productos.selection()
        if not seleccion:
            messagebox.showwarning("Atención", "Seleccione un producto de la lista")
            return
        
        item = self.tree_productos.item(seleccion[0])
        valores = item['values']
        
        try:
            cantidad = int(self.entry_cantidad.get() or 1)
        except ValueError:
            messagebox.showerror("Error", "Cantidad debe ser un número")
            return
        
        if cantidad <= 0:
            messagebox.showerror("Error", "Cantidad debe ser mayor a 0")
            return
        
        if cantidad > valores[4]:  # stock
            messagebox.showwarning("Stock Insuficiente", 
                f"Solo hay {valores[4]} unidades disponibles")
            return
        
        # Verificar si ya está en el carrito
        for item_cart in self.carrito:
            if item_cart['id'] == valores[0]:
                item_cart['cantidad'] += cantidad
                try:
                    precio_num = float(item_cart['precio'])
                except:
                    precio_num = item_cart['precio']
                item_cart['subtotal'] = item_cart['cantidad'] * precio_num
                self.actualizar_carrito()
                return
        
        # Agregar nuevo
        try:
            precio_val = float(valores[3])
        except:
            precio_val = valores[3]
        self.carrito.append({
            'id': valores[0],
            'codigo': valores[1],
            'nombre': valores[2],
            'precio': precio_val,
            'cantidad': cantidad,
            'subtotal': (precio_val if isinstance(precio_val, (int, float)) else float(precio_val)) * cantidad
        })
        
        self.actualizar_carrito()
        self.actualizar_estado(f"✅ {valores[2]} agregado al carrito")
    
    def actualizar_carrito(self):
        """Actualizar vista del carrito"""
        for item in self.tree_carrito.get_children():
            self.tree_carrito.delete(item)
        
        self.total_venta = 0
        for item in self.carrito:
            self.tree_carrito.insert('', 'end', values=(
                item['nombre'][:30],
                item['cantidad'],
                f"S/ {item['precio']:.2f}",
                f"S/ {item['subtotal']:.2f}"
            ))
            self.total_venta += item['subtotal']
        
        self.lbl_total.config(text=f"S/ {self.total_venta:.2f}")
    
    def quitar_del_carrito(self):
        """Quitar producto del carrito"""
        seleccion = self.tree_carrito.selection()
        if not seleccion:
            messagebox.showwarning("Atención", "Seleccione un producto del carrito")
            return
        
        idx = self.tree_carrito.index(seleccion[0])
        producto = self.carrito[idx]['nombre']
        del self.carrito[idx]
        self.actualizar_carrito()
        self.actualizar_estado(f"🗑️ {producto} eliminado del carrito")
    
    def vaciar_carrito(self):
        """Vaciar carrito completo"""
        if not self.carrito:
            return
        
        if messagebox.askyesno("Confirmar", "¿Vaciar todo el carrito?"):
            self.carrito = []
            self.actualizar_carrito()
            self.actualizar_estado("🗑️ Carrito vaciado")
    
    def procesar_venta(self):
        """Procesar la venta"""
        if not self.carrito:
            messagebox.showwarning("Carrito Vacío", "Agregue productos al carrito")
            return
        
        # Ventana de confirmación
        ventana = tk.Toplevel(self.root)
        ventana.title("Confirmar Venta")
        ventana.geometry("400x300")
        ventana.configure(bg="white")
        ventana.transient(self.root)
        ventana.grab_set()
        
        tk.Label(
            ventana,
            text="💰 Procesar Venta",
            font=("Arial", 16, "bold"),
            bg="white",
            fg=COLORES['primario']
        ).pack(pady=20)
        
        tk.Label(
            ventana,
            text=f"Total: S/ {self.total_venta:.2f}",
            font=("Arial", 20, "bold"),
            bg="white"
        ).pack(pady=10)
        
        # Método de pago
        tk.Label(ventana, text="Método de pago:", bg="white", font=("Arial", 10)).pack(pady=(20,5))
        metodo_pago = ttk.Combobox(ventana, values=["Efectivo", "Tarjeta", "Yape", "Plin", "Transferencia"], state="readonly", width=20)
        metodo_pago.set("Efectivo")
        metodo_pago.pack()
        
        # Cliente (opcional)
        tk.Label(ventana, text="Cliente (opcional):", bg="white", font=("Arial", 10)).pack(pady=(10,5))
        entry_cliente = tk.Entry(ventana, width=30)
        entry_cliente.pack()
        
        def confirmar():
            try:
                # Registrar venta
                fecha = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                if hasattr(self, 'db'):
                    conn = self.db.get_connection()
                else:
                    conn = self.conn
                
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO ventas (fecha, total, metodo_pago, cliente)
                    VALUES (?, ?, ?, ?)
                ''', (fecha, self.total_venta, metodo_pago.get(), entry_cliente.get() or None))
                
                venta_id = cursor.lastrowid
                
                # Registrar detalle y actualizar stock
                for item in self.carrito:
                    cursor.execute('''
                        INSERT INTO detalle_ventas (venta_id, producto_nombre, cantidad, precio_unitario, subtotal)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (venta_id, item['nombre'], item['cantidad'], item['precio'], item['subtotal']))
                    
                    if hasattr(self, 'db'):
                        self.db.actualizar_stock(item['id'], item['cantidad'], 'venta')
                    else:
                        cursor.execute('UPDATE productos SET stock = stock - ? WHERE id = ?',
                                       (item['cantidad'], item['id']))
                
                conn.commit()
                if hasattr(self, 'db'):
                    conn.close()
                
                # Generar ticket
                try:
                    from utils.reports import TicketGenerator
                    ticket = TicketGenerator.generar_ticket_texto(
                        venta_id, self.carrito, self.total_venta, entry_cliente.get()
                    )
                    exito, archivo = TicketGenerator.imprimir_ticket(ticket)
                    if exito:
                        self.actualizar_estado(f"🎟️ Ticket guardado: {archivo}")
                except:
                    pass
                
                messagebox.showinfo("✅ Venta Exitosa", 
                    f"Venta #{venta_id} procesada correctamente\n\nTotal: S/ {self.total_venta:.2f}")
                
                # Limpiar
                self.carrito = []
                self.actualizar_carrito()
                self.cargar_datos()
                ventana.destroy()
                
                self.reproducir_sonido_exito()
                
            except Exception as e:
                messagebox.showerror("Error", f"Error al procesar venta:\n{str(e)}")
        
        tk.Button(
            ventana,
            text="✅ CONFIRMAR VENTA",
            command=confirmar,
            bg=COLORES['exito'],
            fg="white",
            font=("Arial", 12, "bold"),
            cursor="hand2",
            height=2
        ).pack(pady=20, padx=40, fill="x")
    
    def guardar_producto(self):
        """Guardar nuevo producto"""
        try:
            codigo = self.campos_inv['inv_codigo'].get().strip()
            nombre = self.campos_inv['inv_nombre'].get().strip()
            descripcion = self.campos_inv['inv_descripcion'].get().strip()
            precio_compra = float(self.campos_inv['inv_precio_compra'].get() or 0)
            precio_venta = float(self.campos_inv['inv_precio_venta'].get())
            stock = int(self.campos_inv['inv_stock'].get())
            stock_min = int(self.campos_inv['inv_stock_min'].get() or 5)
            categoria = self.campos_inv['inv_categoria'].get().strip()
            proveedor = self.campos_inv['inv_proveedor'].get().strip()
            
            if not codigo or not nombre or not precio_venta:
                messagebox.showwarning("Campos Incompletos", "Complete los campos obligatorios")
                return
            
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO productos 
                (codigo_barras, nombre, descripcion, precio_compra, precio_venta, stock, stock_minimo, categoria, proveedor, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (codigo, nombre, descripcion, precio_compra, precio_venta, stock, stock_min, categoria, proveedor, 
                  datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            
            conn.commit()
            if hasattr(self, 'db'):
                conn.close()
            
            messagebox.showinfo("✅ Éxito", "Producto guardado correctamente")
            self.limpiar_form_inventario()
            self.cargar_inventario()
            self.cargar_datos()
            
        except sqlite3.IntegrityError:
            messagebox.showerror("Error", "El código de barras ya existe")
        except ValueError:
            messagebox.showerror("Error", "Verifique los valores numéricos")
        except Exception as e:
            messagebox.showerror("Error", f"Error al guardar:\n{str(e)}")
    
    def actualizar_producto(self):
        """Actualizar producto existente"""
        seleccion = self.tree_inventario.selection()
        if not seleccion:
            messagebox.showwarning("Atención", "Seleccione un producto de la lista")
            return
        
        item = self.tree_inventario.item(seleccion[0])
        producto_id = item['values'][0]
        
        try:
            codigo = self.campos_inv['inv_codigo'].get().strip()
            nombre = self.campos_inv['inv_nombre'].get().strip()
            descripcion = self.campos_inv['inv_descripcion'].get().strip()
            precio_compra = float(self.campos_inv['inv_precio_compra'].get() or 0)
            precio_venta = float(self.campos_inv['inv_precio_venta'].get())
            stock = int(self.campos_inv['inv_stock'].get())
            stock_min = int(self.campos_inv['inv_stock_min'].get() or 5)
            categoria = self.campos_inv['inv_categoria'].get().strip()
            proveedor = self.campos_inv['inv_proveedor'].get().strip()
            
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE productos SET
                codigo_barras = ?, nombre = ?, descripcion = ?, 
                precio_compra = ?, precio_venta = ?, stock = ?, 
                stock_minimo = ?, categoria = ?, proveedor = ?
                WHERE id = ?
            ''', (codigo, nombre, descripcion, precio_compra, precio_venta, 
                  stock, stock_min, categoria, proveedor, producto_id))
            
            conn.commit()
            if hasattr(self, 'db'):
                conn.close()
            
            messagebox.showinfo("✅ Éxito", "Producto actualizado correctamente")
            self.limpiar_form_inventario()
            self.cargar_inventario()
            self.cargar_datos()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al actualizar:\n{str(e)}")
    
    def limpiar_form_inventario(self):
        """Limpiar formulario de inventario"""
        for campo in self.campos_inv.values():
            campo.delete(0, 'end')
    
    def cargar_producto_a_formulario(self):
        """Cargar producto seleccionado al formulario"""
        seleccion = self.tree_inventario.selection()
        if not seleccion:
            return
        
        item = self.tree_inventario.item(seleccion[0])
        producto_id = item['values'][0]
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM productos WHERE id = ?', (producto_id,))
            producto = cursor.fetchone()
            
            if hasattr(self, 'db'):
                conn.close()
            
            if producto:
                self.limpiar_form_inventario()
                self.campos_inv['inv_codigo'].insert(0, producto[1])
                self.campos_inv['inv_nombre'].insert(0, producto[2])
                self.campos_inv['inv_descripcion'].insert(0, producto[3] or '')
                self.campos_inv['inv_precio_compra'].insert(0, producto[4] or '')
                self.campos_inv['inv_precio_venta'].insert(0, producto[5])
                self.campos_inv['inv_stock'].insert(0, producto[6])
                self.campos_inv['inv_stock_min'].insert(0, producto[7])
                self.campos_inv['inv_categoria'].insert(0, producto[8] or '')
                self.campos_inv['inv_proveedor'].insert(0, producto[9] or '')
        
        except Exception as e:
            messagebox.showerror("Error", f"Error al cargar producto:\n{str(e)}")
    
    def cargar_inventario(self):
        """Cargar todos los productos del inventario"""
        for item in self.tree_inventario.get_children():
            self.tree_inventario.delete(item)
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, codigo_barras, nombre, precio_venta, stock, stock_minimo, categoria
                FROM productos
                WHERE activo = 1
                ORDER BY nombre
            ''')
            
            productos = cursor.fetchall()
            
            for prod in productos:
                # Resaltar productos con stock bajo
                tags = ()
                if prod[4] <= prod[5]:
                    tags = ('stock_bajo',)
                
                self.tree_inventario.insert('', 'end', values=prod, tags=tags)
            
            # Configurar tag para stock bajo
            self.tree_inventario.tag_configure('stock_bajo', background='#FEE2E2')
            
            if hasattr(self, 'db'):
                conn.close()
            
            # Actualizar filtro de categorías
            self.actualizar_filtro_categorias()
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al cargar inventario:\n{str(e)}")
    
    def actualizar_filtro_categorias(self):
        """Actualizar combobox de categorías"""
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('SELECT DISTINCT categoria FROM productos WHERE categoria IS NOT NULL AND activo = 1')
            categorias = [row[0] for row in cursor.fetchall()]
            
            if hasattr(self, 'db'):
                conn.close()
            
            self.filtro_categoria['values'] = ['Todas'] + sorted(categorias)
            if not self.filtro_categoria.get():
                self.filtro_categoria.set('Todas')
        
        except Exception as e:
            pass
    
    def filtrar_inventario(self):
        """Filtrar inventario por categoría"""
        categoria = self.filtro_categoria.get()
        
        if categoria == 'Todas':
            self.cargar_inventario()
            return
        
        for item in self.tree_inventario.get_children():
            self.tree_inventario.delete(item)
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, codigo_barras, nombre, precio_venta, stock, stock_minimo, categoria
                FROM productos
                WHERE categoria = ? AND activo = 1
                ORDER BY nombre
            ''', (categoria,))
            
            productos = cursor.fetchall()
            
            for prod in productos:
                tags = ()
                if prod[4] <= prod[5]:
                    tags = ('stock_bajo',)
                self.tree_inventario.insert('', 'end', values=prod, tags=tags)
            
            if hasattr(self, 'db'):
                conn.close()
        
        except Exception as e:
            messagebox.showerror("Error", f"Error al filtrar:\n{str(e)}")
    
    def ver_reporte_ventas(self):
        """Ver reporte de ventas"""
        fecha_inicio = self.fecha_inicio.get()
        fecha_fin = self.fecha_fin.get()
        
        for item in self.tree_reportes.get_children():
            self.tree_reportes.delete(item)
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, fecha, total, metodo_pago, cliente
                FROM ventas
                WHERE date(fecha) BETWEEN ? AND ?
                ORDER BY fecha DESC
            ''', (fecha_inicio, fecha_fin))
            
            ventas = cursor.fetchall()
            
            total_ventas = 0
            for venta in ventas:
                self.tree_reportes.insert('', 'end', values=venta)
                total_ventas += venta[2]
            
            if hasattr(self, 'db'):
                conn.close()
            
            # Actualizar resumen
            self.lbl_resumen.config(
                text=f"Total ventas: {len(ventas)} | Monto total: S/ {total_ventas:,.2f} | Promedio: S/ {total_ventas/len(ventas) if ventas else 0:,.2f}"
            )
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al cargar ventas:\n{str(e)}")
    
    def exportar_inventario_excel(self):
        """Exportar inventario a Excel"""
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM productos WHERE activo = 1')
            productos = cursor.fetchall()
            
            if hasattr(self, 'db'):
                conn.close()
            
            if not productos:
                messagebox.showinfo("Sin Datos", "No hay productos para exportar")
                return
            
            from utils.reports import ReportGenerator
            archivo = ReportGenerator.exportar_inventario(productos)
            
            messagebox.showinfo("✅ Éxito", f"Inventario exportado:\n{archivo}")
            self.actualizar_estado(f"📊 Inventario exportado: {archivo}")
            
            # Abrir archivo
            os.startfile(archivo)
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al exportar:\n{str(e)}")
    
    def exportar_ventas_excel(self):
        """Exportar ventas a Excel"""
        try:
            fecha_inicio = self.fecha_inicio.get()
            fecha_fin = self.fecha_fin.get()
            
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT * FROM ventas
                WHERE date(fecha) BETWEEN ? AND ?
                ORDER BY fecha DESC
            ''', (fecha_inicio, fecha_fin))
            
            ventas = cursor.fetchall()
            
            if hasattr(self, 'db'):
                conn.close()
            
            if not ventas:
                messagebox.showinfo("Sin Datos", "No hay ventas en el período seleccionado")
                return
            
            from utils.reports import ReportGenerator
            archivo = ReportGenerator.exportar_ventas(ventas, fecha_inicio, fecha_fin)
            
            messagebox.showinfo("✅ Éxito", f"Ventas exportadas:\n{archivo}")
            self.actualizar_estado(f"📊 Ventas exportadas: {archivo}")
            
            os.startfile(archivo)
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al exportar:\n{str(e)}")
    
    def exportar_top_productos_excel(self):
        """Exportar productos más vendidos a Excel"""
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT producto_nombre, SUM(cantidad) AS total_vendida, SUM(subtotal) AS monto
                FROM detalle_ventas
                GROUP BY producto_nombre
                ORDER BY total_vendida DESC
                LIMIT 100
            ''')
            datos = cursor.fetchall()
            if hasattr(self, 'db'):
                conn.close()
            
            if not datos:
                messagebox.showinfo("Sin Datos", "No hay ventas registradas aún")
                return
            
            from utils.reports import ReportGenerator
            archivo = ReportGenerator.exportar_productos_mas_vendidos(datos)
            messagebox.showinfo("✅ Éxito", f"Top productos exportado:\n{archivo}")
            self.actualizar_estado(f"🏆 Top productos exportado: {archivo}")
            os.startfile(archivo)
        except Exception as e:
            messagebox.showerror("Error", f"Error al exportar top productos:\n{str(e)}")
    
    def cargar_datos(self):
        """Cargar datos iniciales"""
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            
            # Total productos
            cursor.execute('SELECT COUNT(*) FROM productos WHERE activo = 1')
            total = cursor.fetchone()[0]
            self.lbl_total_productos.config(text=str(total))
            
            # Ventas hoy
            hoy = datetime.now().strftime('%Y-%m-%d')
            cursor.execute('SELECT SUM(total) FROM ventas WHERE date(fecha) = ?', (hoy,))
            ventas = cursor.fetchone()[0] or 0
            self.lbl_ventas_hoy.config(text=f"S/ {ventas:,.2f}")
            
            # Stock bajo
            cursor.execute('SELECT COUNT(*) FROM productos WHERE stock <= stock_minimo AND activo = 1')
            bajo = cursor.fetchone()[0]
            self.lbl_stock_bajo.config(text=str(bajo))
            
            # Más vendido (simplificado)
            cursor.execute('''
                SELECT producto_nombre, SUM(cantidad) as total
                FROM detalle_ventas
                GROUP BY producto_nombre
                ORDER BY total DESC
                LIMIT 1
            ''')
            mas_vendido = cursor.fetchone()
            if mas_vendido:
                self.lbl_mas_vendido.config(text=mas_vendido[0][:20])
            
            if hasattr(self, 'db'):
                conn.close()
            
            # Cargar productos en ventas
            self.cargar_productos_ventas()
            self.cargar_inventario()
            
        except Exception as e:
            print(f"Error al cargar datos: {str(e)}")
    
    def cargar_productos_ventas(self):
        """Cargar productos en la pestaña de ventas"""
        for item in self.tree_productos.get_children():
            self.tree_productos.delete(item)
        
        try:
            if hasattr(self, 'db'):
                conn = self.db.get_connection()
            else:
                conn = self.conn
            
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, codigo_barras, nombre, precio_venta, stock
                FROM productos
                WHERE activo = 1 AND stock > 0
                ORDER BY nombre
                LIMIT 100
            ''')
            
            for prod in cursor.fetchall():
                self.tree_productos.insert('', 'end', values=prod)
            
            if hasattr(self, 'db'):
                conn.close()
        
        except Exception as e:
            print(f"Error al cargar productos: {str(e)}")
    
    def actualizar_estado(self, mensaje):
        """Actualizar barra de estado"""
        self.lbl_estado.config(text=mensaje)
        self.root.update_idletasks()
    
    def reproducir_sonido_exito(self):
        """Reproducir sonido de éxito (opcional)"""
        try:
            import pygame
            pygame.mixer.init()
            # Aquí irían los archivos de sonido si existen
        except:
            pass
    
    def mostrar_mensaje_inicio(self):
        """Mostrar mensaje de bienvenida"""
        self.actualizar_estado("✓ Sistema iniciado correctamente")
        
        # Verificar stock bajo
        try:
            if hasattr(self, 'db'):
                productos_bajo = self.db.productos_stock_bajo()
            else:
                self.cursor.execute('SELECT nombre FROM productos WHERE stock <= stock_minimo AND activo = 1')
                productos_bajo = self.cursor.fetchall()
            
            if productos_bajo:
                msg = f"⚠️ ALERTA: {len(productos_bajo)} producto(s) con stock bajo:\n\n"
                for prod in productos_bajo[:5]:
                    msg += f"• {prod[0] if isinstance(prod, tuple) else prod}\n"
                if len(productos_bajo) > 5:
                    msg += f"\n... y {len(productos_bajo) - 5} más"
                
                messagebox.showwarning("Stock Bajo", msg)
        except:
            pass
    
    def migrar_bd_si_necesario(self):
        """Migrar BD raíz a data/ si corresponde"""
        try:
            root_db = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'smc_ventas.db')
            if os.path.exists(root_db) and not os.path.exists(DB_PATH):
                os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
                shutil.copy2(root_db, DB_PATH)
        except:
            pass
    
    def ejecutar_backup_automatico(self):
        """Crear backup automático según configuración"""
        try:
            if not hasattr(self, 'db'):
                return
            if not VENTAS_CONFIG.get('backup_automatico', False):
                return
            
            intervalo = int(VENTAS_CONFIG.get('backup_intervalo_dias', 7))
            conn = self.db.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT valor FROM configuracion WHERE clave = 'ultimo_backup'")
            row = cursor.fetchone()
            
            ultima_fecha = None
            if row and row[0]:
                try:
                    ultima_fecha = datetime.strptime(row[0], '%Y-%m-%d').date()
                except:
                    ultima_fecha = None
            
            hoy = datetime.now().date()
            necesita_backup = (ultima_fecha is None) or ((hoy - ultima_fecha).days >= intervalo)
            
            if necesita_backup:
                exito, ruta = self.db.backup_database()
                if exito:
                    cursor.execute(
                        "INSERT OR REPLACE INTO configuracion (clave, valor) VALUES ('ultimo_backup', ?)",
                        (hoy.strftime('%Y-%m-%d'),)
                    )
                    conn.commit()
                    self.actualizar_estado(f"💾 Backup automático creado: {os.path.basename(ruta)}")
            conn.close()
        except:
            pass

# EJECUTAR APLICACIÓN
if __name__ == "__main__":
    root = tk.Tk()
    app = SistemaSMC(root)
    root.mainloop()
