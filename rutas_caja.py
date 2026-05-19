from flask import Blueprint, request, jsonify
from datetime import datetime
from modelos import db, Caja, MovimientoCaja

caja_bp = Blueprint('caja', __name__, url_prefix='/caja')

@caja_bp.route('/abrir', methods=['POST'])
def abrir_caja():
    caja_activa = Caja.query.filter_by(estado='ABIERTA').first()
    if caja_activa:
        return jsonify({'status': 'error', 'message': 'Ya existe una caja abierta.'}), 400
    
    try:
        monto_inicial = float(request.form.get('saldo_inicial', 0.0))
    except ValueError:
        monto_inicial = 0.0

    nueva_caja = Caja(
        fecha_apertura=datetime.now(),
        saldo_inicial=monto_inicial,
        saldo_teorico=monto_inicial,
        estado='ABIERTA'
    )
    db.session.add(nueva_caja)
    db.session.commit()
    return jsonify({'status': 'success'})

@caja_bp.route('/cerrar', methods=['POST'])
def cerrar_caja():
    caja_activa = Caja.query.filter_by(estado='ABIERTA').first()
    if not caja_activa:
        return jsonify({'status': 'error', 'message': 'No hay ninguna caja abierta para cerrar.'}), 400

    try:
        monto_real = float(request.form.get('saldo_real', 0.0))
    except ValueError:
        monto_real = 0.0

    caja_activa.fecha_cierre = datetime.now()
    caja_activa.saldo_real = monto_real
    caja_activa.estado = 'CERRADA'
    db.session.commit()
    return jsonify({'status': 'success'})

@caja_bp.route('/movimiento_manual', methods=['POST'])
def movimiento_manual():
    caja_activa = Caja.query.filter_by(estado='ABIERTA').first()
    if not caja_activa:
        return jsonify({'status': 'error', 'message': 'No se pueden registrar movimientos si la caja está CERRADA.'}), 400

    tipo = request.form.get('tipo_movimiento_manual') # INGRESO, SALIDA, GASTO
    try:
        valor = float(request.form.get('valor_manual', 0.0))
    except ValueError:
        return jsonify({'status': 'error', 'message': 'Valor numérico inválido.'}), 400
        
    desc = request.form.get('descripcion_manual', '').strip().upper()

    if valor <= 0:
        return jsonify({'status': 'error', 'message': 'El valor debe ser mayor a cero.'}), 400

    # Lógica matemática abierta para cualquier usuario del sistema
    if tipo == 'INGRESO':
        caja_activa.saldo_teorico += valor
        tipo_auditoria = 'INGRESO_CAPITAL'
    elif tipo == 'SALIDA':
        if caja_activa.saldo_teorico < valor:
            return jsonify({'status': 'error', 'message': f'Fondos insuficientes. Saldo disponible: ${caja_activa.saldo_teorico:.2f}'}), 400
        caja_activa.saldo_teorico -= valor
        valor = -valor
        tipo_auditoria = 'SALIDA_CAPITAL'
    elif tipo == 'GASTO':
        if caja_activa.saldo_teorico < valor:
            return jsonify({'status': 'error', 'message': f'Fondos insuficientes para cubrir el gasto. Saldo disponible: ${caja_activa.saldo_teorico:.2f}'}), 400
        caja_activa.saldo_teorico -= valor
        valor = -valor
        tipo_auditoria = 'GASTO_ADMINISTRATIVO'
    else:
        return jsonify({'status': 'error', 'message': 'Tipo de movimiento no válido.'}), 400

    nuevo_mov = MovimientoCaja(
        num_contrato=None,
        tipo_movimiento=tipo_auditoria,
        valor=valor,
        fecha=datetime.now(),
        descripcion=desc
    )
    db.session.add(nuevo_mov)
    db.session.commit()
    return jsonify({'status': 'success'})
