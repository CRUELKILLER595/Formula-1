
import logging
import re

from flask import Blueprint, jsonify, request

ai_bp = Blueprint('ai', __name__)


# =========================================================
# HELPER 1: Normalize driver identifiers
# Supports:
# VER
# max_verstappen
# Max Verstappen
# =========================================================

def normalize_driver_key(value):
    return re.sub(
        r'[^a-z0-9]+',
        '',
        str(value).lower()
    )


# =========================================================
# HELPER 2: Find driver in Firestore
# Supports document ID, driver code, driver_id and name.
# =========================================================

def find_driver(db, driver_id):

    drivers_ref = db.collection('drivers')

    # First attempt: direct Firestore document lookup.
    doc = drivers_ref.document(driver_id).get()

    if doc.exists:
        return doc

    wanted = normalize_driver_key(driver_id)

    # Fallback: search existing driver records.
    for candidate in drivers_ref.stream():

        data = candidate.to_dict() or {}

        identifiers = [
            candidate.id,
            data.get('code'),
            data.get('driver_id'),
            data.get('name')
        ]

        for identifier in identifiers:

            if not identifier:
                continue

            if normalize_driver_key(identifier) == wanted:
                return candidate

    return None


# =========================================================
# HELPER 3: Find the driver's ELO record
# ELO information is stored in the driver_elo collection.
# =========================================================

def find_driver_elo(db, driver_doc_id, driver_data):

    elo_ref = db.collection('driver_elo')

    identifiers = [
        driver_doc_id,
        driver_data.get('code'),
        driver_data.get('driver_id'),
        driver_data.get('name')
    ]

    normalized_ids = {
        normalize_driver_key(value)
        for value in identifiers
        if value
    }

    # First attempt: direct document lookups.
    for identifier in identifiers:

        if not identifier:
            continue

        doc = elo_ref.document(str(identifier)).get()

        if doc.exists:
            return doc.to_dict() or {}

    # Fallback: scan ELO documents using stored identifiers.
    for candidate in elo_ref.stream():

        data = candidate.to_dict() or {}

        candidate_ids = [
            candidate.id,
            data.get('id'),
            data.get('driver_id'),
            data.get('code'),
            data.get('name')
        ]

        for identifier in candidate_ids:

            if not identifier:
                continue

            if normalize_driver_key(identifier) in normalized_ids:
                return data

    return {}


# =========================================================
# HELPER 4: Determine HTTP status from API exceptions
# =========================================================

def get_error_status(exc):

    possible_codes = [
        getattr(exc, 'code', None),
        getattr(exc, 'status_code', None)
    ]

    response = getattr(exc, 'response', None)

    if response is not None:
        possible_codes.append(
            getattr(response, 'status_code', None)
        )

    for code in possible_codes:

        try:
            code = int(code)
        except (TypeError, ValueError):
            continue

        if code in (408, 429, 500, 502, 503, 504):
            return code

    message = str(exc).lower()
    if "429" in message or "rate limit" in message or "resource_exhausted" in message:
        return 429
    if "503" in message or "unavailable" in message:
        return 503
    if "504" in message or "deadline exceeded" in message or "timed out" in message:
        return 504

    return 500


# =========================================================
# HELPER 5: Consistent AI error responses
# =========================================================

def error_response(exc):

    status = get_error_status(exc)

    if status == 503:
        message = (
            'The AI service is temporarily unavailable. '
            'Please try again shortly.'
        )

    elif status == 429:
        message = (
            'The AI service rate limit has been reached. '
            'Please try again later.'
        )

    elif status == 504:
        message = (
            'The AI service request timed out. '
            'Please try again.'
        )

    else:
        logging.exception("TrackSide AI request failed")
        message = (
            "The AI request failed unexpectedly. "
            "Please retry, and check the backend logs if it continues."
        )

    return jsonify({
        'success': False,
        'message': message
    }), status


# =========================================================
# HELPER 6: Validate AI request payload
# =========================================================

def _query_payload():

    data = request.get_json(silent=True) or {}

    query = data.get('query') or data.get('message') or ''
    query = str(query).strip()

    if not query:

        return None, (
            jsonify({
                'success': False,
                'message': 'Query cannot be empty.'
            }),
            400
        )

    if len(query) > 1200:

        return None, (
            jsonify({
                'success': False,
                'message': (
                    'Query is too long '
                    '(maximum 1200 characters).'
                )
            }),
            400
        )

    try:
        limit = max(
            1,
            min(int(data.get('limit', 4)), 6)
        )

    except (TypeError, ValueError):
        limit = 4

    history = data.get('history', [])
    if not isinstance(history, list):
        history = []

    return {
        'query': query,
        'limit': limit,
        'collection': data.get('collection', 'all'),
        'history': history
    }, None


# =========================================================
# ROUTE 1: SEMANTIC SEARCH
# POST /api/ai/search
# =========================================================

