from flask import Blueprint, request, jsonify

from ai.retreiver import (
    search_drivers,
    search_teams,
    search_circuits,
    search_news,
    search_schedule,
    search_everything
)

ai_bp = Blueprint("ai", __name__)
ai_chat=Blueprint("AI",__name__)


@ai_bp.route("/api/ai/search", methods=["POST"])
def ai_search():

    data = request.get_json() or {}

    query = data.get("query", "").strip()

    collection = data.get("collection", "all")

    limit = data.get("limit", 5)

    if not query:

        return jsonify({

            "success": False,

            "message": "Query cannot be empty."

        }), 400

    try:

        if collection == "drivers":

            results = search_drivers(query, limit)

        elif collection == "teams":

            results = search_teams(query, limit)

        elif collection == "circuits":

            results = search_circuits(query, limit)

        elif collection == "news":

            results = search_news(query, limit)

        elif collection == "schedule":

            results = search_schedule(query, limit)

        else:

            results = search_everything(query, limit)

        return jsonify({

            "success": True,

            "query": query,

            "collection": collection,

            "results": results

        })

    except Exception as e:

        return jsonify({

            "success": False,

            "message": str(e)

        }), 500
@ai_chat.route("/api/ai/chat")
def chat():
    return 1
