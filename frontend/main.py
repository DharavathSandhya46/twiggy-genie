from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Twiggy Genie",
    description="AI-Powered Food Ordering Platform",
    version="1.0.0"
)

# Allow frontend to connect with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie!",
        "project": "AI Food Ordering Agent",
        "status": "Running"
    }

@app.get("/health")
def health():
    return {
        "status": "healthy"
    }