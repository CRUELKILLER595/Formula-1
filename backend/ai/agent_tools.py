"""Read-only tools exposed to the TrackSide Gemini agent.

Every tool reads existing Firestore or ChromaDB data. No write, delete,
payment, administrative, or arbitrary-code tools are exposed to the model.
"""
from __future__ import annotations

import json
import re
from typing import Any


def _normalize(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").lower())


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def build_agent_tools(default_limit: int = 2):
    """Build request-scoped tool functions and their evidence registry."""
    from services.firestore_services import db

    default_limit = max(1, min(int(default_limit or 2), 4))
    evidence: list[dict] = []
    tools_used: list[str] = []
    evidence_keys: dict[str, str] = {}

    def mark_tool(name: str) -> None:
        if name not in tools_used:
            tools_used.append(name)

    def add_evidence(collection: str, document_id: str, label: str) -> str:
        key = f"{collection}/{document_id}"
        if key in evidence_keys:
            return evidence_keys[key]

        source_id = f"S{len(evidence) + 1}"
        evidence_keys[key] = source_id
        evidence.append({
            "id": source_id,
            "collection": collection,
            "record_id": str(document_id),
            "label": str(label or document_id),
        })
        return source_id

    def find_document(collection_name: str, query: str):
        """Find a Firestore record by document ID, code, or display name."""
        raw = str(query or "").strip()
        if not raw:
            return None

        direct = db.collection(collection_name).document(raw).get()
        if direct.exists:
            return direct

        wanted = _normalize(raw)
        if not wanted:
            return None

        for candidate in db.collection(collection_name).stream():
            data = candidate.to_dict() or {}
            identifiers = (
                candidate.id,
                data.get("code"),
                data.get("driver_id"),
                data.get("constructor_id"),
                data.get("team_id"),
                data.get("circuit_id"),
                data.get("name"),
                data.get("Name"),
                data.get("location"),
                data.get("country"),
            )
            if any(_normalize(value) == wanted for value in identifiers if value):
                return candidate
        return None

    def driver_elo(driver_doc_id: str, driver_data: dict) -> tuple[str | None, dict]:
        identifiers = [
            driver_doc_id,
            driver_data.get("code"),
            driver_data.get("driver_id"),
            driver_data.get("name"),
        ]
        normalized = {_normalize(value) for value in identifiers if value}

        for identifier in identifiers:
            if not identifier:
                continue
            candidate = db.collection("driver_elo").document(str(identifier)).get()
            if candidate.exists:
                return candidate.id, (candidate.to_dict() or {})

        for candidate in db.collection("driver_elo").stream():
            data = candidate.to_dict() or {}
            candidate_ids = [
                candidate.id,
                data.get("id"),
                data.get("driver_id"),
                data.get("code"),
                data.get("name"),
            ]
            if any(_normalize(value) in normalized for value in candidate_ids if value):
                return candidate.id, data
        return None, {}

    def driver_payload(query: str):
        doc = find_document("drivers", query)
        if doc is None:
            return None

        data = doc.to_dict() or {}
        elo_doc_id, elo = driver_elo(doc.id, data)
        selected = {
            key: data.get(key)
            for key in (
                "name", "code", "driver_id", "team", "nationality",
                "championships", "wins", "podiums", "pole_positions",
                "fastest_laps", "points", "grand_prix_entered",
            )
            if data.get(key) is not None
        }
        for source_key, target_key in (
            ("elo", "elo"),
            ("peak_elo", "peak_elo"),
            ("elo_history", "elo_history"),
            ("method", "elo_method"),
            ("k_factor", "elo_k_factor"),
            ("source", "elo_source"),
        ):
            if elo.get(source_key) is not None:
                selected[target_key] = elo[source_key]

        label = selected.get("name") or doc.id
        source_id = add_evidence("drivers", doc.id, label)
        elo_source_id = None
        if elo_doc_id:
            elo_source_id = add_evidence("driver_elo", elo_doc_id, f"{label} ELO history")
        return {
            "source_id": source_id,
            "elo_source_id": elo_source_id,
            "driver": selected,
        }

    def lookup_driver(driver: str) -> str:
        """Retrieve stored driver profile and ELO metrics.

        Args:
            driver: Driver's full name, three-letter code, or Firestore document ID.
        """
        mark_tool("lookup_driver")
        result = driver_payload(driver)
        if result is None:
            return _json({"found": False, "message": f"No driver record matched '{driver}'."})
        return _json({"found": True, **result})

    def compare_drivers(driver_a: str, driver_b: str, season: int = 0) -> str:
        """Compare two drivers using their stored profiles, ELO records, and optional season standings.

        Args:
            driver_a: First driver's full name, code, or document ID.
            driver_b: Second driver's full name, code, or document ID.
            season: Optional championship season, such as 2025. Use 0 when no season is specified.
        """
        mark_tool("compare_drivers")
        first = driver_payload(driver_a)
        second = driver_payload(driver_b)

        if first is None or second is None:
            missing = []
            if first is None:
                missing.append(driver_a)
            if second is None:
                missing.append(driver_b)
            return _json({
                "found": False,
                "message": "Could not find driver record(s): " + ", ".join(missing),
            })

        result = {"found": True, "driver_a": first, "driver_b": second}

        if int(season or 0) > 0:
            records = []
            for doc in db.collection("driver_standings").where("year", "==", int(season)).stream():
                row = doc.to_dict() or {}
                row["id"] = doc.id
                records.append(row)

            def match_standing(profile):
                driver = profile["driver"]
                targets = {
                    _normalize(driver.get("name")),
                    _normalize(driver.get("code")),
                    _normalize(driver.get("driver_id")),
                }
                for row in records:
                    ids = {
                        _normalize(row.get("driver_id")),
                        _normalize(row.get("driverId")),
                        _normalize(row.get("name")),
                        _normalize(row.get("Name")),
                        _normalize(row.get("id", "").removeprefix(f"{season}_")),
                    }
                    if targets.intersection(ids):
                        label = row.get("name") or row.get("Name") or driver.get("name")
                        row_source = add_evidence("driver_standings", row["id"], f"{season} {label} standings")
                        return {"source_id": row_source, "standing": row}
                return None

            result["season"] = int(season)
            result["season_performance"] = {
                "driver_a": match_standing(first),
                "driver_b": match_standing(second),
            }

        return _json(result)

    def get_driver_standings(season: int) -> str:
        """Get the official stored driver championship standings for a season.

        Args:
            season: Championship year, for example 2025 or 2026.
        """
        mark_tool("get_driver_standings")
        return standings_payload("driver_standings", int(season), "driver")

    def get_constructor_standings(season: int) -> str:
        """Get the stored constructor/team championship standings for a season.

        Args:
            season: Championship year, for example 2025 or 2026.
        """
        mark_tool("get_constructor_standings")
        return standings_payload("constructor_standings", int(season), "constructor")

    def standings_payload(collection_name: str, season: int, category: str) -> str:
        records = []
        try:
            docs = db.collection(collection_name).where("year", "==", int(season)).stream()
            for doc in docs:
                row = doc.to_dict() or {}
                row["id"] = doc.id
                records.append(row)
        except Exception as exc:
            return _json({"found": False, "message": f"Could not load {season} standings: {exc}"})

        if category == "driver":
            records.sort(key=lambda item: (
                _as_int(item.get("position"), 9999),
                -_as_float(item.get("points")),
            ))
            id_field = "driver_id"
        else:
            records.sort(key=lambda item: (
                _as_int(item.get("position"), 9999),
                -_as_float(item.get("points")),
            ))
            id_field = "constructor_id"

        result = []
        for row in records[:30]:
            label = row.get("name") or row.get("Name") or row.get(id_field) or row["id"]
            source_id = add_evidence(collection_name, row["id"], f"{season} {label}")
            result.append({"source_id": source_id, **row})

        return _json({
            "found": bool(result),
            "season": season,
            "category": category,
            "records": result,
            "message": None if result else f"No {season} {category} standings are indexed in Firestore.",
        })

    def get_race_schedule(season: int) -> str:
        """Get the stored Formula 1 race calendar for a season.

        Args:
            season: Calendar year, for example 2026.
        """
        mark_tool("get_race_schedule")
        races = []
        try:
            docs = db.collection("schedule").where("year", "==", int(season)).stream()
            for doc in docs:
                race = doc.to_dict() or {}
                race["id"] = doc.id
                races.append(race)
        except Exception as exc:
            return _json({"found": False, "message": f"Could not load the {season} schedule: {exc}"})

        races.sort(key=lambda item: (
            _as_int(item.get("round"), 9999),
            str(item.get("grand_prix") or item.get("race_name") or ""),
        ))
        sourced_races = []
        for race in races:
            label = race.get("grand_prix") or race.get("race_name") or race["id"]
            source_id = add_evidence("schedule", race["id"], f"{season} {label}")
            sourced_races.append({"source_id": source_id, **race})
        return _json({
            "found": bool(sourced_races),
            "season": season,
            "races": sourced_races,
        })

    def get_circuit_details(circuit: str) -> str:
        """Retrieve a circuit profile by circuit name, ID, or location.

        Args:
            circuit: Circuit name, Firestore document ID, or location.
        """
        mark_tool("get_circuit_details")
        doc = find_document("circuits", circuit)
        if doc is None:
            return _json({"found": False, "message": f"No circuit record matched '{circuit}'."})
        data = doc.to_dict() or {}
        label = data.get("name") or doc.id
        source_id = add_evidence("circuits", doc.id, label)
        return _json({"found": True, "source_id": source_id, "circuit": data})

    def get_team_details(team: str) -> str:
        """Retrieve a team or constructor profile by name or document ID.

        Args:
            team: Team name or Firestore document ID.
        """
        mark_tool("get_team_details")
        doc = find_document("teams", team)
        if doc is None:
            return _json({"found": False, "message": f"No team record matched '{team}'."})
        data = doc.to_dict() or {}
        label = data.get("name") or doc.id
        source_id = add_evidence("teams", doc.id, label)
        return _json({"found": True, "source_id": source_id, "team": data})

    def search_f1_knowledge(query: str, limit: int = default_limit) -> str:
        """Search the indexed F1 knowledge base for historical context, race results, articles, and related records.

        Args:
            query: A focused Formula 1 question or search phrase.
            limit: Number of matching records per indexed collection, from 1 to 4.
        """
        mark_tool("search_f1_knowledge")
        query = str(query or "").strip()
        if not query:
            return _json({"found": False, "message": "Search query cannot be empty."})

        try:
            from ai.retreiver import search_everything
            rows_by_collection = search_everything(query, max(1, min(int(limit), 4)))
        except Exception as exc:
            return _json({"found": False, "message": f"Knowledge search is unavailable: {exc}"})

        matches = []
        for collection_name, rows in rows_by_collection.items():
            for row in rows:
                metadata = row.get("metadata") or {}
                label = (
                    metadata.get("name")
                    or metadata.get("title")
                    or metadata.get("grand_prix")
                    or metadata.get("race_name")
                    or metadata.get("driver_name")
                    or row.get("collection")
                )
                source_id = add_evidence(
                    collection_name,
                    str(row.get("id") or metadata.get("id") or label),
                    str(label),
                )
                matches.append({
                    "source_id": source_id,
                    "collection": collection_name,
                    "label": str(label),
                    "document": row.get("document", ""),
                    "distance": row.get("distance"),
                })

        return _json({
            "found": bool(matches),
            "query": query,
            "records": matches[:24],
        })

    functions = [
        lookup_driver,
        compare_drivers,
        get_driver_standings,
        get_constructor_standings,
        get_race_schedule,
        get_circuit_details,
        get_team_details,
        search_f1_knowledge,
    ]

    state = {
        "sources": evidence,
        "tools_used": tools_used,
    }
    return functions, state


def _as_float(value, default=0.0):
    try:
        result = float(value)
        return result if result == result else default
    except (TypeError, ValueError):
        return default


def _as_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default
