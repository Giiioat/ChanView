from fastapi import FastAPI
from app.api.router import api_router

app = FastAPI(title="ChanView API", description="A-share market data and Chan analysis API", version="0.1.0")
app.include_router(api_router, prefix="/api")

@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "chanview-api"}
