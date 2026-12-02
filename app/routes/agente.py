from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel
from google.adk.runners import InMemoryRunner

from app.core.agenteConfig import root_agent

router = APIRouter()

ejecutor = InMemoryRunner(agent=root_agent)


class Pregunta(BaseModel):
    texto: str


@router.get("/v1")
def mostrar_pagina():
    return FileResponse(
        "static/index.html",
        headers={"Cache-Control": "no-store"}
    )

@router.get("/healthz")
def health_check():
    return {"status": "ok"}

@router.post("/v1/chat")
async def chat(pregunta: Pregunta):
    eventos = await ejecutor.run_debug(pregunta.texto, quiet=True)

    texto_respuesta = ""
    datos_grafico = None

    for evento in eventos:
        for resultado in evento.get_function_responses():
            if resultado.name == "crear_grafico":
                datos_grafico = resultado.response

        if evento.is_final_response() and evento.content:
            texto_respuesta = evento.content.parts[0].text

    return {
        "respuesta": texto_respuesta,
        "grafico": datos_grafico
    }