from flask import Blueprint, jsonify, request

caja_api_bp = Blueprint('caja_api', __name__)

@caja_api_bp.route('/movimientos_json')
def movimientos_json():
    return jsonify([])
