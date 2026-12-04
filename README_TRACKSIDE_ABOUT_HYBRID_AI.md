# TrackSide: Beginner About page + hybrid AI + model failover

This is a **targeted overlay patch** for the working TrackSide repository at `C:\F1`. It does not contain a replacement project or database. It adds the beginner-facing About page and updates the AI provider layer while preserving the existing `/api/ai/chat` contract and TrackSide read-only tools.

## What changes

### 1. About page (`/about`)

- Adds **About** to the main navigation and registers the `/about` route.
- Explains what Formula 1 is, the Drivers' and Constructors' Championships, a normal Grand Prix weekend, points, tyres, flags, common race terms and getting started as a viewer.
- Includes a 2026 rules note so older explainers about DRS are not mistaken for the current system.
- Links to the r/F1India Beginner Wiki, official Formula 1 beginner guides, tyre and flag explainers, StatsF1 and official results.
- Uses TrackSide theme variables and responsive layouts; it does not add a new frontend dependency.

### 2. Hybrid assistant

The assistant now has two modes rather than behaving like a database-only chatbot:

- **General F1 mode:** answer explanatory questions about rules, cars, aerodynamics, history, racing strategy and terminology using the model's general knowledge.
- **TrackSide data mode:** retrieve exact stored driver profiles, ELO/peak ELO/history, comparisons, season standings, schedules, circuit/team records and indexed F1 knowledge through the existing read-only Firestore/Chroma tools.

For ELO and other platform-specific metrics, the backend checks that a TrackSide tool was actually invoked. A provider that answers with unverified numbers without retrieving data is rejected and the next configured provider is tried. If the data tools themselves are unavailable, general F1 questions can still be answered, but the model is instructed not to invent TrackSide-specific values.

The existing driver-summary endpoint also uses the same provider fallback chain. Responses add provider metadata (`provider`, `model`, `fallback_used`, and `providers_tried`) without removing existing fields. The Assistant UI displays the model used and marks a fallback response.

### 3. Optional provider failover

Provider order defaults to:

1. Gemini
2. OpenAI
3. Anthropic Claude
4. xAI Grok
5. Hugging Face Inference Providers

Only providers with a configured API key are attempted. The defaults in the environment example are starting model IDs and can be overridden per provider. Each provider uses its own official API endpoint; OpenAI-compatible tool calling is used for OpenAI, xAI and Hugging Face, while Anthropic and Gemini use their native tool-call formats. Only the eight existing TrackSide read-only functions are exposed—no write/delete or arbitrary-code tools are added.

**Important:** adding the code does not activate all vendors automatically. You need an API key and model access for every fallback you want enabled. Each vendor may require billing or have rate limits. Keep keys in `.env.docker` or your private backend `.env`; never commit them or paste them into source files.

Provider key pages:

- OpenAI: https://platform.openai.com/api-keys
- Anthropic: https://console.anthropic.com/settings/keys
- xAI: https://console.x.ai/
- Hugging Face: https://huggingface.co/settings/tokens

## Apply on Windows

1. Back up/commit your current `C:\F1` repository.
2. Extract this ZIP into `C:\F1`, preserving folders and allowing the listed patch files to overwrite their matching counterparts.
3. Open your existing `C:\F1\.env.docker` and append the optional provider entries below. **Do not replace your existing `.env.docker`**, because it already contains your working Gemini key and Google ADC path.
4. Rebuild the containers from `C:\F1`:

```cmd
docker compose --env-file .env.docker config
docker compose --env-file .env.docker up -d --build
```

The About page is included in the frontend image, so both frontend and backend rebuild together. No Firestore migration, re-ingestion, or database write is required.

### Optional `.env.docker` entries

Keep your working `GEMINI_API_KEY`. Make sure its model stays on the model that you verified works (`gemini-3.5-flash-lite`). Add only the fallback keys you have:

```dotenv
GEMINI_MODEL=gemini-3.5-flash-lite
AI_PROVIDER_ORDER=gemini,openai,anthropic,xai,huggingface

OPENAI_API_KEY=
OPENAI_MODEL=gpt-5.5

ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-sonnet-5-5

XAI_API_KEY=
XAI_MODEL=grok-4.7

HF_TOKEN=
HF_MODEL=openai/gpt-oss-120b:fastest
```

Do not add an API key line with quotes unless the key itself includes quotes. Leave unused provider keys blank. The Compose file passes these values to the backend container.

### Change provider priority

For example, to try OpenAI before Gemini:

```dotenv
AI_PROVIDER_ORDER=openai,gemini,anthropic,xai,huggingface
```

The chain still skips providers whose API keys are empty.

## Verify

From the repository root:

```cmd
docker compose --env-file .env.docker exec backend python -c "import os; print('Gemini:', bool(os.getenv('GEMINI_API_KEY'))); print('OpenAI:', bool(os.getenv('OPENAI_API_KEY'))); print('Claude:', bool(os.getenv('ANTHROPIC_API_KEY'))); print('Grok:', bool(os.getenv('XAI_API_KEY'))); print('Hugging Face:', bool(os.getenv('HF_TOKEN'))); print('Order:', os.getenv('AI_PROVIDER_ORDER'))"
```

Run the provider tests in your local Python environment (the same `env` virtual environment used for TrackSide):

```cmd
env\Scripts\python.exe -m pytest backend\tests\test_ai_provider_chain.py
env\Scripts\python.exe -m compileall -q backend\ai backend\api
```

Test these three prompt types in TrackSide:

- General knowledge: `Explain undercut vs overcut in Formula 1.`
- TrackSide retrieval: `What is Max Verstappen's ELO rating?`
- Mixed mode: `Compare Verstappen and Norris using TrackSide ELO, then explain how ELO differs from championship points.`

The Assistant response header shows which provider/model answered. A `FALLBACK` label means an earlier configured provider failed or did not perform a required TrackSide lookup.

## Files included

- `frontend/src/App.jsx`
- `frontend/src/components/NavBar.jsx`
- `frontend/src/pages/About.jsx` and `About.css`
- `frontend/src/pages/Assistant.jsx` and `Assistant.css`
- `backend/ai/agent.py`, `prompts.py`, `llm.py`, and new `providers.py`
- `backend/api/ai.py`
- `backend/tests/test_ai_provider_chain.py`
- `backend/.env.example`, `.env.docker.example`, `compose.yaml`

No secret values are included in this archive.
