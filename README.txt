# NutriScan Backend — Setup in 3 Steps

## STEP 1 — Fill in your keys in the .env file

Open `.env` and replace the placeholder values:

- SUPABASE_URL → from supabase.com → your project → Settings → API → Project URL
- SUPABASE_SERVICE_ROLE_KEY → same page → service_role key (secret)
- GEMINI_API_KEY → from aistudio.google.com/app/apikey

---

## STEP 2 — Set up Supabase database

1. Go to supabase.com → your project → SQL Editor → New Query
2. Copy everything from `supabase_schema.sql` and paste it → click RUN
3. Done ✅

---

## STEP 3 — Deploy to Railway (free)

1. Upload this folder to a new GitHub repo
2. Go to railway.app → New Project → Deploy from GitHub → select your repo
3. Go to Variables tab → add the same 3 keys from your .env
4. Railway will give you a live URL like: https://nutriscan-backend.up.railway.app
5. Copy that URL → paste it into your frontend .env as VITE_API_URL

---

## Run locally (optional, for testing)

```
python -m venv venv
source venv/bin/activate      (Windows: venv\Scripts\activate)
pip install -r requirements.txt
uvicorn main:app --reload
```

Then open: http://localhost:8000/docs  ← all your API routes are here

---

## Your API routes

POST   /auth/signup       → create account
POST   /auth/login        → login, returns token
GET    /food-log          → get food log
POST   /food-log          → add food entry
DELETE /food-log/{id}     → delete entry
GET    /chat-history      → get chat messages
POST   /chat-history      → save message
DELETE /chat-history      → clear all messages
POST   /ai/analyse        → analyse food label image
POST   /ai/chat           → chat with AI
