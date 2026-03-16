from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.chatbot import router as chatbot_router

app = FastAPI()

# 🌍 Autoriser les domaines front (Vercel + environnements locaux)
origins = [
    "https://recommendation-livre.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 🚀 Route de test racine
@app.get("/")
def read_root():
    return {"message": "API BookBot en ligne 🧠"}

# 📚 Routes principales
app.include_router(chatbot_router, prefix="/chatbot")
