# Proyecto Financiera · Evaluación de Riesgo Crediticio

## Mi idea

> Con **datos históricos de préstamos de Credit Risk Dataset (Kaggle)** quiero predecir **si un cliente pagará o no su crédito (columna loan_status)** para **decidir a quién prestar dinero con bajo riesgo en mi financiera**.

## Mis datos

- **Fuente:** Credit Risk Dataset (Kaggle) - https://www.kaggle.com/datasets/laotse/credit-risk-dataset
- **Licencia:** CC0: Public Domain
- **Archivo:** `credit_risk_dataset.csv`, 32.581 filas y 12 columnas.
- **Lo que predigo:** la columna `loan_status` (0 = cumple pago / no impago, 1 = impago / default).

## Estructura de la aplicación

- `web/`: Página pública, publicada en Vercel con Root Directory `web`, en HTML estático (Sesión 1).
- `api/`: API del modelo de Machine Learning en Render (Sesión 3).
- `mcp/`: Servidor MCP (Sesión 4).
- `agente/`: Agente inteligente (Sesión 5).

## Reglas para el agente

- Habla en español.
- Ninguna clave secreta, contraseña ni token en ningún archivo.
- Excepción: la clave `SUPABASE_PUBLISHABLE_KEY` puede aparecer en el cliente web porque es pública por diseño. Nunca guardar una clave `service_role`, `sb_secret_` ni otro secreto en el cliente; el acceso a los datos se protege con RLS.
