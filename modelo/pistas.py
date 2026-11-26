"""
Definición de columnas y función de preparación de datos para CrediGo.
Compartido entre el entrenamiento (entrenar.py) y la API (main.py).
"""
import pandas as pd

OBJETIVO = "loan_status"

COLUMNAS_NUMERICAS = [
    "person_age",
    "person_income",
    "person_emp_length",
    "loan_amnt",
    "loan_int_rate",
    "loan_percent_income",
    "cb_person_cred_hist_length",
]

COLUMNAS_CATEGORICAS = [
    "person_home_ownership",
    "loan_intent",
    "loan_grade",
    "cb_person_default_on_file",
]

COLUMNAS_PREDICTORAS = COLUMNAS_NUMERICAS + COLUMNAS_CATEGORICAS

def preparar(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia y estandariza las columnas predictoras tanto para entrenamiento como para inferencia en la API.
    """
    df = df.copy()

    # Asegurar tipos numéricos
    for col in COLUMNAS_NUMERICAS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Estandarizar columnas categóricas en mayúsculas y sin espacios
    for col in COLUMNAS_CATEGORICAS:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip().str.upper()

    # Normalizar valores sí/no de historial previo de impago
    if "cb_person_default_on_file" in df.columns:
        df["cb_person_default_on_file"] = df["cb_person_default_on_file"].replace({
            "SI": "Y", "SÍ": "Y", "TRUE": "Y", "1": "Y",
            "NO": "N", "FALSE": "N", "0": "N"
        })

    return df[COLUMNAS_PREDICTORAS]
