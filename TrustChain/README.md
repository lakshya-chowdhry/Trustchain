# TrustChain AI

Self-auditing SME credit underwriting engine: probabilistic extraction is isolated from deterministic policy, confidence, SHA-256 audit chaining, and Bayesian source-weight updates.

## Quick start

### Backend
```bash
cd backend
python3 -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite proxy forwards `/api` to `http://localhost:8000`.

### Verify
```bash
python3 -m pytest backend/tests/test_pipeline.py
cd frontend && npm run build
```
