import os
import math
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google.adk.agents import Agent


# ============================================================
# CONFIGURACIÓN
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]
CARPETA_DATOS = BASE_DIR / "data" / "raw"

load_dotenv(BASE_DIR / ".env")

modelo = os.getenv("MODELO", "gemini-flash-lite-latest")


# ============================================================
# FUNCIONES AUXILIARES
# ============================================================

def limpiar_nan(valor):
    """
    Convierte valores NaN e infinitos en None para evitar
    problemas al serializar los resultados a JSON.
    """

    if isinstance(valor, dict):
        return {
            clave: limpiar_nan(dato)
            for clave, dato in valor.items()
        }

    if isinstance(valor, (list, tuple)):
        return [
            limpiar_nan(dato)
            for dato in valor
        ]

    if valor is None:
        return None

    if isinstance(valor, np.generic):
        valor = valor.item()

    if isinstance(valor, float) and not math.isfinite(valor):
        return None

    return valor


def leer_csv(nombre):
    """
    Lee un archivo CSV desde la carpeta de datos.
    """

    ruta = CARPETA_DATOS / nombre

    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe el archivo: {ruta}"
        )

    df = pd.read_csv(ruta)

    # Reemplazar valores NaN por None
    df = df.astype(object).where(pd.notna(df), None)

    return df


def numero(serie: pd.Series) -> pd.Series:
    """
    Convierte una columna a valores numéricos.
    Los valores inválidos se convierten en NaN.
    """

    return pd.to_numeric(serie, errors="coerce")


# ============================================================
# HERRAMIENTAS DE PUBLICACIONES
# ============================================================

def buscar_publicaciones(termino: str) -> dict:
    """
    Busca publicaciones por título o descripción.

    Ejemplo:
    buscar_publicaciones("laptop")
    """

    publicaciones = leer_csv("listings.csv")

    coincidencias = publicaciones[
        publicaciones["title"].str.contains(
            termino,
            case=False,
            na=False,
            regex=False
        )
        |
        publicaciones["description"].str.contains(
            termino,
            case=False,
            na=False,
            regex=False
        )
    ]

    return limpiar_nan({
        "cantidad": len(coincidencias),
        "publicaciones": coincidencias.to_dict(
            orient="records"
        ),
    })


def filtrar_publicaciones(
    precio_minimo: float = None,
    precio_maximo: float = None,
    categoria: str = None,
    condicion: str = None,
    estado: str = None,
) -> dict:
    """
    Filtra publicaciones por precio, categoría,
    condición o estado.

    Todos los filtros son opcionales.

    Ejemplos:
    precio_minimo=100
    precio_maximo=500
    categoria="Tecnología"
    condicion="usado"
    estado="active"
    """

    publicaciones = leer_csv("listings.csv")
    categorias = leer_csv("categories.csv")

    publicaciones["precio_numerico"] = numero(
        publicaciones["price"]
    )

    if precio_minimo is not None:
        publicaciones = publicaciones[
            publicaciones["precio_numerico"] >= precio_minimo
        ]

    if precio_maximo is not None:
        publicaciones = publicaciones[
            publicaciones["precio_numerico"] <= precio_maximo
        ]

    if condicion:
        publicaciones = publicaciones[
            publicaciones["condition"].str.contains(
                condicion,
                case=False,
                na=False,
                regex=False
            )
        ]

    if estado:
        publicaciones = publicaciones[
            publicaciones["status"].str.contains(
                estado,
                case=False,
                na=False,
                regex=False
            )
        ]

    if categoria:
        coincidencias = categorias[
            categorias["name"].str.contains(
                categoria,
                case=False,
                na=False,
                regex=False
            )
        ]

        ids_categoria = coincidencias["id"].tolist()

        publicaciones = publicaciones[
            publicaciones["category_id"].isin(ids_categoria)
        ]

    publicaciones = publicaciones.drop(
        columns=["precio_numerico"]
    )

    return limpiar_nan({
        "cantidad": len(publicaciones),
        "publicaciones": publicaciones.to_dict(
            orient="records"
        ),
    })


