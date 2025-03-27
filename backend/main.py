from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.chatbot import router as chatbot_router

app = FastAPI()

# ✅ Ajoute cette configuration CORS :
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ➕ Route test (facultative)
@app.get("/")
def read_root():
    return {"message": "API OK ✅"}

# Inclusion des routes
app.include_router(chatbot_router, prefix="/chatbot")
