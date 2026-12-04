import os
import math
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google.adk.agents import Agent


BASE_DIR = Path(__file__).resolve().parents[2]
CARPETA_DATOS = BASE_DIR / "data" / "raw"

load_dotenv(BASE_DIR / ".env")

modelo = os.getenv("MODELO", "gemini-flash-lite-latest")

COLUMNAS_PUBLICACIONES = [
    "id",
    "title",
    "price",
    "status",
    "category_id",
]




def limpiar_nan(valor):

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

    ruta = CARPETA_DATOS / nombre

    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe el archivo: {ruta}"
        )

    return pd.read_csv(ruta)


def numero(serie: pd.Series) -> pd.Series:

    return pd.to_numeric(serie, errors="coerce")


def limitar(valor, minimo=1, maximo=10):

    return max(minimo, min(int(valor), maximo))


def resumir_publicaciones(publicaciones):

    columnas = [
        columna
        for columna in COLUMNAS_PUBLICACIONES
        if columna in publicaciones.columns
    ]

    return limpiar_nan(
        publicaciones[columnas].to_dict(orient="records")
    )



def buscar_publicaciones(
    termino: str,
    limite: int = 5
) -> dict:
    """
    Busca publicaciones por título o descripción.
    Devuelve máximo 10 resultados.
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

    limite = limitar(limite)
    cantidad = len(coincidencias)

    return {
        "total": cantidad,
        "mostrados": min(cantidad, limite),
        "publicaciones": resumir_publicaciones(
            coincidencias.head(limite)
        )
    }


def filtrar_publicaciones(
    precio_minimo: float = None,
    precio_maximo: float = None,
    categoria: str = None,
    condicion: str = None,
    estado: str = None,
    limite: int = 5
) -> dict:
    """
    Filtra publicaciones por precio, categoría,
    condición y estado. Devuelve máximo 10 resultados.
    """

    publicaciones = leer_csv("listings.csv")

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
        categorias = leer_csv("categories.csv")

        coincidencias = categorias[
            categorias["name"].str.contains(
                categoria,
                case=False,
                na=False,
                regex=False
            )
        ]

        ids = coincidencias["id"].tolist()

        publicaciones = publicaciones[
            publicaciones["category_id"].isin(ids)
        ]

    cantidad = len(publicaciones)
    limite = limitar(limite)

    return {
        "total": cantidad,
        "mostrados": min(cantidad, limite),
        "publicaciones": resumir_publicaciones(
            publicaciones.head(limite)
        )
    }


def detalle_publicacion(id_publicacion: str) -> dict:
    """
    Obtiene los detalles de una publicación por su ID.
    """

    publicaciones = leer_csv("listings.csv")
    categorias = leer_csv("categories.csv")
    perfiles = leer_csv("profiles.csv")

    resultado = publicaciones[
        publicaciones["id"].astype(str) == str(id_publicacion)
    ]

    if resultado.empty:
        return {"error": "No se encontró la publicación"}

    publicacion = resultado.iloc[0]

    categoria = categorias[
        categorias["id"] == publicacion["category_id"]
    ]

    vendedor = perfiles[
        perfiles["id"] == publicacion["user_id"]
    ]

    descripcion = str(
        publicacion.get("description") or ""
    )[:400]

    return limpiar_nan({
        "id": publicacion["id"],
        "titulo": publicacion["title"],
        "descripcion": descripcion,
        "precio": publicacion["price"],
        "estado": publicacion["status"],
        "condicion": publicacion.get("condition"),
        "categoria": (
            categoria.iloc[0]["name"]
            if not categoria.empty
            else "Sin categoría"
        ),
        "vendedor": (
            vendedor.iloc[0]["username"]
            if not vendedor.empty
            else "Desconocido"
        )
    })



def buscar_usuario(
    username: str,
    limite: int = 5
) -> dict:
    """
    Busca usuarios por nombre de usuario.
    Devuelve máximo 10 resultados.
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

    cantidad = len(encontrados)
    limite = limitar(limite)

    columnas = [
        columna
        for columna in ["id", "username"]
        if columna in perfiles.columns
    ]

    return {
        "total": cantidad,
        "mostrados": min(cantidad, limite),
        "usuarios": limpiar_nan(
            encontrados.head(limite)[columnas].to_dict(
                orient="records"
            )
        )
    }


