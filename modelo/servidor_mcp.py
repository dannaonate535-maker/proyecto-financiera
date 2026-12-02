"""Servidor MCP de CrediGo, integrado en la API del modelo."""
import os
import secrets
from typing import Annotated, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


SUPABASE_URL = os.environ.get(
    "SUPABASE_URL",
    "https://xstipjtqglzbqqtksoft.supabase.co",
)
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "")

TABLA = "prestamos"
COLUMNAS = (
    "id,person_age,person_income,person_home_ownership,"
    "person_emp_length,loan_intent,loan_grade,loan_amnt,loan_int_rate,"
    "loan_status,loan_percent_income,cb_person_default_on_file,"
    "cb_person_cred_hist_length"
)
COLUMNA_TEXTO = "loan_intent"
COLUMNA_NUMERO = "person_income"

URL_MODELO = os.environ.get("URL_MODELO") or (
    f"http://127.0.0.1:{os.environ.get('PORT', '8000')}"
)

mcp = MCPServer(
    name="credigo",
    instructions=(
        "CrediGo usa datos históricos del Credit Risk Dataset para explorar solicitudes "
        "de préstamo y estimar el riesgo de impago. Usa buscar_solicitudes para filtrar "
        "el historial y estimar_riesgo para evaluar una solicitud nueva. No inventes "
        "cifras: obtén los resultados de las herramientas."
    ),
)


def _comprobar_configuracion() -> None:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise ToolError(
            "Falta la configuración publica de Supabase. En Render establece "
            "SUPABASE_URL y SUPABASE_KEY sin usar una clave secreta."
        )


def _clave_secreta(clave: str) -> bool:
    if clave.startswith("sb_secret_"):
        return True
    if clave.startswith("eyJ"):
        import base64
        import json

        try:
            cuerpo = clave.split(".")[1]
            datos = json.loads(
                base64.urlsafe_b64decode(cuerpo + "=" * (-len(cuerpo) % 4))
            )
            return datos.get("role") == "service_role"
        except Exception:
            return False
    return False


if _clave_secreta(SUPABASE_KEY):
    raise RuntimeError(
        "SUPABASE_KEY es una clave SECRETA. El MCP solo puede usar la clave "
        "publicable. Cámbiala en el panel de Supabase y en Render."
    )


def _numero(valor: float) -> str:
    return str(int(valor)) if float(valor).is_integer() else str(valor)


def _leer_supabase(filtros: list[tuple[str, str]]) -> httpx.Response:
    cabeceras = {"apikey": SUPABASE_KEY, "Prefer": "count=exact"}
    try:
        respuesta = httpx.get(
            f"{SUPABASE_URL}/rest/v1/{TABLA}",
            params=filtros,
            headers=cabeceras,
            timeout=20,
        )
    except httpx.HTTPError as error:
        raise ToolError(
            f"No he podido conectar con Supabase ({error}). Prueba otra vez en un momento."
        )
    if respuesta.status_code not in (200, 206):
        raise ToolError(
            f"Supabase ha dado un error {respuesta.status_code}: "
            f"{respuesta.text[:300]}"
        )
    return respuesta


@mcp.tool()
def buscar_solicitudes(
    motivo: Annotated[
        str | None,
        Field(
            description=(
                "Motivo del préstamo a buscar. Ejemplos reales: VENTURE, PERSONAL, "
                "EDUCATION, MEDICAL, HOMEIMPROVEMENT o DEBTCONSOLIDATION."
            )
        ),
    ] = None,
    estado: Annotated[
        Literal[0, 1] | None,
        Field(
            description=(
                "Estado histórico: 0 significa pagado sin impago y 1 significa impago."
            )
        ),
    ] = None,
    ingreso_minimo: Annotated[
        float | None,
        Field(description="Ingreso anual mínimo del solicitante, en euros/dólares.")
    ] = None,
    ingreso_maximo: Annotated[
        float | None,
        Field(description="Ingreso anual máximo del solicitante, en euros/dólares.")
    ] = None,
    orden: Annotated[
        Literal["de_menor_a_mayor", "de_mayor_a_menor"],
        Field(description="Ordena las solicitudes por ingresos anuales."),
    ] = "de_menor_a_mayor",
    limite: Annotated[
        int,
        Field(description="Número máximo de solicitudes a devolver.", ge=1, le=20),
    ] = 10,
) -> dict:
    """Busca solicitudes históricas en el dataset público de CrediGo.

    Devuelve cuántas solicitudes cumplen los filtros y las primeras filas con
    los campos necesarios para estimar_riesgo, además del estado histórico.
    """
    _comprobar_configuracion()
    filtros = [
        ("select", COLUMNAS),
        (
            "order",
            f"{COLUMNA_NUMERO}.{'asc' if orden == 'de_menor_a_mayor' else 'desc'}",
        ),
        ("limit", str(limite)),
    ]
    if motivo:
        filtros.append((COLUMNA_TEXTO, f"ilike.*{motivo.upper()}*"))
    if estado is not None:
        filtros.append(("loan_status", f"eq.{estado}"))
    if ingreso_minimo is not None:
        filtros.append((COLUMNA_NUMERO, f"gte.{_numero(ingreso_minimo)}"))
    if ingreso_maximo is not None:
        filtros.append((COLUMNA_NUMERO, f"lte.{_numero(ingreso_maximo)}"))

    respuesta = _leer_supabase(filtros)
    filas = respuesta.json()
    total = int(
        respuesta.headers.get("content-range", "*/0").split("/")[-1]
    )
    resultado = {"encontradas": total, "mostradas": len(filas), "filas": filas}
    if total == 0:
        resultado["aviso"] = (
            "Ninguna solicitud cumple estos filtros. Prueba con menos criterios "
            "o sin el motivo, el estado o el rango de ingresos."
        )
    return resultado


