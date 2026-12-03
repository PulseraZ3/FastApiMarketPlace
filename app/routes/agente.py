import asyncio
import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from google.adk.runners import InMemoryRunner

from app.core.agenteConfig import root_agent


router = APIRouter()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ejecutor = InMemoryRunner(agent=root_agent)

# Evita ejecutar varias consultas simultáneamente.
limite_consultas = asyncio.Semaphore(1)


class Pregunta(BaseModel):
    texto: str = Field(
        min_length=1,
        max_length=2000
    )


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
            detail="Escribe una pregunta."
        )

    # Evitar solicitudes simultáneas.
    async with limite_consultas:

        try:
            eventos = await asyncio.wait_for(
                ejecutor.run_debug(texto, quiet=True),
                timeout=90
            )

            texto_respuesta = ""
            datos_grafico = None

            for evento in eventos:

                # Capturar resultados de las herramientas.
                for resultado in evento.get_function_responses():

                    if resultado.name == "crear_grafico":
                        datos_grafico = resultado.response

                # Capturar respuesta final.
                if evento.is_final_response() and evento.content:

                    if evento.content.parts:
                        texto_respuesta = (
                            evento.content.parts[0].text or ""
                        )

            if not texto_respuesta and datos_grafico is None:
                raise HTTPException(
                    status_code=502,
                    detail="El asistente no generó una respuesta."
                )

            return {
                "respuesta": texto_respuesta,
                "grafico": datos_grafico
            }

        except asyncio.TimeoutError:

            logger.warning("Tiempo de espera agotado en Gemini.")

            raise HTTPException(
                status_code=504,
                detail="El asistente tardó demasiado. Inténtalo nuevamente."
            )

        except HTTPException:
            raise

        except Exception as error:

            mensaje = str(error)

            logger.error(
                "Error al consultar Gemini: %s",
                mensaje
            )

            if "429" in mensaje or "RESOURCE_EXHAUSTED" in mensaje:

                raise HTTPException(
                    status_code=429,
                    detail="Se alcanzó el límite de uso de Gemini. Espera unos segundos antes de volver a consultar."
                )

            raise HTTPException(
                status_code=500,
                detail="Ocurrió un error al procesar tu consulta."
            )