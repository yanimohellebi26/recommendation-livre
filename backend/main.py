from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from routes.chatbot import router as chatbot_router
from services.gpt import active_models, provider_status
from services.rate_limit import trusted_ip_header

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
def health(request: Request):
    """Liveness probe; also used by the frontend to wake the server up."""
    header = trusted_ip_header()
    return {
        "status": "ok",
        "providers": provider_status(),
        "models": active_models(),
        # What identifies callers for the rate limit, so it can be checked on the real host.
        "client_ip_from": header if header and request.headers.get(header) else "socket",
    }


app.include_router(chatbot_router, prefix="/chatbot")