def detalle_publicacion(id_publicacion: str) -> dict:
    """
    Obtiene el detalle de una publicación mediante su ID.
    """

    publicaciones = leer_csv("listings.csv")
    categorias = leer_csv("categories.csv")
    perfiles = leer_csv("profiles.csv")

    resultado = publicaciones[
        publicaciones["id"] == id_publicacion
    ]

    if resultado.empty:
        return {
            "error": "No se encontró la publicación"
        }

    publicacion = resultado.iloc[0].to_dict()

    categoria = categorias[
        categorias["id"] == publicacion["category_id"]
    ]

    vendedor = perfiles[
        perfiles["id"] == publicacion["user_id"]
    ]

    publicacion["categoria"] = (
        categoria.iloc[0]["name"]
        if not categoria.empty
        else "Sin categoría"
    )

    publicacion["vendedor"] = (
        vendedor.iloc[0]["username"]
        if not vendedor.empty
        else "Desconocido"
    )

    return limpiar_nan({
        "publicacion": publicacion
    })


# ============================================================
# HERRAMIENTAS DE USUARIOS
# ============================================================

def buscar_usuario(username: str) -> dict:
    """
    Busca usuarios por su nombre de usuario.

    Ejemplo:
    buscar_usuario("leonardo")
    """

    perfiles = leer_csv("profiles.csv")

    encontrados = perfiles[
        perfiles["username"].str.contains(
            username,
            case=False,
            na=False,
            regex=False
        )
    ]

    return limpiar_nan({
        "cantidad": len(encontrados),
        "usuarios": encontrados.to_dict(
            orient="records"
        ),
    })


def publicaciones_por_usuario(user_id: str) -> dict:
    """
    Obtiene las publicaciones de un usuario mediante su ID.
    """

    perfiles = leer_csv("profiles.csv")
    publicaciones = leer_csv("listings.csv")

    usuario = perfiles[
        perfiles["id"] == user_id
    ]

    if usuario.empty:
        return {
            "error": "No se encontró el usuario"
        }

    resultado = publicaciones[
        publicaciones["user_id"] == user_id
    ]

    return limpiar_nan({
        "usuario": usuario.iloc[0]["username"],
        "cantidad": len(resultado),
        "publicaciones": resultado.to_dict(
            orient="records"
        ),
    })


# ============================================================
# HERRAMIENTAS DE ESTADÍSTICAS
# ============================================================

def estadisticas_categorias() -> dict:
    """
    Calcula la cantidad de publicaciones por categoría.
    """

    publicaciones = leer_csv("listings.csv")
    categorias = leer_csv("categories.csv")

    conteo = publicaciones.groupby("category_id").size()

    resultado = categorias.copy()

    resultado["cantidad_publicaciones"] = (
        resultado["id"]
        .map(conteo)
        .fillna(0)
        .astype(int)
    )

    resultado = resultado.sort_values(
        "cantidad_publicaciones",
        ascending=False
    )

    return limpiar_nan({
        "categorias": resultado.to_dict(
            orient="records"
        )
    })


def analizar_precios() -> dict:
    """
    Calcula estadísticas generales de los precios
    de las publicaciones.
    """

    publicaciones = leer_csv("listings.csv")

    precios = numero(
        publicaciones["price"]
    ).dropna()

    if precios.empty:
        return {
            "error": "No hay precios válidos para analizar"
        }

    return {
        "cantidad": int(len(precios)),
        "precio_promedio": round(
            float(precios.mean()), 2
        ),
        "precio_minimo": round(
            float(precios.min()), 2
        ),
        "precio_maximo": round(
            float(precios.max()), 2
        ),
        "mediana": round(
            float(precios.median()), 2
        ),
    }


