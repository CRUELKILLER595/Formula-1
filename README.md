# 🏎️ TrackSide — Formula 1 Analytics Platform

**Explore Formula 1. Analyse performance. Understand the numbers.**

TrackSide is a full-stack Formula 1 analytics platform designed to make motorsport statistics, historical performance, race data and technical insights accessible through an interactive dashboard.

The platform combines historical Formula 1 data, statistical analysis, driver and constructor comparisons, Elo-based performance ratings, and an AI-powered assistant to provide a comprehensive F1 analytics experience.

---

## ✨ Key Features

### 1. Driver Analytics
- Explore detailed Formula 1 driver profiles.
- Analyse career statistics and championship achievements.
- View historical performance and season records.
- Track Elo ratings and peak Elo performance.
- Explore driver statistics across different teams and seasons.

### 2. Constructor Analytics
- Explore Formula 1 constructor profiles.
- Analyse championship achievements and historical performance.
- Compare teams across different seasons.
- Explore constructor statistics and race records.

### 3. Driver Comparison
- Compare two Formula 1 drivers across multiple metrics.
- Analyse career achievements and performance statistics.
- Compare historical and season-specific performance.
- Evaluate Elo ratings and performance trends.

### 4. Championship Standings
- Explore Drivers' Championship standings.
- Explore Constructors' Championship standings.
- Track championship points and positions.
- Access historical season information.

### 5. Race Schedule
- Explore Formula 1 race calendars.
- View Grand Prix dates and circuit information.
- Follow the current racing season.

### 6. Circuits and Race Data
- Explore Formula 1 circuits.
- Access historical race information.
- Analyse race and circuit statistics.

### 7. F1 News
- Access Formula 1 news and updates.
- Stay informed about developments in the sport.

### 8. TrackSide AI Assistant
TrackSide includes an AI-powered assistant designed for both Formula 1 enthusiasts and data-focused users.

It supports two major modes:

**General F1 Knowledge**
- Formula 1 regulations and terminology.
- Aerodynamics and car engineering.
- Race strategies and tyre management.
- Motorsport history and technical explanations.

**TrackSide Data Intelligence**
- Driver statistics and Elo ratings.
- Driver and constructor comparisons.
- Championship standings and historical records.
- Schedule and race-related information.
- Retrieval of information from TrackSide's connected data sources.

The assistant uses a configurable AI provider fallback system, allowing multiple supported AI providers to be configured.

---

## 📊 Elo Rating System

TrackSide incorporates an Elo-based performance rating system to analyse driver performance.

Elo ratings provide a numerical representation of relative performance based on competitive results.

The platform includes:
- Current Elo ratings.
- Peak Elo ratings.
- Historical Elo information.
- Driver performance comparisons.

These ratings are analytical indicators and should not be interpreted as official FIA championship statistics.

---

## 🛠️ Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React.js, Vite |
| Styling | Tailwind CSS, CSS |
| Backend | Python, Flask |
| Database | Firebase Firestore |
| Data Processing | Pandas |
| F1 Data | FastF1 and configured historical F1 data sources |
| AI Integration | Gemini, OpenAI, Groq, OpenRouter, Cloudflare |
| Knowledge Retrieval | ChromaDB |
| Deployment | Vercel, Render |
| Containerization | Docker, Docker Compose |
| Automation | GitHub Actions |

---

## 🏗️ System Architecture

TrackSide follows a frontend-backend architecture.

```text
                  USER
                    |
                    v
          React + Vite Frontend
                    |
                    v
              Flask REST API
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
     Firestore   ChromaDB    AI Providers
        |           |           |
        v           v           v
    F1 Statistics  Knowledge   AI Responses
        |
        v
   Historical F1 Data
        |
        v
  Data Update Pipeline
        |
        v
    GitHub Actions
```

### Frontend
The React frontend provides interactive dashboards, analytics pages, charts, comparisons and the user interface for TrackSide AI.

### Backend
The Flask backend handles API requests, data retrieval, statistical processing, AI integration and communication with Firestore.

### Database
Firebase Firestore stores the platform's structured Formula 1 information.

### AI and Knowledge Retrieval
The AI layer combines configurable language models with TrackSide's data retrieval and knowledge search capabilities.

---

## 📁 Project Structure

