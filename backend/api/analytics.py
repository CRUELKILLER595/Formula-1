from flask import Blueprint, jsonify
from services.firestore_services import db

analytics_bp = Blueprint('analytics', __name__)


@analytics_bp.route('/api/analytics/elo')
def elo_leaderboard():
    rows = []
    for doc in db.collection('driver_elo').stream():
        item = doc.to_dict() or {}
        item['id'] = doc.id
        rows.append(item)
    rows.sort(key=lambda item: float(item.get('elo') or 0), reverse=True)
    return jsonify(rows)


@analytics_bp.route('/api/analytics/elo/<driver_id>')
def driver_elo(driver_id):
    doc = db.collection('driver_elo').document(driver_id).get()
    if not doc.exists:
        return jsonify({'error': 'ELO record not found', 'driver_id': driver_id}), 404
    item = doc.to_dict() or {}
    item['id'] = doc.id
    return jsonify(item)
