# utils/reports.py
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from datetime import datetime
import os
from config import COLORES, EMPRESA

class ReportGenerator:
    """Generador de reportes en Excel"""
    
    @staticmethod
    def exportar_inventario(productos, ruta_archivo=None):
        """Exportar inventario completo a Excel"""
        if not ruta_archivo:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            ruta_archivo = f"Inventario_{timestamp}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Inventario"
        
        # Estilos
        header_fill = PatternFill(start_color="6B46C1", end_color="6B46C1", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=12)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Título del reporte
        ws.merge_cells('A1:J1')
        titulo = ws['A1']
        titulo.value = f"{EMPRESA['nombre']} - Reporte de Inventario"
        titulo.font = Font(size=16, bold=True, color="6B46C1")
        titulo.alignment = Alignment(horizontal='center')
        
        ws.merge_cells('A2:J2')
        fecha_cell = ws['A2']
        fecha_cell.value = f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"
        fecha_cell.alignment = Alignment(horizontal='center')
        
        # Encabezados
        headers = ['ID', 'Código', 'Nombre', 'Descripción', 'Precio Compra', 
                   'Precio Venta', 'Stock', 'Stock Mín', 'Categoría', 'Proveedor']
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
            cell.border = border
        
        # Datos
        for row, producto in enumerate(productos, 5):
            for col, valor in enumerate(producto, 1):
                cell = ws.cell(row=row, column=col)
                cell.value = valor
                cell.border = border
                
                # Resaltar stock bajo
                if col == 7 and producto[6] <= producto[7]:  # stock <= stock_minimo
                    cell.fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
                    cell.font = Font(color="DC2626", bold=True)
        
        # Ajustar anchos de columna
        column_widths = [8, 15, 30, 35, 12, 12, 10, 10, 15, 20]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[chr(64 + col)].width = width
        
        # Resumen
        resumen_row = len(productos) + 6
        ws.merge_cells(f'A{resumen_row}:D{resumen_row}')
        resumen_cell = ws[f'A{resumen_row}']
        resumen_cell.value = "RESUMEN"
        resumen_cell.font = Font(bold=True, size=12)
        
        total_productos = len(productos)
        valor_inventario = sum(p[6] * p[5] for p in productos)  # stock * precio_venta
        productos_bajo_stock = sum(1 for p in productos if p[6] <= p[7])
        
        ws[f'A{resumen_row+1}'] = f"Total de productos: {total_productos}"
        ws[f'A{resumen_row+2}'] = f"Valor total del inventario: S/ {valor_inventario:,.2f}"
        ws[f'A{resumen_row+3}'] = f"Productos con stock bajo: {productos_bajo_stock}"
        
        wb.save(ruta_archivo)
        return ruta_archivo
    
    @staticmethod
    def exportar_ventas(ventas, fecha_inicio, fecha_fin, ruta_archivo=None):
        """Exportar reporte de ventas a Excel"""
        if not ruta_archivo:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            ruta_archivo = f"Ventas_{timestamp}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Ventas"
        
        # Estilos
        header_fill = PatternFill(start_color="6B46C1", end_color="6B46C1", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=12)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Título
        ws.merge_cells('A1:F1')
        titulo = ws['A1']
        titulo.value = f"{EMPRESA['nombre']} - Reporte de Ventas"
        titulo.font = Font(size=16, bold=True, color="6B46C1")
        titulo.alignment = Alignment(horizontal='center')
        
        ws.merge_cells('A2:F2')
        periodo = ws['A2']
        periodo.value = f"Período: {fecha_inicio} a {fecha_fin}"
        periodo.alignment = Alignment(horizontal='center')
        
        # Encabezados
        headers = ['ID', 'Fecha', 'Total', 'Método Pago', 'Cliente', 'Usuario']
        
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=4, column=col)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
            cell.border = border
        
        # Datos
        for row, venta in enumerate(ventas, 5):
            for col, valor in enumerate(venta, 1):
                cell = ws.cell(row=row, column=col)
                cell.value = valor
                cell.border = border
                
                # Formato de moneda para total
                if col == 3:
                    cell.number_format = '"S/ "#,##0.00'
        
        # Ajustar anchos
        column_widths = [8, 20, 12, 15, 20, 15]
        for col, width in enumerate(column_widths, 1):
            ws.column_dimensions[chr(64 + col)].width = width
        
        # Resumen
        resumen_row = len(ventas) + 6
        ws.merge_cells(f'A{resumen_row}:B{resumen_row}')
        resumen_cell = ws[f'A{resumen_row}']
        resumen_cell.value = "RESUMEN"
        resumen_cell.font = Font(bold=True, size=12)
        
        total_ventas = len(ventas)
        monto_total = sum(v[2] for v in ventas)
        promedio_venta = monto_total / total_ventas if total_ventas > 0 else 0
        
        ws[f'A{resumen_row+1}'] = f"Total de ventas: {total_ventas}"
        ws[f'A{resumen_row+2}'] = f"Monto total: S/ {monto_total:,.2f}"
        ws[f'A{resumen_row+3}'] = f"Promedio por venta: S/ {promedio_venta:,.2f}"
        
        wb.save(ruta_archivo)
        return ruta_archivo
    
    @staticmethod
    def exportar_productos_mas_vendidos(productos_ventas, ruta_archivo=None):
        """Exportar productos más vendidos"""
        if not ruta_archivo:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            ruta_archivo = f"Top_Productos_{timestamp}.xlsx"
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Top Productos"
        
        header_fill = PatternFill(start_color="6B46C1", end_color="6B46C1", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True, size=12)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        ws.merge_cells('A1:D1')
        titulo = ws['A1']
        titulo.value = f"{EMPRESA['nombre']} - Productos Más Vendidos"
        titulo.font = Font(size=16, bold=True, color="6B46C1")
        titulo.alignment = Alignment(horizontal='center')
        
        # Encabezados
        headers = ['Producto', 'Cantidad Vendida', 'Monto (S/)', 'Participación (%)']
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=3, column=col)
            cell.value = header
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='center')
            cell.border = border
        
        total_cant = sum(p[1] for p in productos_ventas) if productos_ventas else 0
        total_monto = sum(p[2] for p in productos_ventas) if productos_ventas else 0
        
        for row, p in enumerate(productos_ventas, 4):
            ws.cell(row=row, column=1, value=p[0]).border = border
            ws.cell(row=row, column=2, value=p[1]).border = border
            monto_cell = ws.cell(row=row, column=3, value=p[2])
            monto_cell.border = border
            monto_cell.number_format = '"S/ "#,##0.00'
            
            participacion = (p[1] / total_cant * 100) if total_cant else 0
            part_cell = ws.cell(row=row, column=4, value=round(participacion, 2))
            part_cell.border = border
        
        # Totales
        resumen_row = len(productos_ventas) + 5
        ws[f'A{resumen_row}'] = "Totales"
        ws[f'A{resumen_row}'].font = Font(bold=True)
        ws[f'B{resumen_row}'] = total_cant
        total_cell = ws[f'C{resumen_row}']
        total_cell.value = total_monto
        total_cell.number_format = '"S/ "#,##0.00'
        
        # Anchos de columnas
        ws.column_dimensions['A'].width = 35
        ws.column_dimensions['B'].width = 18
        ws.column_dimensions['C'].width = 18
        ws.column_dimensions['D'].width = 18
        
        wb.save(ruta_archivo)
        return ruta_archivo