@ai_bp.route('/api/ai/search', methods=['POST'])
def ai_search():

    payload, error = _query_payload()

    if error:
        return error

    try:

        # Keep the existing module spelling: retreiver.py
        from ai.retreiver import (
            COLLECTIONS,
            semantic_search,
            search_everything
        )

        collection = payload['collection']

        if collection == 'all':

            results = search_everything(
                payload['query'],
                payload['limit']
            )

        elif collection in COLLECTIONS:

            results = semantic_search(
                collection,
                payload['query'],
                payload['limit']
            )

        else:

            return jsonify({
                'success': False,
                'message': 'Unknown collection.'
            }), 400

        return jsonify({
            'success': True,
            'query': payload['query'],
            'collection': collection,
            'results': results
        })

    except Exception as exc:

        return error_response(exc)


# =========================================================
# ROUTE 2: HYBRID AI CHATBOT
# POST /api/ai/chat
# =========================================================

@ai_bp.route('/api/ai/chat', methods=['POST'])
def ai_chat():

    payload, error = _query_payload()

    if error:
        return error

    try:

        from ai.agent import answer_agent

        result = answer_agent(
            payload['query'],
            history=payload.get('history', []),
            limit=payload['limit']
        )

        # Keep provider identity, fallback attempts and retrieval provenance
        # internal. The chat client only needs the natural-language answer.
        return jsonify({
            'success': True,
            'query': payload['query'],
            'answer': result['answer']
        })

    except ValueError as exc:

        return jsonify({
            'success': False,
            'message': str(exc)
        }), 400

    except Exception as exc:

        return error_response(exc)


# =========================================================
# ROUTE 3: AI DRIVER SUMMARY
#
# GET /api/ai/driver/<driver_id>/summary
#
# Supported identifiers:
# VER
# max_verstappen
# Max Verstappen
#
# Combines:
# - Firestore driver information
# - Firestore ELO ratings
# - ELO history
# - ELO calculation metadata
# - Provider-generated driver summary
# =========================================================

@ai_bp.route('/api/ai/driver/<driver_id>/summary', methods=['GET'])
def driver_summary(driver_id):

    try:

        from services.firestore_services import db

        # -------------------------------------------------
        # STEP 1: Find driver
        # -------------------------------------------------

        doc = find_driver(db, driver_id)

        if doc is None:

            return jsonify({
                'success': False,
                'message': 'Driver not found.'
            }), 404

        driver = doc.to_dict() or {}

        # -------------------------------------------------
        # STEP 2: Retrieve separate ELO record
        # -------------------------------------------------

        elo_data = find_driver_elo(
            db,
            doc.id,
            driver
        )

        # -------------------------------------------------
        # STEP 3: Combine driver and ELO information
        # -------------------------------------------------

        summary_data = dict(driver)

        elo_fields = {
            'elo': 'elo',
            'elo_history': 'elo_history',
            'peak_elo': 'peak_elo',
            'method': 'elo_method',
            'k_factor': 'elo_k_factor',
            'source': 'elo_source'
        }

        for source_field, target_field in elo_fields.items():

            value = elo_data.get(source_field)

            if value is not None:
                summary_data[target_field] = value

        # -------------------------------------------------
        # STEP 4: Prepare facts for Gemini
        # -------------------------------------------------

        fields = [
            'name',
            'code',
            'team',
            'nationality',
            'championships',
            'wins',
            'podiums',
            'elo',
            'peak_elo',
            'elo_history',
            'elo_method',
            'elo_k_factor',
            'elo_source'
        ]

        facts = '\n'.join(
            f'{key}: {summary_data.get(key, "")}'
            for key in fields
        )

        # -------------------------------------------------
        # STEP 5: Generate driver summary
        # -------------------------------------------------

        from ai.llm import generate_text_with_metadata
        from ai.prompts import SYSTEM_INSTRUCTION

        prompt = (
            'Write a concise and informative Formula 1 '
            'driver profile using only the stored facts below.\n\n'

            'Include the driver name, nationality, team, '
            'championships, wins and podiums when available.\n\n'

            'Explain the current ELO rating, peak ELO rating '
            'and year-by-year ELO history when available.\n\n'

            'Explain the recorded ELO methodology, K-factor '
            'and data source using only the information provided.\n\n'

            'Do not invent missing statistics or mathematical '
            'details of the ELO algorithm.\n\n'

            'Clearly identify missing information.\n\n'

            'STORED DRIVER DATA:\n'
            + facts
        )

        summary_result = generate_text_with_metadata(
            prompt,
            SYSTEM_INSTRUCTION
        )
        summary = summary_result['text']

        # -------------------------------------------------
        # STEP 6: Return complete response
        # -------------------------------------------------

        return jsonify({

            'success': True,

            'driver_id': doc.id,

            'driver_name': driver.get('name', ''),

            'elo': summary_data.get('elo'),

            'peak_elo': summary_data.get('peak_elo'),

            'elo_history': summary_data.get(
                'elo_history',
                {}
            ),

            'elo_method': summary_data.get('elo_method'),

            'elo_k_factor': summary_data.get('elo_k_factor'),

            'elo_source': summary_data.get('elo_source'),

            'summary': summary,
            'provider': summary_result.get('provider'),
            'model': summary_result.get('model'),
            'fallback_used': bool(summary_result.get('fallback_used', False)),
            'providers_tried': summary_result.get('providers_tried', [])

        })

    except Exception as exc:

        return error_response(exc)
