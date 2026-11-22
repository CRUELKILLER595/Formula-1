"""Deprecated legacy database runner — intentionally disabled.

The former implementation depended on a local service-account JSON file,
called the news updater using an invalid function/module pattern, and used
Firestore Collection.add() for news, which generates a new document ID on
repeated runs. It also bundled unrelated hand-maintained Elo updates.

Use the focused scripts under `updates/` instead. This guard exists so an old
`python update_database.py` command cannot unexpectedly mutate Firestore.
"""


def main() -> int:
    print("The legacy update_database.py runner is disabled to prevent unsafe or duplicate writes.")
    print("Use these focused commands from the backend directory:")
    print("  python updates/update_news.py")
    print("  python updates/update_standings.py --start-year 2020 --end-year 2021")
    print("The standings command is read-only by default; add --apply only after reviewing its preview.")
    print("No Firestore documents were changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
