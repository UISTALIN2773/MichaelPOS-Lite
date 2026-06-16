# config.py - Configuración del Sistema SMC

import os

# Información de la empresa
EMPRESA = {
    'nombre': 'SMC Sistemas & Hosting',
    'telefono': '943 626 496',
    'email': 'contacto@smcsistemas.com',
    'direccion': 'Perú'
}

# Colores del sistema (Marca SMC)
COLORES = {
    'primario': '#6B46C1',      # Morado principal
    'secundario': '#9333EA',    # Morado más claro
    'fondo': '#f0f0f0',         # Gris claro
    'blanco': '#ffffff',
    'texto': '#1f2937',
    'exito': '#10B981',         # Verde
    'error': '#EF4444',         # Rojo
    'warning': '#F59E0B',       # Amarillo
    'info': '#3B82F6'           # Azul
}

# Rutas del sistema
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
BACKUP_DIR = os.path.join(DATA_DIR, 'backups')
ASSETS_DIR = os.path.join(BASE_DIR, 'assets')
DB_PATH = os.path.join(DATA_DIR, 'smc_ventas.db')

# Crear directorios si no existen
for directory in [DATA_DIR, BACKUP_DIR, ASSETS_DIR]:
    os.makedirs(directory, exist_ok=True)

# Configuración de ventas
VENTAS_CONFIG = {
    'stock_minimo': 10,
    'alerta_stock_bajo': True,
    'sonido_escaner': True,
    'backup_automatico': True,
    'backup_intervalo_dias': 7
}

# Configuración del escáner de código de barras
SCANNER_CONFIG = {
    'activado': True,
    'longitud_codigo_min': 8,
    'longitud_codigo_max': 13,
    'prefijo_manual': 'MANUAL-',  # Para productos sin código de barras
    'sonido_beep': True
}

# Configuración de reportes
REPORTES_CONFIG = {
    'exportar_excel': True,
    'exportar_pdf': True,
    'mostrar_logo': True
}

# Categorías predeterminadas
CATEGORIAS_DEFAULT = [
    'Electrónica',
    'Accesorios',
    'Audio',
    'Componentes',
    'Almacenamiento',
    'Periféricos',
    'Otros'
]

# Configuración de impresión de tickets
TICKET_CONFIG = {
    'ancho': 80,  # mm
    'imprimir_logo': True,
    'pie_de_pagina': '¡Gracias por su compra!'
}

# Versión del sistema
VERSION = '1.0.0'