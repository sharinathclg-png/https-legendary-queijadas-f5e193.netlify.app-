from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
import os, json, re
from dotenv import load_dotenv
from supabase import create_client, Client
import httpx

load_dotenv()

app = FastAPI(title="NutriScan AI API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

supabase: Client = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

security = HTTPBearer()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"


async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        user = supabase.auth.get_user(credentials.credentials)
        return user.user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired token")


# ── AUTH ─────────────────────────────────────────────────────────────────────

class SignUpRequest(BaseModel):
    email: EmailStr
    password: str
    name: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

@app.post("/auth/signup")
async def signup(body: SignUpRequest):
    try:
        res = supabase.auth.sign_up({
            "email": body.email,
            "password": body.password,
            "options": {"data": {"name": body.name}},
        })
        return {"message": "Account created! Check your email to confirm.", "user": res.user}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/auth/login")
async def login(body: LoginRequest):
    try:
        res = supabase.auth.sign_in_with_password({"email": body.email, "password": body.password})
        return {
            "access_token": res.session.access_token,
            "user": {
                "id": res.user.id,
                "email": res.user.email,
                "name": res.user.user_metadata.get("name", ""),
            },
        }
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid email or password")


# ── FOOD LOG ─────────────────────────────────────────────────────────────────

class Macros(BaseModel):
    calories: float
    protein: float
    carbs: float
    fat: float
    sugar: float
    salt: float

class FoodLogEntry(BaseModel):
    name: str
    macros: Macros

@app.get("/food-log")
async def get_food_log(user=Depends(get_current_user)):
    res = supabase.table("food_logs").select("*").eq("user_id", user.id).order("created_at", desc=True).execute()
    return res.data

@app.post("/food-log", status_code=201)
async def add_food_log(entry: FoodLogEntry, user=Depends(get_current_user)):
    row = {
        "user_id": user.id,
        "name": entry.name,
        "calories": entry.macros.calories,
        "protein": entry.macros.protein,
        "carbs": entry.macros.carbs,
        "fat": entry.macros.fat,
        "sugar": entry.macros.sugar,
        "salt": entry.macros.salt,
        "logged_at": datetime.utcnow().isoformat(),
    }
    res = supabase.table("food_logs").insert(row).execute()
    return res.data[0]

@app.delete("/food-log/{entry_id}", status_code=204)
async def delete_food_log(entry_id: str, user=Depends(get_current_user)):
    supabase.table("food_logs").delete().eq("id", entry_id).eq("user_id", user.id).execute()
    return None


# ── CHAT HISTORY ─────────────────────────────────────────────────────────────

class ChatMessageIn(BaseModel):
    role: str
    text: str

@app.get("/chat-history")
async def get_chat_history(user=Depends(get_current_user)):
    res = supabase.table("chat_history").select("*").eq("user_id", user.id).order("created_at", desc=True).execute()
    return res.data

@app.post("/chat-history", status_code=201)
async def save_chat_message(msg: ChatMessageIn, user=Depends(get_current_user)):
    res = supabase.table("chat_history").insert({"user_id": user.id, "role": msg.role, "text": msg.text}).execute()
    return res.data[0]

@app.delete("/chat-history")
async def clear_chat_history(user=Depends(get_current_user)):
    supabase.table("chat_history").delete().eq("user_id", user.id).execute()
    return {"message": "Chat history cleared"}


# ── AI PROXY ─────────────────────────────────────────────────────────────────

class AnalyseImageRequest(BaseModel):
    image_base64: str
    mime_type: str

class ChatRequest(BaseModel):
    messages: List[dict]
    user_message: str

@app.post("/ai/analyse")
async def analyse_label(body: AnalyseImageRequest, user=Depends(get_current_user)):
    prompt = """
    You are an expert nutritionist and Ayurvedic practitioner AI. Analyse this food ingredient list/label.
    Return ONLY a valid JSON object (no markdown, no backticks) with this exact structure:
    {
      "score": "A"|"B"|"C"|"D",
      "verdict": "YES"|"NO"|"SOMETIMES",
      "reason": "2-sentence explanation referencing WHO/ICMR guidelines.",
      "pros": ["reason1","reason2"],
      "cons": ["reason1","reason2"],
      "ayurvedicPerspective": "2-sentence Ayurvedic perspective.",
      "harmfulIngredients": ["ingredient1"],
      "ingredientsBreakdown": [
        {"name":"...","status":"safe"|"harmful"|"neutral","description":"..."}
      ],
      "estimatedMacrosPerServing": {
        "calories":0,"protein":0,"carbs":0,"fat":0,"sugar":0,"salt":0
      }
    }
    """
    payload = {
        "contents": [{
            "parts": [
                {"text": prompt},
                {"inlineData": {"mimeType": body.mime_type, "data": body.image_base64}},
            ]
        }]
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{GEMINI_URL}?key={GEMINI_API_KEY}", json=payload)
    data = r.json()
    if "error" in data:
        raise HTTPException(status_code=502, detail=data["error"]["message"])
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    text = re.sub(r"```json|```", "", text).strip()
    return json.loads(text)

@app.post("/ai/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user)):
    contents = body.messages + [{"role": "user", "parts": [{"text": body.user_message}]}]
    payload = {
        "systemInstruction": {
            "parts": [{"text": "You are NutriScan AI, expert in modern nutrition (WHO/ICMR) and Ayurveda."}]
        },
        "contents": contents,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(f"{GEMINI_URL}?key={GEMINI_API_KEY}", json=payload)
    data = r.json()
    if "error" in data:
        raise HTTPException(status_code=502, detail=data["error"]["message"])
    return {"reply": data["candidates"][0]["content"]["parts"][0]["text"]}

@app.get("/")
def root():
    return {"status": "NutriScan API is running 🌿"}
