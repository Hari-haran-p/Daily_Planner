# AI-Powered Multi-Agent Weekly Planner

## Prerequisites
- Python 3.12
- Node.js 18+
- PostgreSQL (running locally)

---

## 1. Database Setup

Create the database in PostgreSQL:
```sql
CREATE DATABASE daily_planner;
```

---

## 2. Backend

```bash
cd backend

# Create virtual environment
python3.12 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Open .env and set:
#   DATABASE_URL = postgresql+asyncpg://your_user:your_password@localhost:5432/daily_planner
#   SYNC_DATABASE_URL = postgresql://your_user:your_password@localhost:5432/daily_planner
#   GOOGLE_API_KEY = your Gemini API key (from https://aistudio.google.com)

# Run server (tables are auto-created on first start)
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

---

## 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

App: http://localhost:5173

---

## Environment Variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | Async PostgreSQL URL (`postgresql+asyncpg://...`) |
| `SYNC_DATABASE_URL` | Sync URL for Alembic migrations (`postgresql://...`) |
| `SECRET_KEY` | JWT signing secret — change this in production |
| `GOOGLE_API_KEY` | Gemini API key from Google AI Studio |
| `FAISS_INDEX_DIR` | Directory for FAISS vector index files (default: `./faiss_indexes`) |
| `UPLOADS_DIR` | Directory for PDF uploads (default: `./uploads`) |

---

## AI Agents

| Agent | Trigger | Purpose |
|---|---|---|
| Coordinator | All events | Routes tasks to correct agents |
| Schedule Optimizer | `new_week`, `pdf_uploaded` | Rebalances weekly study schedule |
| Performance Analyzer | `exam_logged`, `scheduled_daily` | Tracks efficiency and weak subjects |
| Curriculum Agent | `pdf_uploaded` | Parses syllabi, tracks topic coverage |
| Weather & Leave | `weather_alert` | Detects disruptions, proposes reschedules |
| Exam Generator | `new_week` | Creates adaptive practice tests |
| Performance Predictor | `new_week`, `exam_logged` | Predicts pass probabilities per subject |
| Adaptive Learning | `new_week`, `scheduled_daily` | Detects burnout, finds optimal study hours |
| Study Strategy | `new_week`, `exam_logged` | Recommends Pomodoro / Deep Work / Spaced Repetition |

All recommendations require **Human-in-the-Loop approval** before being applied.

---

## HITL Workflow

1. AI agents run → recommendations saved to DB with `status = pending`
2. WebSocket pushes notification to the browser
3. Recommendation card shows: **Reason**, **Expected Impact**, **Confidence Score**
4. User clicks **Approve / Reject / Modify**
5. Feedback stored — agents learn from rejections over time