def publicaciones_por_usuario(
    user_id: str,
    limite: int = 5
) -> dict:
    """
    Busca las publicaciones de un usuario por su ID.
    Devuelve máximo 10 resultados.
    """

    perfiles = leer_csv("profiles.csv")
    publicaciones = leer_csv("listings.csv")

    usuario = perfiles[
        perfiles["id"].astype(str) == str(user_id)
    ]

    if usuario.empty:
        return {"error": "No se encontró el usuario"}

    resultado = publicaciones[
        publicaciones["user_id"].astype(str) == str(user_id)
    ]

    cantidad = len(resultado)
    limite = limitar(limite)

    return {
        "usuario": usuario.iloc[0]["username"],
        "total": cantidad,
        "mostrados": min(cantidad, limite),
        "publicaciones": resumir_publicaciones(
            resultado.head(limite)
        )
    }




def estadisticas_categorias() -> dict:
    """
    Calcula la cantidad de publicaciones por categoría.
    """

    publicaciones = leer_csv("listings.csv")
    categorias = leer_csv("categories.csv")

    conteo = publicaciones.groupby("category_id").size()

    resultado = categorias[["id", "name"]].copy()

    resultado["cantidad"] = (
        resultado["id"]
        .map(conteo)
        .fillna(0)
        .astype(int)
    )

    resultado = resultado.sort_values(
        "cantidad",
        ascending=False
    )

    return limpiar_nan({
        "total_publicaciones": int(len(publicaciones)),
        "categorias": resultado.rename(
            columns={"name": "categoria"}
        ).drop(columns=["id"]).to_dict(orient="records")
    })


def analizar_precios() -> dict:
    """
    Calcula estadísticas generales de precios.
    """

    publicaciones = leer_csv("listings.csv")

    precios = numero(
        publicaciones["price"]
    ).dropna()

    if precios.empty:
        return {"error": "No hay precios válidos"}

    return {
        "cantidad": int(len(precios)),
        "promedio": round(float(precios.mean()), 2),
        "minimo": round(float(precios.min()), 2),
        "maximo": round(float(precios.max()), 2),
        "mediana": round(float(precios.median()), 2)
    }


def analizar_resenas() -> dict:
    """
    Calcula calificaciones y devuelve los cinco
    vendedores mejor calificados.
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
            cantidad=("rating_numerico", "count")
        )
    )

    resultado = perfiles[["id", "username"]].copy()

    resultado["promedio"] = (
        resultado["id"]
        .map(agrupado["promedio"])
        .round(2)
    )

    resultado["resenas"] = (
        resultado["id"]
        .map(agrupado["cantidad"])
        .fillna(0)
        .astype(int)
    )

    resultado = resultado[
        resultado["resenas"] > 0
    ]

    resultado = resultado.sort_values(
        "promedio",
        ascending=False
    )

    return limpiar_nan({
        "total_vendedores_evaluados": len(resultado),
        "mejores_vendedores": resultado.head(5).to_dict(
            orient="records"
        )
    })




def crear_grafico(
    titulo: str,
    tipo: str,
    etiquetas: list[str],
    valores: list[float]
) -> dict:
    """
    Prepara los datos para gráficos bar, line o pie.
    """

    if tipo not in ["bar", "line", "pie"]:
        return {"error": "Tipo de gráfico no válido"}

    if len(etiquetas) != len(valores):
        return {"error": "Etiquetas y valores no coinciden"}

    try:
        valores = [float(valor) for valor in valores]
    except (TypeError, ValueError):
        return {"error": "Los valores deben ser numéricos"}

    if not all(math.isfinite(v) for v in valores):
        return {"error": "Los valores deben ser finitos"}

    return {
        "titulo": titulo,
        "tipo": tipo,
        "etiquetas": etiquetas,
        "valores": valores
    }



INSTRUCCION = """
Eres el asistente de Unymarket, un marketplace.

Responde en español, con claridad y brevedad.

Reglas:
- Consulta las herramientas antes de responder sobre datos.
- Nunca inventes información.
- Los precios están expresados en soles (S/).
- Verifica el estado antes de afirmar que una publicación está disponible.
- Diferencia los ID de publicaciones y usuarios.
- Las búsquedas devuelven un máximo de 10 resultados.
- Si hay más coincidencias, informa el total disponible.
- Para gráficos, consulta primero los datos y luego utiliza crear_grafico.
- Para publicaciones por categoría, utiliza tipo="pie".
- No afirmes que modificaste publicaciones.

Utiliza solamente las herramientas disponibles.
"""


root_agent = Agent(
    model=modelo,
    name="unymarket_agent",
    description="Asistente de consultas y estadísticas de Unymarket.",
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
        crear_grafico
    ]
)