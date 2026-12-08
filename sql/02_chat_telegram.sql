-- 02_chat_telegram.sql · Memoria temporal del bot conversacional
-- Guarda solo los últimos mensajes del chat privado permitido por agente-mcp.

CREATE TABLE IF NOT EXISTS public.telegram_conversaciones (
  chat_id TEXT PRIMARY KEY,
  mensajes JSONB NOT NULL DEFAULT '[]'::jsonb
    CHECK (jsonb_typeof(mensajes) = 'array'),
  actualizado_en TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE public.telegram_conversaciones ENABLE ROW LEVEL SECURITY;

REVOKE ALL PRIVILEGES ON TABLE public.telegram_conversaciones
  FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.telegram_conversaciones
  TO service_role;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM cron.job
    WHERE jobname = 'credigo-telegram-conversation-cleanup'
  ) THEN
    PERFORM cron.schedule(
      'credigo-telegram-conversation-cleanup',
      '* * * * *',
      $cleanup$
        DELETE FROM public.telegram_conversaciones
        WHERE actualizado_en < now() - interval '30 minutes';
      $cleanup$
    );
  END IF;
END
$$;