class TicketGenerator:
    """Generador de tickets de venta"""
    
    @staticmethod
    def generar_ticket_texto(venta_id, items, total, cliente=None):
        """Generar ticket en formato texto plano"""
        ticket = []
        ticket.append("=" * 40)
        ticket.append(EMPRESA['nombre'].center(40))
        ticket.append(f"Tel: {EMPRESA['telefono']}".center(40))
        ticket.append("=" * 40)
        ticket.append(f"Ticket N°: {str(venta_id).zfill(6)}")
        ticket.append(f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
        if cliente:
            ticket.append(f"Cliente: {cliente}")
        ticket.append("-" * 40)
        ticket.append(f"{'Producto':<20} {'Cant':>5} {'Precio':>7} {'Total':>7}")
        ticket.append("-" * 40)
        
        for item in items:
            nombre = item['nombre'][:20]
            cant = item['cantidad']
            precio = item['precio']
            subtotal = item['subtotal']
            ticket.append(f"{nombre:<20} {cant:>5} {precio:>7.2f} {subtotal:>7.2f}")
        
        ticket.append("-" * 40)
        ticket.append(f"{'TOTAL':<33} S/ {total:>7.2f}")
        ticket.append("=" * 40)
        ticket.append("¡Gracias por su compra!".center(40))
        ticket.append("=" * 40)
        
        return "\n".join(ticket)
    
    @staticmethod
    def imprimir_ticket(ticket_texto):
        """Enviar ticket a la impresora (implementación básica)"""
        try:
            # En Windows, se puede usar:
            # os.startfile(archivo_ticket, "print")
            
            # Por ahora, guardar en archivo
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            archivo = f"ticket_{timestamp}.txt"
            with open(archivo, 'w', encoding='utf-8') as f:
                f.write(ticket_texto)
            
            return True, archivo
        except Exception as e:
            return False, str(e)