@mcp.tool()
def estimar_riesgo(
    person_age: Annotated[
        int,
        Field(description="Edad del solicitante en años.", ge=18, le=100),
    ],
    person_income: Annotated[
        float,
        Field(description="Ingreso anual del solicitante.", ge=0),
    ],
    person_home_ownership: Annotated[
        str,
        Field(description="Vivienda: RENT, OWN, MORTGAGE o OTHER."),
    ],
    person_emp_length: Annotated[
        float,
        Field(description="Años que lleva trabajando.", ge=0, le=60),
    ],
    loan_intent: Annotated[
        str,
        Field(
            description=(
                "Motivo: VENTURE, PERSONAL, EDUCATION, MEDICAL, "
                "HOMEIMPROVEMENT o DEBTCONSOLIDATION."
            )
        ),
    ],
    loan_grade: Annotated[
        str,
        Field(description="Calificación inicial de riesgo: A, B, C, D, E, F o G."),
    ],
    loan_amnt: Annotated[
        float,
        Field(description="Importe solicitado en euros/dólares.", ge=500, le=100000),
    ],
    loan_int_rate: Annotated[
        float,
        Field(description="Tasa de interés estimada en porcentaje.", ge=1.0, le=40.0),
    ],
    cb_person_default_on_file: Annotated[
        str,
        Field(description="Historial previo de impago: Y si sí, N si no."),
    ],
    cb_person_cred_hist_length: Annotated[
        int,
        Field(description="Años de historial crediticio.", ge=0, le=50),
    ],
    loan_percent_income: Annotated[
        float | None,
        Field(
            description=(
                "Proporción entre el importe y el ingreso anual. "
                "Si se omite, el modelo la calcula."
            ),
            ge=0.0,
            le=1.0,
        ),
    ] = None,
) -> dict:
    """Estima si una solicitud nueva podría terminar en impago.

    Usa el modelo HistGradientBoostingClassifier publicado por CrediGo y devuelve
    la clase prevista, la probabilidad de impago, el nivel de riesgo y una
    recomendación. Es una estimación histórica, no una aprobación bancaria real.
    """
    entrada = {
        "person_age": person_age,
        "person_income": person_income,
        "person_home_ownership": person_home_ownership,
        "person_emp_length": person_emp_length,
        "loan_intent": loan_intent,
        "loan_grade": loan_grade,
        "loan_amnt": loan_amnt,
        "loan_int_rate": loan_int_rate,
        "loan_percent_income": loan_percent_income,
        "cb_person_default_on_file": cb_person_default_on_file,
        "cb_person_cred_hist_length": cb_person_cred_hist_length,
    }
    try:
        respuesta = httpx.post(
            f"{URL_MODELO}/predict",
            json=entrada,
            timeout=90,
        )
    except httpx.HTTPError:
        raise ToolError(
            "La API del modelo no responde. Si está en Render gratis, puede "
            "estar despertando: prueba otra vez en un minuto."
        )
    if respuesta.status_code == 422:
        raise ToolError(
            f"El modelo no acepta estos datos: {respuesta.json().get('detail')}"
        )
    if respuesta.status_code != 200:
        raise ToolError(
            f"La API del modelo ha dado un error {respuesta.status_code}. "
            "Prueba otra vez en un momento."
        )
    return {
        "entrada": entrada,
        "prediccion": respuesta.json(),
        "aviso": (
            "Estimación basada en datos históricos. No sustituye una decisión "
            "bancaria ni una evaluación crediticia real."
        ),
    }


def error_de_token(cabecera: str | None) -> str | None:
    token = os.environ.get("MCP_TOKEN", "")
    if not token:
        return "El servidor no tiene token: falta la variable de entorno MCP_TOKEN."
    if not cabecera:
        return "Falta el token. Manda la cabecera  Authorization: Bearer <tu token>."
    if not secrets.compare_digest(cabecera.encode(), f"Bearer {token}".encode()):
        return "El token no es correcto. Revisa la cabecera Authorization en la configuración de tu asistente."
    return None


class PideToken(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path.startswith("/mcp"):
            error = error_de_token(request.headers.get("authorization"))
            if error:
                return JSONResponse(status_code=401, content={"error": error})
        return await call_next(request)


app_mcp = mcp.streamable_http_app(
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
        allowed_hosts=[
            "localhost:*",
            "127.0.0.1:*",
            os.environ.get("RENDER_EXTERNAL_HOSTNAME", "localhost"),
        ],
    ),
)
app_mcp.add_middleware(PideToken)
