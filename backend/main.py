from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.chatbot import router as chatbot_router

app = FastAPI()

# 🌍 Autoriser les domaines front (Vercel + localhost)
origins = [
    "https://recommendation-livre.vercel.app",
    "http://localhost:5173"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,        # ✅ autorise uniquement ces domaines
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
