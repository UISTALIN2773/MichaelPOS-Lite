# database/db_manager.py
import sqlite3
from datetime import datetime
import os
import shutil
from config import DB_PATH, BACKUP_DIR

class DatabaseManager:
    def __init__(self):
        self.db_path = DB_PATH
        self.init_database()
    
    def get_connection(self):
        """Obtener conexión a la BD"""
        return sqlite3.connect(self.db_path)
    
    def init_database(self):
        """Inicializar base de datos"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Tabla productos
        cursor.execute('''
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
        
        # Tabla ventas
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                total REAL NOT NULL,
                metodo_pago TEXT DEFAULT 'Efectivo',
                cliente TEXT,
                usuario TEXT DEFAULT 'Admin'
            )
        ''')
        
        # Tabla detalle_ventas
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS detalle_ventas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                venta_id INTEGER NOT NULL,
                producto_id INTEGER NOT NULL,
                producto_nombre TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                precio_unitario REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (venta_id) REFERENCES ventas(id),
                FOREIGN KEY (producto_id) REFERENCES productos(id)
            )
        ''')
        
        # Tabla movimientos de inventario
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS movimientos_inventario (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                producto_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                motivo TEXT,
                fecha TEXT NOT NULL,
                usuario TEXT DEFAULT 'Admin',
                FOREIGN KEY (producto_id) REFERENCES productos(id)
            )
        ''')
        
        # Tabla configuración
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS configuracion (
                clave TEXT PRIMARY KEY,
                valor TEXT NOT NULL
            )
        ''')
        
        conn.commit()
        conn.close()
        
        self.insertar_datos_demo()
    
    def insertar_datos_demo(self):
        """Insertar datos de demostración si la BD está vacía"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM productos')
        if cursor.fetchone()[0] == 0:
            productos_demo = [
                ('7501234567890', 'Laptop HP Pavilion 15', 'Intel i5, 8GB RAM, 256GB SSD', 1800.00, 2500.00, 15, 3, 'Electrónica', 'HP Store', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567891', 'Mouse Logitech M185', 'Inalámbrico, USB', 25.00, 45.00, 50, 10, 'Accesorios', 'Logitech', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567892', 'Teclado Mecánico RGB', 'Switches Blue, Retroiluminado', 80.00, 120.00, 30, 5, 'Accesorios', 'Varios', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567893', 'Monitor LG 24" IPS', 'Full HD, 75Hz', 450.00, 650.00, 20, 3, 'Electrónica', 'LG', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567894', 'Auriculares Sony WH-1000XM4', 'Cancelación de ruido', 550.00, 850.00, 12, 2, 'Audio', 'Sony', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567895', 'Webcam Logitech C920', 'Full HD 1080p', 100.00, 150.00, 25, 5, 'Accesorios', 'Logitech', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567896', 'Disco SSD Kingston 500GB', 'SATA III, Lectura 550MB/s', 180.00, 280.00, 35, 8, 'Almacenamiento', 'Kingston', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567897', 'Memoria RAM Corsair 8GB DDR4', '3200MHz', 120.00, 180.00, 45, 10, 'Componentes', 'Corsair', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567898', 'Cable HDMI 2.0 - 2m', 'Alta velocidad, 4K', 15.00, 30.00, 100, 20, 'Accesorios', 'Varios', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
                ('7501234567899', 'Hub USB 3.0 - 4 Puertos', 'Alimentación externa', 20.00, 40.00, 60, 15, 'Accesorios', 'Varios', datetime.now().strftime('%Y-%m-%d %H:%M:%S')),
            ]
            
            cursor.executemany('''
                INSERT INTO productos 
                (codigo_barras, nombre, descripcion, precio_compra, precio_venta, stock, stock_minimo, categoria, proveedor, fecha_registro)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', productos_demo)
            
            conn.commit()
        
        conn.close()
    
    def backup_database(self):
        """Crear respaldo de la base de datos"""
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_path = os.path.join(BACKUP_DIR, f'backup_{timestamp}.db')
            shutil.copy2(self.db_path, backup_path)
            
            # Mantener solo los últimos 10 backups
            backups = sorted([f for f in os.listdir(BACKUP_DIR) if f.endswith('.db')])
            if len(backups) > 10:
                for old_backup in backups[:-10]:
                    os.remove(os.path.join(BACKUP_DIR, old_backup))
            
            return True, backup_path
        except Exception as e:
            return False, str(e)
    
    def buscar_producto_por_codigo(self, codigo):
        """Buscar producto por código de barras"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM productos WHERE codigo_barras = ? AND activo = 1', (codigo,))
        producto = cursor.fetchone()
        conn.close()
        return producto
    
    def actualizar_stock(self, producto_id, cantidad, tipo='venta'):
        """Actualizar stock de producto"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        if tipo == 'venta':
            cursor.execute('UPDATE productos SET stock = stock - ? WHERE id = ?', (cantidad, producto_id))
        elif tipo == 'entrada':
            cursor.execute('UPDATE productos SET stock = stock + ? WHERE id = ?', (cantidad, producto_id))
        
        # Registrar movimiento
        cursor.execute('''
            INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, fecha)
            VALUES (?, ?, ?, ?)
        ''', (producto_id, tipo, cantidad, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        
        conn.commit()
        conn.close()
    
    def productos_stock_bajo(self):
        """Obtener productos con stock bajo"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM productos WHERE stock <= stock_minimo AND activo = 1')
        productos = cursor.fetchall()
        conn.close()
        return productos
    
    def ventas_periodo(self, fecha_inicio, fecha_fin):
        """Obtener ventas en un periodo"""
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT * FROM ventas 
            WHERE fecha BETWEEN ? AND ?
            ORDER BY fecha DESC
        ''', (fecha_inicio, fecha_fin))
        ventas = cursor.fetchall()
        conn.close()
        return ventas
    