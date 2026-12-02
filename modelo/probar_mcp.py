"""Prueba el servidor MCP de CrediGo sin asistente."""
import asyncio
import json
import os
import sys

import httpx
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

URL = os.environ.get("MCP_URL", "http://localhost:8000/mcp")
TOKEN = os.environ.get("MCP_TOKEN", "")

PRUEBAS = [
    (
        "buscar_solicitudes",
        {"orden": "de_menor_a_mayor", "limite": 1},
    ),
    (
        "estimar_riesgo",
        {
            "person_age": 28,
            "person_income": 40000,
            "person_home_ownership": "OWN",
            "person_emp_length": 5,
            "loan_intent": "VENTURE",
            "loan_grade": "B",
            "loan_amnt": 8000,
            "loan_int_rate": 11.5,
            "loan_percent_income": 0.2,
            "cb_person_default_on_file": "N",
            "cb_person_cred_hist_length": 3,
        },
    ),
]

CAMPOS_PREDICTIVOS = (
    "person_age",
    "person_income",
    "person_home_ownership",
    "person_emp_length",
    "loan_intent",
    "loan_grade",
    "loan_amnt",
    "loan_int_rate",
    "loan_percent_income",
    "cb_person_default_on_file",
    "cb_person_cred_hist_length",
)


def comprobar_respuesta() -> None:
    try:
        respuesta = httpx.post(
            URL,
            json={},
            headers={"Authorization": f"Bearer {TOKEN}"},
            timeout=120,
        )
    except httpx.HTTPError as error:
        sys.exit(
            f"No responde {URL} ({error}). ¿Está arrancada la API?"
        )
    if respuesta.status_code == 401:
        sys.exit(f"401: {respuesta.json().get('error')}")
    if respuesta.status_code == 421:
        sys.exit("421: el nombre del servidor no está permitido.")
    if respuesta.status_code == 404:
        sys.exit("404: no hay nada en /mcp.")


async def main() -> None:
    if not TOKEN:
        sys.exit("Falta MCP_TOKEN en esta terminal.")
    comprobar_respuesta()

    fallos = 0
    http = httpx.AsyncClient(
        headers={"Authorization": f"Bearer {TOKEN}"},
        timeout=120,
    )
    async with Client(streamable_http_client(URL, http_client=http)) as cliente:
        herramientas = (await cliente.list_tools()).tools
        print(f"Conectado a {URL}. Herramientas: {[h.name for h in herramientas]}\n")
        for h in herramientas:
            primera_linea = (
                (h.description or "").strip().splitlines() or ["(sin descripción)"]
            )[0]
            print(f"- {h.name}: {primera_linea}")
            for nombre, campo in h.input_schema.get("properties", {}).items():
                print(
                    f"    {nombre}: "
                    f"{campo.get('description', '(sin descripción)')}"
                )

        for herramienta, argumentos in PRUEBAS:
            print(
                f"\n>>> {herramienta}("
                f"{json.dumps(argumentos, ensure_ascii=False)})"
            )
            resultado = await cliente.call_tool(herramienta, argumentos)
            texto = resultado.content[0].text if resultado.content else ""
            if resultado.is_error:
                fallos += 1
                print("[ERROR]", texto)
            else:
                print("[ok]", texto[:1500])
                if herramienta == "buscar_solicitudes":
                    try:
                        filas = json.loads(texto).get("filas", [])
                    except json.JSONDecodeError as error:
                        fallos += 1
                        print("[ERROR] La respuesta de buscar_solicitudes no es JSON:", error)
                        continue
                    if not filas:
                        fallos += 1
                        print("[ERROR] buscar_solicitudes no devolvió filas.")
                        continue

                    fila = filas[0]
                    faltan = [campo for campo in CAMPOS_PREDICTIVOS if campo not in fila]
                    if faltan:
                        fallos += 1
                        print("[ERROR] Faltan campos para estimar_riesgo:", ", ".join(faltan))
                        continue

                    argumentos = {campo: fila[campo] for campo in CAMPOS_PREDICTIVOS}
                    resultado_prediccion = await cliente.call_tool("estimar_riesgo", argumentos)
                    texto_prediccion = (
                        resultado_prediccion.content[0].text
                        if resultado_prediccion.content
                        else ""
                    )
                    if resultado_prediccion.is_error:
                        fallos += 1
                        print("[ERROR] estimar_riesgo con la primera fila:", texto_prediccion)
                    else:
                        print("[ok] estimar_riesgo con la primera fila:", texto_prediccion[:1500])

    print(
        "\nTodo bien."
        if fallos == 0
        else f"\nAlgo falla: {fallos} herramienta(s) con error."
    )
    sys.exit(1 if fallos else 0)


asyncio.run(main())
