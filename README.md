# StockSense AI – Smart Retail Demand & Inventory Intelligence

Phase 3 Build: Retail Data Upload, Data Quality Auditing, and Cleaning Engine.

## Tech Stack

- **Frontend:** React.js, Vite, JavaScript, Tailwind CSS, React Router, Axios, Recharts, Lucide React, Framer Motion
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, PyJWT, pwdlib (Argon2id), Pandas, NumPy, OpenPyXL, xlrd, Uvicorn
- **Database:** MySQL (`stocksense_ai`)

## Database Setup (MySQL)

1. Ensure MySQL 8.0+ is running locally on port `3306`.
2. Configure `backend/.env` from `backend/.env.example` with your MySQL credentials, `JWT_SECRET_KEY`, `UPLOAD_STORAGE_DIR`, and `MAX_UPLOAD_SIZE_MB`.
3. Provision the `stocksense_ai` database and tables (`users`, `businesses`, `products`, `customers`, `sales`, `sale_items`, `inventory`, `upload_history`, `raw_transactions`, `cleaned_transactions`) using either:
   - Python initializer:
     ```powershell
     cd backend
     .\.venv\Scripts\python.exe -m app.db.init_db
     ```
   - Or raw SQL schema: [backend/sql/schema.sql](backend/sql/schema.sql)

## Running the Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API Health: `http://localhost:8000/api/v1/health`
- Interactive Docs (Swagger UI): `http://localhost:8000/docs`

## Running the Frontend (React + Vite)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

- Frontend App: `http://localhost:5173`