def analizar_resenas() -> dict:
    """
    Calcula la calificación promedio y la cantidad
    de reseñas recibidas por cada usuario.
    """

    perfiles = leer_csv("profiles.csv")
    resenas = leer_csv("reviews.csv")

    resenas["rating_numerico"] = numero(
        resenas["rating"]
    )

    agrupado = (
        resenas.groupby("reviewed_user_id")
        .agg(
            promedio=("rating_numerico", "mean"),
            cantidad=("rating_numerico", "count"),
        )
    )

    resultado = perfiles.copy()

    resultado["promedio_calificacion"] = (
        resultado["id"]
        .map(agrupado["promedio"])
        .round(2)
    )

    resultado["cantidad_resenas"] = (
        resultado["id"]
        .map(agrupado["cantidad"])
        .fillna(0)
        .astype(int)
    )

    resultado = resultado.sort_values(
        "promedio_calificacion",
        ascending=False,
        na_position="last",
    )

    return limpiar_nan({
        "vendedores": resultado.to_dict(
            orient="records"
        )
    })


# ============================================================
# HERRAMIENTA PARA CREAR GRÁFICOS
# ============================================================

def crear_grafico(
    titulo: str,
    tipo: str,
    etiquetas: list[str],
    valores: list[float],
) -> dict:
    """
    Prepara los datos necesarios para generar un gráfico.

    Tipos permitidos:
    - bar: barras
    - line: líneas
    - pie: circular o torta
    """

    if tipo not in ["bar", "line", "pie"]:
        return {
            "error": "Tipo de gráfico no válido"
        }

    if len(etiquetas) != len(valores):
        return {
            "error": "Las etiquetas y valores deben coincidir"
        }

    try:
        valores = [
            float(valor)
            for valor in valores
        ]

    except (TypeError, ValueError):
        return {
            "error": "Los valores del gráfico deben ser numéricos"
        }

    if not all(
        math.isfinite(valor)
        for valor in valores
    ):
        return {
            "error": "Los valores del gráfico deben ser finitos"
        }

    return limpiar_nan({
        "titulo": titulo,
        "tipo": tipo,
        "etiquetas": etiquetas,
        "valores": valores,
    })


# ============================================================
# INSTRUCCIONES DEL AGENTE
# ============================================================

INSTRUCCION = """
Eres el asistente de Unymarket, un marketplace.

Responde siempre en español, de forma clara y breve.

REGLAS:
- Consulta las herramientas antes de responder sobre datos.
- Nunca inventes información.
- Los precios están expresados en soles (S/).
- Comprueba el status antes de afirmar que un producto está disponible.
- Diferencia los ID de publicaciones y usuarios.

HERRAMIENTAS:

Publicaciones:
- buscar_publicaciones
- filtrar_publicaciones
- detalle_publicacion

Usuarios:
- buscar_usuario
- publicaciones_por_usuario

Estadísticas:
- estadisticas_categorias
- analizar_precios
- analizar_resenas

Gráficos:
- Primero consulta los datos y después utiliza crear_grafico.
- Para graficar publicaciones por categoría, utiliza siempre
  tipo="pie", con los nombres de las categorías como etiquetas
  y la cantidad de publicaciones como valores.
- No inventes datos para los gráficos.

No realices operaciones que las herramientas no permitan.
No afirmes haber modificado publicaciones.
"""


# ============================================================
# AGENTE PRINCIPAL
# ============================================================

root_agent = Agent(
    model=modelo,
    name="unymarket_agent",
    description="Agente de consulta y análisis de datos de Unymarket.",
    instruction=INSTRUCCION,
    tools=[
        buscar_publicaciones,
        filtrar_publicaciones,
        detalle_publicacion,
        buscar_usuario,
        publicaciones_por_usuario,
        estadisticas_categorias,
        analizar_precios,
        analizar_resenas,
        crear_grafico,
    ],
)