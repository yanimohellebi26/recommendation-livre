from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routes.chatbot import router as chatbot_router
from services.gpt import provider_status

app = FastAPI(title="BookBot API")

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

@app.get("/")
def read_root():
    return {"message": "BookBot API is online"}


@app.get("/health")
def health():
    """Liveness probe; also used by the frontend to wake the server up."""
    return {"status": "ok", "providers": provider_status()}


app.include_router(chatbot_router, prefix="/chatbot")
