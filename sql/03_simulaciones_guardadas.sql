-- 03_simulaciones_guardadas.sql · Simulaciones privadas guardadas por usuario

CREATE TABLE IF NOT EXISTS public.simulaciones_guardadas (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL DEFAULT auth.uid()
    REFERENCES auth.users(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  person_age SMALLINT NOT NULL CHECK (person_age BETWEEN 18 AND 100),
  person_income NUMERIC NOT NULL CHECK (person_income >= 1000),
  person_home_ownership TEXT NOT NULL
    CHECK (person_home_ownership IN ('RENT', 'MORTGAGE', 'OWN', 'OTHER')),
  person_emp_length NUMERIC NOT NULL CHECK (person_emp_length BETWEEN 0 AND 60),
  loan_intent TEXT NOT NULL
    CHECK (loan_intent IN (
      'VENTURE',
      'EDUCATION',
      'PERSONAL',
      'MEDICAL',
      'DEBTCONSOLIDATION',
      'HOMEIMPROVEMENT'
    )),
  loan_grade TEXT NOT NULL CHECK (loan_grade IN ('A', 'B', 'C', 'D', 'E', 'F', 'G')),
  loan_amnt NUMERIC NOT NULL CHECK (loan_amnt BETWEEN 500 AND 100000),
  proporcion_ingreso NUMERIC CHECK (proporcion_ingreso >= 0),
  loan_int_rate NUMERIC NOT NULL CHECK (loan_int_rate BETWEEN 1 AND 40),
  cb_person_default_on_file TEXT NOT NULL
    CHECK (cb_person_default_on_file IN ('Y', 'N')),
  cb_person_cred_hist_length SMALLINT NOT NULL
    CHECK (cb_person_cred_hist_length BETWEEN 0 AND 50),
  probabilidad_impago_porcentaje NUMERIC NOT NULL
    CHECK (probabilidad_impago_porcentaje BETWEEN 0 AND 100),
  nivel_riesgo TEXT NOT NULL CHECK (nivel_riesgo IN ('Bajo', 'Medio', 'Alto'))
);

CREATE INDEX IF NOT EXISTS simulaciones_guardadas_usuario_fecha_idx
  ON public.simulaciones_guardadas (user_id, created_at DESC);

ALTER TABLE public.simulaciones_guardadas ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Usuarios pueden ver sus simulaciones" ON public.simulaciones_guardadas;
CREATE POLICY "Usuarios pueden ver sus simulaciones"
ON public.simulaciones_guardadas
FOR SELECT
TO authenticated
USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Usuarios pueden guardar sus simulaciones" ON public.simulaciones_guardadas;
CREATE POLICY "Usuarios pueden guardar sus simulaciones"
ON public.simulaciones_guardadas
FOR INSERT
TO authenticated
WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "Usuarios pueden eliminar sus simulaciones" ON public.simulaciones_guardadas;
CREATE POLICY "Usuarios pueden eliminar sus simulaciones"
ON public.simulaciones_guardadas
FOR DELETE
TO authenticated
USING (auth.uid() = user_id);

REVOKE ALL PRIVILEGES ON TABLE public.simulaciones_guardadas
  FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, DELETE ON TABLE public.simulaciones_guardadas
  TO authenticated;
