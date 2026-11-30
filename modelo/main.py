"""
API de Machine Learning para CrediGo.
Sirve predicciones de riesgo de impago con FastAPI y el modelo entrenado.
"""
import os
import json
from pathlib import Path
from typing import Optional
from contextlib import asynccontextmanager

import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pistas import preparar
from servidor_mcp import app_mcp, mcp

BASE_DIR = Path(__file__).resolve().parent
RUTA_MODELO = BASE_DIR / "modelo.joblib"
RUTA_METRICAS = BASE_DIR / "metricas.json"

modelo_pipeline = None
metricas_cache = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    global modelo_pipeline, metricas_cache
    if not RUTA_MODELO.exists():
        raise RuntimeError(f"No se encontró el modelo en {RUTA_MODELO}. Ejecuta entrenar.py primero.")
    modelo_pipeline = joblib.load(RUTA_MODELO)
    
    if RUTA_METRICAS.exists():
        with open(RUTA_METRICAS, "r", encoding="utf-8") as f:
            metricas_cache = json.load(f)
    async with mcp.session_manager.run():
        yield

app = FastAPI(
    title="CrediGo API de Riesgo Crediticio",
    description="Predice la probabilidad de impago (loan_status) para solicitudes de préstamos de particulares y emprendedores.",
    version="1.0.0",
    lifespan=lifespan,
)

# Configuración de CORS estricta según las directrices del proyecto
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://proyecto-financiera-neon.vercel.app",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class SolicitudPrestamo(BaseModel):
    person_age: int = Field(..., ge=18, le=100, description="Edad del solicitante (18-100)", examples=[25])
    person_income: float = Field(..., ge=0, description="Ingreso anual en euros/dólares", examples=[45000.0])
    person_home_ownership: str = Field(..., description="Vivienda: RENT, OWN, MORTGAGE, OTHER", examples=["RENT"])
    person_emp_length: float = Field(..., ge=0, le=60, description="Años de antigüedad laboral", examples=[3.0])
    loan_intent: str = Field(..., description="Motivo: VENTURE, PERSONAL, EDUCATION, MEDICAL, HOMEIMPROVEMENT, DEBTCONSOLIDATION", examples=["VENTURE"])
    loan_grade: str = Field(..., description="Calificación de riesgo inicial (A, B, C, D, E, F, G)", examples=["B"])
    loan_amnt: float = Field(..., ge=500, le=100000, description="Importe del préstamo solicitado", examples=[8000.0])
    loan_int_rate: float = Field(..., ge=1.0, le=40.0, description="Tasa de interés estimada (%)", examples=[11.5])
    loan_percent_income: Optional[float] = Field(None, ge=0.0, le=1.0, description="Proporción préstamo/ingreso. Si se omite, se calcula automáticamente.", examples=[0.18])
    cb_person_default_on_file: str = Field(..., description="Historial previo de impago: Y (Sí) o N (No)", examples=["N"])
    cb_person_cred_hist_length: int = Field(..., ge=0, le=50, description="Años con historial de crédito", examples=[3])

@app.get("/")
def inicio():
    return {
        "proyecto": "CrediGo",
        "descripcion": "API de Machine Learning para evaluación de riesgo crediticio",
        "endpoints": {
            "health": "/health",
            "info": "/info",
            "predict": "/predict",
            "docs": "/docs",
        },
    }

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/info")
def info():
    if not metricas_cache:
        if RUTA_METRICAS.exists():
            with open(RUTA_METRICAS, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"error": "Métricas no disponibles"}
    return metricas_cache

@app.post("/predict")
def predict(solicitud: SolicitudPrestamo):
    if modelo_pipeline is None:
        raise HTTPException(status_code=503, detail="Modelo predictivo no inicializado")

    datos_dict = solicitud.model_dump()

    # Cálculo automático de proporción del préstamo sobre ingresos si no fue enviado
    if datos_dict.get("loan_percent_income") is None:
        if datos_dict["person_income"] > 0:
            datos_dict["loan_percent_income"] = round(datos_dict["loan_amnt"] / datos_dict["person_income"], 2)
        else:
            datos_dict["loan_percent_income"] = 1.0

    # Convertir a DataFrame y estandarizar con pistas.preparar
    df_entrada = pd.DataFrame([datos_dict])
    df_preparado = preparar(df_entrada)

    # Realizar inferencia
    prediccion_clase = int(modelo_pipeline.predict(df_preparado)[0])
    probabilidades = modelo_pipeline.predict_proba(df_preparado)[0]
    prob_impago = float(probabilidades[1])

    # Determinar nivel de riesgo y veredicto
    if prob_impago < 0.25:
        nivel_riesgo = "Bajo"
        resultado = "APROBADO"
        recomendacion = "El solicitante presenta un perfil crediticio sólido y bajo riesgo de impago."
    elif prob_impago < 0.50:
        nivel_riesgo = "Medio"
        resultado = "APROBADO CON CONDICIONES"
        recomendacion = "Riesgo moderado. Se recomienda solicitar garantías adicionales o ajustar el plazo."
    else:
        nivel_riesgo = "Alto"
        resultado = "RECHAZADO"
        recomendacion = "Alta probabilidad de impago. No se recomienda la concesión del crédito."

    return {
        "loan_status": prediccion_clase,
        "resultado": resultado,
        "nivel_riesgo": nivel_riesgo,
        "probabilidad_impago": round(prob_impago, 4),
        "probabilidad_impago_porcentaje": round(prob_impago * 100, 2),
        "recomendacion": recomendacion,
        "modelo_usado": "HistGradientBoostingClassifier",
        "datos_evaluados": {
            "monto": datos_dict["loan_amnt"],
            "ingreso_anual": datos_dict["person_income"],
            "proporcion_ingreso": datos_dict["loan_percent_income"],
            "motivo": datos_dict["loan_intent"],
        },
    }

app.mount("/", app_mcp)
