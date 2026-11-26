"""
Script de entrenamiento para el modelo de riesgo crediticio de CrediGo.
Evalúa frente a la predicción ingenua, guarda modelo.joblib y metricas.json.
"""
import os
import json
import joblib
import pandas as pd
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score

from pistas import OBJETIVO, COLUMNAS_NUMERICAS, COLUMNAS_CATEGORICAS, preparar

# Rutas
BASE_DIR = Path(__file__).resolve().parent
RUTA_CSV = BASE_DIR.parent / "datos" / "credit_risk_dataset.csv"
RUTA_MODELO = BASE_DIR / "modelo.joblib"
RUTA_METRICAS = BASE_DIR / "metricas.json"

def main():
    print("=" * 60)
    print(" CrediGo: Entrenamiento del Modelo de Riesgo Crediticio")
    print("=" * 60)

    if not RUTA_CSV.exists():
        raise FileNotFoundError(f"No se encontró el archivo de datos en: {RUTA_CSV}")

    print(f"1. Cargando datos desde {RUTA_CSV.name}...")
    df = pd.read_csv(RUTA_CSV)
    print(f"   Filas cargadas: {len(df):,} | Columnas: {len(df.columns)}")

    # Separar variables y objetivo
    X_raw = df.drop(columns=[OBJETIVO, "id"], errors="ignore")
    y = df[OBJETIVO].astype(int)

    # Preparar columnas con la función compartida
    X = preparar(X_raw)

    # Separación examen (20%) y aprender (80%)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )
    print(f"2. División de datos (random_state=42):")
    print(f"   - Entrenamiento (80%): {len(X_train):,} filas")
    print(f"   - Examen / Prueba (20%): {len(X_test):,} filas")

    # 3. Predicción ingenua (la clase más frecuente en entrenamiento)
    clase_frecuente = y_train.mode()[0]
    pred_ingenua = [clase_frecuente] * len(y_test)
    exactitud_ingenua = accuracy_score(y_test, pred_ingenua) * 100

    print("\n3. Predicción ingenua (la clase más común: 0 = sin impago):")
    print(f"   Exactitud ingenua: {exactitud_ingenua:.2f} %")

    # 4. Pipeline scikit-learn
    print("\n4. Construyendo Pipeline con preprocesamiento y clasificador...")
    preprocesador = ColumnTransformer(
        transformers=[
            (
                "num",
                SimpleImputer(strategy="median"),
                COLUMNAS_NUMERICAS,
            ),
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                COLUMNAS_CATEGORICAS,
            ),
        ]
    )

    clasificador = HistGradientBoostingClassifier(
        random_state=42,
        max_iter=150,
        learning_rate=0.08,
        min_samples_leaf=20,
    )

    pipeline = Pipeline(
        steps=[
            ("preprocesador", preprocesador),
            ("clasificador", clasificador),
        ]
    )

    print("   Entrenando modelo...")
    pipeline.fit(X_train, y_train)

    # 5. Evaluación en el examen
    y_pred = pipeline.predict(X_test)
    y_proba = pipeline.predict_proba(X_test)[:, 1]

    exactitud_modelo = accuracy_score(y_test, y_pred) * 100
    precision = precision_score(y_test, y_pred, zero_division=0) * 100
    recall = recall_score(y_test, y_pred, zero_division=0) * 100
    f1 = f1_score(y_test, y_pred, zero_division=0) * 100
    roc_auc = roc_auc_score(y_test, y_proba) * 100
    mejora = exactitud_modelo - exactitud_ingenua

    print("\n5. Resultados en el examen:")
    print(f"   - Exactitud del modelo:   {exactitud_modelo:.2f} %")
    print(f"   - Exactitud ingenua:      {exactitud_ingenua:.2f} %")
    print(f"   - Mejora frente a ingenua: +{mejora:.2f} puntos porcentuales")
    print(f"   - Precisión (impagos):    {precision:.2f} %")
    print(f"   - Cobertura / Recall:     {recall:.2f} %")
    print(f"   - F1-Score:               {f1:.2f} %")
    print(f"   - ROC-AUC:                {roc_auc:.2f} %")

    # 6. Guardar modelo y métricas
    print("\n6. Guardando artefactos...")
    joblib.dump(pipeline, RUTA_MODELO)
    peso_mb = os.path.getsize(RUTA_MODELO) / (1024 * 1024)
    print(f"   Modelo guardado en: {RUTA_MODELO.name} ({peso_mb:.2f} MB)")

    if peso_mb > 50:
        print("   [ADVERTENCIA] El modelo pesa más de 50 MB.")
    else:
        print("   [OK] El modelo pesa menos de 50 MB (apto para Render Free).")

    metricas = {
        "objetivo": OBJETIVO,
        "algoritmo": "HistGradientBoostingClassifier",
        "prediccion_ingenua": {
            "estrategia": "Clase más frecuente (0: sin impago)",
            "exactitud_porcentaje": round(exactitud_ingenua, 2),
        },
        "modelo": {
            "exactitud_porcentaje": round(exactitud_modelo, 2),
            "mejora_puntos_porcentuales": round(mejora, 2),
            "precision_porcentaje": round(precision, 2),
            "recall_porcentaje": round(recall, 2),
            "f1_score_porcentaje": round(f1, 2),
            "roc_auc_porcentaje": round(roc_auc, 2),
            "peso_mb": round(peso_mb, 2),
        },
        "muestras": {
            "total": len(df),
            "entrenamiento": len(X_train),
            "examen": len(X_test),
        },
    }

    with open(RUTA_METRICAS, "w", encoding="utf-8") as f:
        json.dump(metricas, f, indent=2, ensure_ascii=False)
    print(f"   Métricas guardadas en: {RUTA_METRICAS.name}")
    print("=" * 60)

if __name__ == "__main__":
    main()
