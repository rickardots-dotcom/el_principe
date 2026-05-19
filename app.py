# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# Importación del núcleo de base de datos y modelos independientes
from modelos import db, Propietario, Contrato, MovimientoContrato, CajaDiaria, MovimientoCajaManual, Usuario

app = Flask(__name__)
app.config['SECRET_KEY'] = 'el_principe_secret_token_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///sistema_empenos.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Vincular la instancia de SQLAlchemy con la aplicación Flask
db.init_app(app)

# ==============================================================================
# REGISTRO MODULAR DE COMPONENTES DE CAJA (BLUEPRINTS)
# ==============================================================================
from controladores_caja import caja_api_bp
app.register_blueprint(caja_api_bp, url_prefix='/caja')

# ==========================================
# DECORADOR DE PROTECCIÓN DE SESIÓN (LOGIN)
# ==========================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# ==========================================
# RUTAS DE CONTROL DE ACCESO Y AUTENTICACIÓN
# ==========================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip().upper()
        password = request.form.get('password', '')
        
        user = Usuario.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['rol'] = user.rol
            return redirect(url_for('index'))
            
        flash('Credenciales incorrectas de acceso.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ==============================================================================
# RUTA PRINCIPAL DE CONTROL DE LA CAJA CHICA Y CONTRATOS TRAS LOGUEO
# ==============================================================================
@app.route('/')
@login_required
def index():
    caja_hoy = CajaDiaria.query.filter_by(estado='ABIERTA').first()
    todos_contratos = Contrato.query.order_by(Contrato.num_contrato.desc()).all()
    
    return render_template(
        'index.html',
        caja=caja_hoy,
        contratos=todos_contratos
    )

# Ruta asíncrona requerida por el buscador de cédulas en el frontend
@app.route('/buscar_cliente/<cedula>')
@login_required
def buscar_cliente(cedula):
    p = Propietario.query.filter_by(cedula=cedula).first()
    if p:
        return jsonify({
            'encontrado': True,
            'nombre': p.nombre,
            'tel': p.telefono,
            'email': p.email,
            'dir': p.direccion
        })
    return jsonify({'encontrado': False})

# ==============================================================================
# LÓGICA Y GESTIÓN DE CONTRATOS (CRUD DE EMPEÑOS)
# ==============================================================================
@app.route('/siguiente_contrato', methods=['GET'])
@login_required
def siguiente_contrato():
    ultimo = Contrato.query.order_by(Contrato.num_contrato.desc()).first()
    siguiente_numero = 1001 if not ultimo else ultimo.num_contrato + 1
    return jsonify({'siguiente': siguiente_numero})

@app.route('/nuevo', methods=['POST'])
@login_required
def guardar_o_actualizar_contrato():
    try:
        num_contrato = int(request.form.get('num_contrato'))
        cedula = request.form.get('cliente_cedula', '').strip()
        nombre = request.form.get('nombre_cliente', '').strip().upper()
        telefono = request.form.get('telefono_cliente', '').strip()
        email = request.form.get('email_cliente', '').strip()
        direccion = request.form.get('direccion_cliente', '').strip().upper()
        
        articulo = request.form.get('articulo', '').strip().upper()
        tipo_prenda = request.form.get('tipo_prenda', 'OTROS')
        peso = float(request.form.get('peso') or 0)
        ubicacion = request.form.get('ubicacion', 'LOCAL')
        
        fecha_emision_str = request.form.get('fecha_emision')
        fecha_emision = datetime.strptime(fecha_emision_str, '%Y-%m-%d') if fecha_emision_str else datetime.now()
        
        plazo_meses = int(request.form.get('plazo_meses', 1))
        monto = float(request.form.get('monto_prestado', 0))
        porcentaje_interes = float(request.form.get('porcentaje_interes', 10))
        nuevo_estado = request.form.get('estado_oculto_input', 'VIGENTE').strip().upper()

        if not cedula or not nombre or not articulo or monto <= 0:
            return jsonify({'status': 'error', 'message': 'Faltan datos obligatorios'}), 400

        propietario = Propietario.query.filter_by(cedula=cedula).first()
        if not propietario:
            propietario = Propietario(cedula=cedula, nombre=nombre, telefono=telefono, email=email, direccion=direccion)
            db.session.add(propietario)
        else:
            propietario.nombre = nombre
            propietario.telefono = telefono
            propietario.email = email
            propietario.direccion = direccion
        
        db.session.flush() # Forzar sincronización del propietario antes de evaluar el contrato

        contrato = Contrato.query.filter_by(num_contrato=num_contrato).first()
        
        if contrato:
            if contrato.estado != nuevo_estado:
                caja_activa = CajaDiaria.query.filter_by(estado='ABIERTA').first()
                if not caja_activa:
                    return jsonify({'status': 'error', 'message': 'Debe abrir caja antes de cambiar estados financieros.'}), 400
                
                if nuevo_estado == 'RESUELTO':
                    caja_activa.saldo_teorico += contrato.actual['total']
                elif nuevo_estado == 'VIGENTE' and contrato.estado == 'RESUELTO':
                    caja_activa.saldo_teorico -= contrato.actual['total']
                    
                contrato.estado = nuevo_estado
                mov_historial = MovimientoContrato(contrato_id=contrato.num_contrato, movimiento=f"CAMBIO A {nuevo_estado}", valor=contrato.actual['total'])
                db.session.add(mov_historial)

            contrato.cliente_cedula = cedula
            contrato.articulo = articulo
            contrato.tipo_prenda = tipo_prenda
            contrato.peso = str(peso)
            contrato.ubicacion = ubicacion
            contrato.plazo_pactado = plazo_meses
            contrato.monto_prestado = monto
            contrato.porcentaje_interes = porcentaje_interes
            contrato.fecha_emision = fecha_emision
        else:
            contrato = Contrato(
                num_contrato=num_contrato, cliente_cedula=cedula, articulo=articulo,
                tipo_prenda=tipo_prenda, peso=str(peso), ubicacion=ubicacion,
                monto_prestado=monto, porcentaje_interes=porcentaje_interes,
                plazo_pactado=plazo_meses, fecha_emision=fecha_emision, estado='VIGENTE'
            )
            db.session.add(contrato)
            db.session.flush()
            
            mov_inicial = MovimientoContrato(contrato_id=contrato.num_contrato, movimiento="APERTURA", valor=monto)
            db.session.add(mov_inicial)

        db.session.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/obtener_contrato/<int:id>', methods=['GET'])
@login_required
def obtener_contrato(id):
    c = Contrato.query.get(id)
    if not c:
        return jsonify({'encontrado': False}), 404
        
    sobreprecio_real = c.actual.get('sobreprecio', 0.00) if isinstance(c.actual, dict) else (c.actual.sobreprecio or 0.00)
    total_real = c.actual.get('total', c.monto_prestado) if isinstance(c.actual, dict) else c.actual.total

    return jsonify({
        'encontrado': True,
        'num_contrato': c.num_contrato,
        'cedula': c.cliente_cedula,
        'nombre': c.propietario.nombre,
        'telefono': c.propietario.telefono,
        'email': c.propietario.email,
        'direccion': c.propietario.direccion,
        'articulo': c.articulo,
        'tipo_prenda': c.tipo_prenda,
        'peso': c.peso,
        'ubicacion': c.ubicacion,
        'fecha_emision': c.fecha_emision.strftime('%Y-%m-%d') if c.fecha_emision else datetime.now().strftime('%Y-%m-%d'),
        'plazo_meses': c.plazo_pactado,
        'monto': c.monto_prestado,
        'porcentaje_interes': c.porcentaje_interes,
        'estado': c.estado,
        'sobreprecio_real': sobreprecio_real,
        'total_real': total_real
    })

@app.route('/eliminar/<int:id>', methods=['GET'])
@login_required
def eliminar_contrato(id):
    try:
        c = Contrato.query.get(id)
        if c:
            MovimientoContrato.query.filter_by(contrato_id=c.num_contrato).delete()
            db.session.delete(c)
            db.session.commit()
            flash(f'Contrato #{id} eliminado correctamente.', 'success')
        else:
            flash('El contrato solicitado no existe.', 'warning')
    except Exception as e:
        db.session.rollback()
        flash(f'Error al eliminar contrato: {str(e)}', 'danger')
    return redirect(url_for('index'))

@app.route('/caja/movimiento_manual', methods=['POST'])
@login_required
def caja_movimiento_manual():
    try:
        caja = CajaDiaria.query.filter_by(estado='ABIERTA').first()
        if not caja:
            return jsonify({'status': 'error', 'message': 'No existe una caja abierta actualmente'}), 400
            
        tipo = request.form.get('tipo_movimiento_manual', '').strip().upper()
        val = float(request.form.get('valor_manual') or 0)
        desc = request.form.get('descripcion_manual', '').strip().upper()
        
        if not tipo or val <= 0 or not desc:
            return jsonify({'status': 'error', 'message': 'Todos los campos son obligatorios'}), 400
            
        if tipo not in ['INGRESO', 'EGRESO', 'GASTO']:
            return jsonify({'status': 'error', 'message': 'Tipo de movimiento inválido'}), 400

        if tipo == 'INGRESO':
            caja.saldo_teorico += val
        elif tipo in ['EGRESO', 'GASTO']:
            caja.saldo_teorico -= val

        movimiento = MovimientoCajaManual(caja_id=caja.id, tipo=tipo, valor=val, descripcion=desc)
        db.session.add(movimiento)
        db.session.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.cli.command("init-db")
def init_db():
    db.create_all()
    if not Usuario.query.filter_by(username='NELS_ADMIN').first():
        admin_user = Usuario(
            username='NELS_ADMIN',
            password_hash=generate_password_hash('admin123'),
            rol='administrador'
        )
        db.session.add(admin_user)
        db.session.commit()
        print("Base de datos estructurada y usuario NELS_ADMIN generado.")

if __name__ == '__main__':
    app.run(debug=True, port=5000)
