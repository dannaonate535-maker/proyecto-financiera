# CrediGo · Evaluación de Riesgo Crediticio

> Aplicación web del Módulo 10 (Máster en Business Analytics e IA, Inesdi).

## Descripción

Plataforma de evaluación y simulación de riesgo crediticio para una financiera enfocada en prestar dinero con bajo riesgo a emprendedores y clientes.

- **Datos:** [Credit Risk Dataset (Kaggle)](https://www.kaggle.com/datasets/laotse/credit-risk-dataset)
- **Columna objetivo:** `loan_status` (0 = cumple pago, 1 = impago)
- **Estructura:**
  - `web/`: frontend estático de la aplicación.
  - `modelo/`: API FastAPI y servidor MCP.
  - `supabase/functions/`: funciones para avisos y consultas por Telegram.

## Simulaciones de riesgo guardadas

Después de una predicción, la persona usuaria puede guardar manualmente una copia de los datos utilizados y del nivel y probabilidad calculados en ese momento. Las simulaciones guardadas son privadas por usuario, se pueden eliminar y no se recalculan al volver a consultarlas.

Antes de publicar la versión web que incluye esta función, ejecuta `sql/03_simulaciones_guardadas.sql` en el SQL Editor de Supabase. La tabla aplica RLS y concede a usuarios autenticados solo lectura, inserción y borrado de sus propias simulaciones.

## Conversación por Telegram

La función `agente-mcp` puede responder preguntas en lenguaje natural usando las herramientas de solo lectura del MCP. Solo procesa mensajes del chat privado indicado por `TELEGRAM_CHAT_ID`; el aviso diario `aviso-diario` sigue funcionando por separado.

Para activarla:

1. Ejecuta `sql/02_chat_telegram.sql` en el SQL Editor de Supabase. Crea una tabla privada para el contexto y programa su limpieza cada minuto cuando lleve 30 minutos sin actividad.
2. Despliega `supabase/functions/agente-mcp`.
3. Configura `TELEGRAM_WEBHOOK_SECRET` en los secretos de Supabase Functions, además de los secretos que ya usa el agente. Supabase inyecta `SUPABASE_SERVICE_ROLE_KEY` en el entorno de la función; no la añadas manualmente. Es una clave de permisos amplios: nunca debe estar en el navegador, el repositorio o el chat.
4. Registra en Telegram el webhook de `https://xstipjtqglzbqqtksoft.supabase.co/functions/v1/agente-mcp`, usando el mismo `TELEGRAM_WEBHOOK_SECRET` y limitando las actualizaciones a `message`.

El bot recuerda hasta 10 mensajes del chat permitido y los elimina tras 30 minutos sin actividad. `/ayuda` muestra ejemplos y `/olvidar` borra la memoria de inmediato. Sus respuestas son estimaciones orientativas basadas en datos históricos; no aprueba ni rechaza créditos.
