import asyncio
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from google.adk.apps import App
from google.adk.runners import InMemoryRunner
from google.genai import types

from app.core.agenteConfig import root_agent


router = APIRouter()

APP_NAME = "unymarket"
USER_ID = "usuario_web"

app = App(
    name=APP_NAME,
    root_agent=root_agent
)

ejecutor = InMemoryRunner(app=app)

# Evita demasiadas consultas simultáneas.
limite_consultas = asyncio.Semaphore(2)


class Pregunta(BaseModel):
    texto: str = Field(min_length=1, max_length=1500)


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

    texto = pregunta.texto.strip()

    if not texto:
        raise HTTPException(
            status_code=400,
            detail="La pregunta no puede estar vacía."
        )

    async with limite_consultas:

        session_id = str(uuid.uuid4())

        # Creamos una sesión exclusiva para esta consulta.
        await ejecutor.session_service.create_session(
            app_name=APP_NAME,
            user_id=USER_ID,
            session_id=session_id
        )

        texto_respuesta = ""
        datos_grafico = None

        try:
            mensaje = types.Content(
                role="user",
                parts=[
                    types.Part.from_text(text=texto)
                ]
            )

            async for evento in ejecutor.run_async(
                user_id=USER_ID,
                session_id=session_id,
                new_message=mensaje
            ):

                # Capturamos los datos generados por las herramientas.
                for resultado in evento.get_function_responses() or []:

                    if resultado.name == "crear_grafico":
                        datos_grafico = resultado.response

                # Capturamos la respuesta final.
                if evento.is_final_response() and evento.content:

                    partes = evento.content.parts or []

                    texto_respuesta = "".join(
                        parte.text
                        for parte in partes
                        if parte.text
                    )

            return {
                "respuesta": texto_respuesta,
                "grafico": datos_grafico
            }

        finally:
            # Eliminamos el historial de esta consulta.
            await ejecutor.session_service.delete_session(
                app_name=APP_NAME,
                user_id=USER_ID,
                session_id=session_id
            )