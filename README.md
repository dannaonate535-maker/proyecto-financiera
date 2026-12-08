# CrediGo · Evaluación de Riesgo Crediticio

> Aplicación web del Módulo 10 (Máster en Business Analytics e IA, Inesdi).

## Descripción

Plataforma de evaluación y simulación de riesgo crediticio para una financiera enfocada en prestar dinero con bajo riesgo a emprendedores y clientes.

- **Datos:** [Credit Risk Dataset (Kaggle)](https://www.kaggle.com/datasets/laotse/credit-risk-dataset)
- **Columna objetivo:** `loan_status` (0 = cumple pago, 1 = impago)
- **Estructura:**
  - `web/`: Frontend de la aplicación web (HTML, CSS y JS).
  - Próximas sesiones: integración con Supabase (datos) y Render (API del modelo de Machine Learning).

## Simulaciones de riesgo guardadas

Después de una predicción, la persona usuaria puede guardar manualmente una copia de los datos utilizados y del nivel y probabilidad calculados en ese momento. Las simulaciones guardadas son privadas por usuario, se pueden eliminar y no se recalculan al volver a consultarlas.

Antes de publicar la versión web que incluye esta función, ejecuta `sql/03_simulaciones_guardadas.sql` en el SQL Editor de Supabase. La tabla aplica RLS y concede a usuarios autenticados solo lectura, inserción y borrado de sus propias simulaciones.
