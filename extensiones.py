# -*- coding: utf-8 -*-
from flask_sqlalchemy import SQLAlchemy

# =======================================================================
# INSTANCIA CENTRALIZADA DE LA BASE DE DATOS (V8.8 Modular)
# Permite a los blueprints independientes acceder a los modelos sin romper app.py
# =======================================================================
db = SQLAlchemy()
