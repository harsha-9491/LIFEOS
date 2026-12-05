from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import Base, engine
from .routers import router

app = FastAPI(title="LIFEOS API", version="1.0.0", description="Personal AI Life Operating System API")
origins = [x.strip() for x in settings.frontend_origins.split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
app.include_router(router)

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)

@app.get("/")
def root():
    return {"name": "LIFEOS API", "status": "online", "docs": "/docs"}

@app.get("/health")
def health():
    return {"status": "healthy"}
