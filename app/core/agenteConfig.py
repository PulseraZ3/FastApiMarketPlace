import os 
from pathlib import Path
from datetime import datetime, timedelta

import pandas as pd
from dotenv import load_dotenv
from google.adk.agents import Agent

load_dotenv(Path(__file__).parent / ".env")
proveedor = os.getenv("PROVEEDOR", "gemini")  # gemini, openai u ollama
clave_openai = os.getenv("OPEN_API_KEY")
clave_ollama = os.getenv("OLLAMA_API_KEY")

if proveedor == "openai":
    from google.adk.models.lite_llm import LiteLlm

    modelo = LiteLlm(model="openai/gpt-5.6-luna", api_key=clave_openai)
elif proveedor == "ollama":
    from google.adk.models.lite_llm import LiteLlm

    # Ollama usa un formato compatible con OpenAI,
    # por eso el modelo empieza con "openai/"
    modelo = LiteLlm(
        model="openai/gemma4:31b",
        api_base="https://ollama.com/v1",  # dirección de la nube de Ollama
        api_key=clave_ollama,
    )
else:
    # Gemini lee la clave GEMINI_API_KEY que cargó load_dotenv
    modelo = "gemini-flash-lite-latest"

# Carpeta donde están los archivos CSV (junto a este archivo)
carpeta = Path(__file__).parent / "datos"