```text
Formula-1/
│
├── .github/
│   └── workflows/
│       └── weekly-trackside-refresh.yml
│
├── backend/
│   ├── ai/
│   ├── api/
│   ├── services/
│   ├── updates/
│   ├── tests/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
│
├── frontend/
│   ├── public/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   └── assets/
│   ├── package.json
│   ├── vite.config.js
│   └── Dockerfile
│
├── scripts/
│
├── compose.yaml
├── render.yaml
├── render-free.yaml
├── .env.docker.example
├── .env.voice.example
├── .gitignore
└── README.md
```

*The structure above describes the major project areas; individual files may change as the platform evolves.*

---

## ⚙️ Installation and Setup

### Prerequisites

Install the following before setting up TrackSide:

- Git
- Python (compatible with the backend dependencies)
- Node.js 22 or compatible version
- npm
- Docker Desktop
- Firebase project with Firestore enabled

### 1. Clone the repository

```bash
git clone https://github.com/CRUELKILLER595/Formula-1.git

cd Formula-1
```

### 2. Configure environment variables

Create your local environment configuration using the supplied example:

**Windows PowerShell**

```powershell
Copy-Item .env.docker.example .env.docker
```

Configure the required Firebase credentials, database settings, API endpoints and AI provider credentials.

Never commit actual API keys, Firebase service-account credentials or private environment files.

### 3. Run using Docker

TrackSide uses Docker Compose to run the frontend and backend.

Build and start the services:

```bash
docker compose --env-file .env.docker up -d --build
```

Check running services:

```bash
docker compose --env-file .env.docker ps
```

View logs:

```bash
docker compose --env-file .env.docker logs -f
```

Stop the services:

```bash
docker compose --env-file .env.docker down
```

The root-level `compose.yaml` is the primary Docker configuration.

---

## 🚀 Deployment

TrackSide uses separate frontend and backend deployments.

| Service | Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Database | Firebase Firestore |
| Source Code | GitHub |

### Frontend Deployment — Vercel

1. Connect the GitHub repository to Vercel.
2. Select `frontend` as the Root Directory.
3. Configure the build command:

```bash
npm run build
```

4. Set the output directory to:

```text
dist
```

5. Configure `VITE_API_BASE_URL` with the deployed backend URL.
6. Deploy the application.

### Backend Deployment — Render

1. Connect the GitHub repository to Render.
2. Configure the backend using the repository's `render.yaml` Blueprint.
3. Configure the required environment variables and Firebase credentials.
4. Deploy the backend service.
5. Verify the API health endpoint.

---

## 🔄 Automated F1 Data Updates

TrackSide includes an automated data-update pipeline using GitHub Actions.

The workflow is defined in:

```text
.github/workflows/weekly-trackside-refresh.yml
```

The scheduled pipeline supports updates to relevant Formula 1 data, including:

- Driver information.
- Constructor information.
- Circuit information.
- Championship standings.
- Race schedules.
- Race results.
- Optional news and knowledge-index updates.

The workflow also supports manual execution through GitHub Actions.

### Required GitHub Secrets

Configure the required credentials in:

**GitHub → Repository → Settings → Secrets and variables → Actions**

The Firebase service-account configuration must be supplied using the secret expected by the workflow.

Optional secrets, such as the news API key, depend on the enabled update stages.

---

## 🔐 Security

TrackSide follows these basic security practices:

- API keys are stored in environment variables.
- Firebase service-account credentials must remain private.
- Sensitive configuration files are excluded from Git.
- The `.env.*.example` files provide configuration templates.
- Backend APIs are responsible for accessing protected data.
- AI data retrieval is designed around existing TrackSide data tools.

Never upload private credentials, database exports containing sensitive information, or actual environment files to a public repository.

---

## 🎯 Project Goals

TrackSide aims to combine motorsport analytics, historical statistics and AI-powered exploration into one platform.

The long-term vision includes:

- More comprehensive historical Formula 1 datasets.
- Improved driver and constructor performance analytics.
- More advanced statistical comparisons.
- Better AI-powered motorsport research.
- More reliable automated data pipelines.
- Improved data visualisation and user experience.

---

## 👨‍💻 Author

**Bhavya Moolchandani**

Computer Science and Engineering Student | Developer | Motorsport & F1 Enthusiast

GitHub: [@CRUELKILLER595](https://github.com/CRUELKILLER595)

Project Repository: [Formula-1 / TrackSide](https://github.com/CRUELKILLER595/Formula-1)

---

## 📜 License

A license has not yet been specified for this repository. Please check the repository's licensing terms before reusing or distributing the project.

---

**TrackSide — Bringing Formula 1 Data Closer to Every Fan.** 🏁
