
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes import auth
from app.routes import listings
from app.routes import agente


app = FastAPI(title="Unymarket")


origins = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)
app.include_router(listings.router)
app.include_router(agente.router)


@app.get("/")
def inicio():
    return {"mensaje": "Marketplace funcionando"}
