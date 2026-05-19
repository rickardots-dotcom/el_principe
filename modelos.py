# modelos.py
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class Propietario(db.Model):
    __tablename__ = 'propietarios'
    cedula = db.Column(db.String(20), primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    direccion = db.Column(db.String(200))
    telefono = db.Column(db.String(20))
    email = db.Column(db.String(100))
    contratos = db.relationship('Contrato', backref='propietario', lazy=True)

class Contrato(db.Model):
    __tablename__ = 'contratos'
    num_contrato = db.Column(db.Integer, primary_key=True)  # Secuencial Entero Puro
    cliente_cedula = db.Column(db.String(20), db.ForeignKey('propietarios.cedula'), nullable=False)
    fecha_emision = db.Column(db.DateTime, default=datetime.now)
    articulo = db.Column(db.Text, nullable=False)
    tipo_prenda = db.Column(db.String(50))
    peso = db.Column(db.String(20))
    ubicacion = db.Column(db.String(50), default='LOCAL')
    monto_prestado = db.Column(db.Float, nullable=False)
    porcentaje_interes = db.Column(db.Float, default=10.0)
    plazo_pactado = db.Column(db.Integer, default=3)
    estado = db.Column(db.String(20), default='VIGENTE')
    movimientos = db.relationship('MovimientoContrato', backref='contrato', lazy=True)

    @property
    def actual(self):
        emi = self.fecha_emision
        hoy = datetime.now()
        
        # 1. CÁLCULO FINANCIERO TRADICIONAL DE MESES (Mantiene tu regla de negocio intacta)
        meses_financieros = (hoy.year - emi.year) * 12 + (hoy.month - emi.month)
        if hoy.day > emi.day:
            meses_financieros += 1
        if meses_financieros <= 0:
            meses_financieros = 1
            
        est_din = self.estado
        if self.estado == 'VIGENTE' and meses_financieros > self.plazo_pactado:
            est_din = 'CADUCADO'

        sobreprecio = (self.monto_prestado * (self.porcentaje_interes / 100)) * meses_financieros
        
        # 2. CÁLCULO EXACTO DESGLOSADO PARA EXHIBICIÓN EN TABLA (Meses y Días reales)
        # Calculamos la diferencia de meses pura de calendario sin adelantar el mes
        meses_reales = (hoy.year - emi.year) * 12 + (hoy.month - emi.month)
        if hoy.day < emi.day:
            meses_reales -= 1
            
        # Obtenemos el día de corte correspondiente en el mes actual o anterior
        try:
            # Intentamos usar el mismo día de emisión en el mes evaluado
            if hoy.day >= emi.day:
                fecha_ultimo_aniversario = datetime(hoy.year, hoy.month, emi.day, emi.hour, emi.minute, emi.second)
            else:
                mes_ant = hoy.month - 1 if hoy.month > 1 else 12
                year_ant = hoy.year if hoy.month > 1 else hoy.year - 1
                fecha_ultimo_aniversario = datetime(year_ant, mes_ant, emi.day, emi.hour, emi.minute, emi.second)
        except ValueError:
            # Manejo de desbordes para meses con días diferentes (ej: emision un 31, hoy febrero)
            import calendar
            if hoy.day >= emi.day:
                ultimo_dia = calendar.monthrange(hoy.year, hoy.month)[1]
                fecha_ultimo_aniversario = datetime(hoy.year, hoy.month, ultimo_dia, emi.hour, emi.minute, emi.second)
            else:
                mes_ant = hoy.month - 1 if hoy.month > 1 else 12
                year_ant = hoy.year if hoy.month > 1 else hoy.year - 1
                ultimo_dia = calendar.monthrange(year_ant, mes_ant)[1]
                fecha_ultimo_aniversario = datetime(year_ant, mes_ant, ultimo_dia, emi.hour, emi.minute, emi.second)

        # La diferencia de tiempo desde el último aniversario nos da los días transcurridos exactos
        diferencia_tiempo = hoy - fecha_ultimo_aniversario
        dias_restantes = diferencia_tiempo.days
        
        if meses_reales < 0:
            meses_reales = 0
            dias_restantes = (hoy - emi).days
            if dias_restantes < 0:
                dias_restantes = 0

        return {
            'meses': meses_financieros, # Usado para reportes y lógica interna
            'meses_vencidos': meses_reales, # Usado en la grilla del HTML
            'dias_vencidos_restantes': dias_restantes, # Usado en la grilla del HTML
            'sobreprecio': sobreprecio,
            'total': self.monto_prestado + sobreprecio,
            'estado_dinamico': est_din
        }

class MovimientoContrato(db.Model):
    __tablename__ = 'movimientos_contract'
    id = db.Column(db.Integer, primary_key=True)
    contrato_id = db.Column(db.Integer, db.ForeignKey('contratos.num_contrato'), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.now)
    valor = db.Column(db.Float, nullable=False)
    meses = db.Column(db.Integer)
    movimiento = db.Column(db.String(50))

class CajaDiaria(db.Model):
    __tablename__ = 'caja_diaria'
    id = db.Column(db.Integer, primary_key=True)
    fecha_apertura = db.Column(db.DateTime, default=datetime.now)
    fecha_cierre = db.Column(db.DateTime, nullable=True)
    saldo_inicial = db.Column(db.Float, nullable=False)
    saldo_teorico = db.Column(db.Float, nullable=False)
    saldo_real = db.Column(db.Float, nullable=True)
    estado = db.Column(db.String(10), default='ABIERTA')
    movimientos_manuales = db.relationship('MovimientoCajaManual', backref='caja', lazy=True)

class MovimientoCajaManual(db.Model):
    __tablename__ = 'movimientos_caja_manual'
    id = db.Column(db.Integer, primary_key=True)
    caja_id = db.Column(db.Integer, db.ForeignKey('caja_diaria.id'), nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.now)
    tipo = db.Column(db.String(30), nullable=False)  # 'INGRESO', 'EGRESO', 'GASTO'
    valor = db.Column(db.Float, nullable=False)
    descripcion = db.Column(db.String(250), nullable=False)

class Usuario(db.Model):
    __tablename__ = 'usuarios'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    rol = db.Column(db.String(20), default='cajero')
