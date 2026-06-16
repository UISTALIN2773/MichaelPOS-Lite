# utils/scanner.py
import time
from config import SCANNER_CONFIG

class ScannerManager:
    """
    Gestor del escáner de código de barras
    Funciona con cualquier escáner USB que emule teclado
    """
    
    def __init__(self, callback=None):
        self.callback = callback
        self.buffer = ""
        self.last_scan_time = 0
        self.scan_timeout = 0.5  # Tiempo máximo entre caracteres (segundos)
        self.activado = SCANNER_CONFIG['activado']
        self.longitud_min = SCANNER_CONFIG['longitud_codigo_min']
        self.longitud_max = SCANNER_CONFIG['longitud_codigo_max']
    
    def procesar_caracter(self, char):
        """
        Procesar caracter del escáner
        Los escáneres USB suelen enviar caracteres y terminar con Enter
        """
        current_time = time.time()
        
        # Si pasó mucho tiempo desde el último carácter, reiniciar buffer
        if current_time - self.last_scan_time > self.scan_timeout:
            self.buffer = ""
        
        self.last_scan_time = current_time
        
        # Si es Enter, procesar el código completo
        if char == '\r' or char == '\n':
            if self.buffer:
                codigo = self.buffer.strip()
                self.buffer = ""
                
                # Validar longitud del código
                if self.longitud_min <= len(codigo) <= self.longitud_max:
                    if self.callback:
                        self.callback(codigo)
                    return codigo
            return None
        else:
            # Acumular caracteres (solo números y letras)
            if char.isalnum():
                self.buffer += char
        
        return None
    
    def validar_codigo(self, codigo):
        """Validar formato de código de barras"""
        # Validar longitud
        if not (self.longitud_min <= len(codigo) <= self.longitud_max):
            return False, "Longitud de código inválida"
        
        # Validar que sea alfanumérico
        if not codigo.isalnum():
            return False, "Código debe ser alfanumérico"
        
        return True, "Código válido"
    
    def generar_codigo_manual(self, id_producto):
        """Generar código manual para productos sin código de barras"""
        prefijo = SCANNER_CONFIG['prefijo_manual']
        return f"{prefijo}{str(id_producto).zfill(8)}"
    
    def es_codigo_manual(self, codigo):
        """Verificar si es un código generado manualmente"""
        return codigo.startswith(SCANNER_CONFIG['prefijo_manual'])


class ScannerListener:
    """
    Escucha eventos del escáner en la ventana activa
    """
    
    def __init__(self, widget, on_scan_callback):
        self.widget = widget
        self.scanner = ScannerManager(callback=on_scan_callback)
        self.bind_events()
    
    def bind_events(self):
        """Vincular eventos de teclado"""
        self.widget.bind('<Key>', self.on_key_press)
    
    def on_key_press(self, event):
        """Manejar evento de tecla presionada"""
        char = event.char
        if char:
            self.scanner.procesar_caracter(char)
    
    def desactivar(self):
        """Desactivar el listener"""
        self.widget.unbind('<Key>')


# Utilidades adicionales para códigos de barras

def calcular_digito_verificador_ean13(codigo_base):
    """
    Calcular dígito verificador para código EAN-13
    Útil para generar códigos de barras propios
    """
    if len(codigo_base) != 12:
        return None
    
    suma = 0
    for i, digito in enumerate(codigo_base):
        if i % 2 == 0:
            suma += int(digito)
        else:
            suma += int(digito) * 3
    
    digito_verificador = (10 - (suma % 10)) % 10
    return str(digito_verificador)


def generar_codigo_ean13_personalizado(prefijo_empresa):
    """
    Generar código EAN-13 personalizado
    prefijo_empresa: 3-4 dígitos que identifican tu negocio
    """
    import random
    
    # Asegurar que el prefijo tenga el formato correcto
    prefijo = str(prefijo_empresa).zfill(3)
    
    # Generar número aleatorio para el producto (8 dígitos)
    numero_producto = str(random.randint(0, 99999999)).zfill(8)
    
    # Combinar prefijo + número
    codigo_base = prefijo + numero_producto
    
    # Calcular dígito verificador
    digito_verificador = calcular_digito_verificador_ean13(codigo_base)
    
    return codigo_base + digito_verificador


def formatear_codigo_barras(codigo):
    """
    Formatear código de barras para mejor visualización
    """
    # EAN-13: XXX-XXXXXXXX-X
    if len(codigo) == 13:
        return f"{codigo[:3]}-{codigo[3:11]}-{codigo[12]}"
    
    # EAN-8: XXXX-XXXX
    elif len(codigo) == 8:
        return f"{codigo[:4]}-{codigo[4:]}"
    
    # Otros formatos
    return codigo
