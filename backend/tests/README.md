# Backend tests

Run from `backend/` after installing development dependencies:

```powershell
pip install -r requirements-dev.txt
python -m pytest -q
```

The included ELO tests are pure unit tests and do not contact Firebase, Jolpica,
ChromaDB, Gemini, or external services.
