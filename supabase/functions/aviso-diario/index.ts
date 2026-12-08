// Plantilla del agente programado (sesión 5): tu aviso por Telegram.
//
// Los mismos cinco pasos que "chollos del día": 1 leer tus datos, 2 preguntar a tu modelo,
// 3 decidir con una regla, 4 redactar (Gemini escribe una o dos frases de entrada; la lista
// la escribe el código) y 5 avisar por Telegram. Siempre manda algo: si no hay casos, lo dice.
//
// Lo que cambias está arriba, en los siete bloques "CAMBIA AQUÍ". Viene rellena con Pisos
// Madrid, el proyecto del docente, y funciona tal cual contra su vista pública. Lo que hay
// debajo de "NO HACE FALTA TOCAR NADA" es igual para todos.
//
// Secretos (panel de Supabase, Edge Functions, Secrets). Ninguna clave va en este archivo.
//   Obligatorios: AGENTE_TOKEN, TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID.
//   Opcionales:   API_MODELO (la URL de tu modelo en Render; sin ella, no hay predicciones),
//                 GEMINI_API_KEY (sin ella, la entrada sale de una plantilla) y GEMINI_MODEL
//                 (por defecto gemini-3.8-flash; si da error de cuota, gemini-3.5-flash-lite).
// Se despliega SIN verificación de JWT: la puerta es AGENTE_TOKEN.
//
// Cómo se llama: POST con la cabecera "Authorization: Bearer <AGENTE_TOKEN>"
//   - sin cuerpo: hace todo, espera y devuelve el resultado (para probar a mano);
//   - {"sin_enviar": true}: igual, pero no manda nada a Telegram y devuelve el texto;
//   - {"segundo_plano": true}: contesta 202 al momento y trabaja después (así lo llama el cron).

type Fila = Record<string, any>;
type Fuera = Record<string, any>;
type Patron = "nuevo_de_hoy" | "fuera" | "caso_del_dia";

// =====================================================================================
// CAMBIA AQUÍ (1 de 7): el patrón de tu aviso (parte 2 de la guía)
//   "nuevo_de_hoy": las filas que han llegado en las últimas HORAS. Necesita COLUMNA_FECHA.
//   "fuera":        tus filas, cruzadas con un dato en directo de una API pública (bloque 3).
//   "caso_del_dia": una fila al azar, con su predicción. Siempre funciona, también sin modelo.
// =====================================================================================
const PATRON = "caso_del_dia" as Patron;

// =====================================================================================
// CAMBIA AQUÍ (2 de 7): qué lee. Lee con la clave publicable, como tu web sin login. Si tu
// RLS no deja leer la tabla sin login, crea una vista con lo que se puede enseñar.
// =====================================================================================
const TABLA = "prestamos"; // tabla o vista: el nombre exacto de Table Editor
const COLUMNAS = // las que usan los bloques 4, 5 y 6 ("*" son todas)
  "id,person_age,person_income,person_home_ownership,person_emp_length," +
  "loan_intent,loan_grade,loan_amnt,loan_int_rate,loan_percent_income," +
  "cb_person_default_on_file,cb_person_cred_hist_length";
const COLUMNA_FECHA = ""; // "caso_del_dia" lee una fila aleatoria del historial
const HORAS = 24; // lo que ha llegado en las últimas 24 horas
const FILTRO = ""; // opcional, con la sintaxis de Supabase, por ejemplo "&distrito=eq.Centro"

// =====================================================================================
// CAMBIA AQUÍ (3 de 7): el dato de fuera. Solo se usa con PATRON = "fuera".
// Ejemplo: el tiempo de ahora en Madrid, de MET Norway (sin clave, como tu mini MCP de la S4;
// la previsión de Open-Meteo da 429 desde servidores compartidos). Si la API falla, el aviso
// sale igual, sin el dato, y lo dice.
// =====================================================================================
const LUGAR = { nombre: "Madrid", lat: 40.4168, lon: -3.7038 };

async function leerFuera(): Promise<Fuera> {
  const r = await fetch(
    `https://api.met.no/weatherapi/locationforecast/2.0/compact?lat=${LUGAR.lat}&lon=${LUGAR.lon}`,
    {
      headers: { "User-Agent": "agente-programado/1.0 (curso Inesdi M10)" }, // MET Norway pide saber quién llama
      signal: AbortSignal.timeout(15_000),
    },
  );
  if (!r.ok) throw new Error(`MET Norway respondió ${r.status}`);
  const ahora = (await r.json()).properties.timeseries[0].data;
  const lluvia = ahora.next_1_hours?.details?.precipitation_amount ?? 0;
  return { temperatura_c: ahora.instant.details.air_temperature, lluvia_mm: lluvia, llueve: lluvia > 0 };
}

// La línea del aviso que cuenta el dato de fuera.
function textoFuera(f: Fuera): string {
  return `Ahora en ${LUGAR.nombre}: ${f.temperatura_c} °C, ` +
    (f.llueve ? `llueve (${f.lluvia_mm} mm en la próxima hora): solo van los pisos con garaje.` : "sin lluvia.");
}

// =====================================================================================
// CAMBIA AQUÍ (4 de 7): tu modelo. Sin el secreto API_MODELO, este bloque no se usa.
// =====================================================================================
// Lo que pide tu /predict: los mismos nombres que el modelo de Pydantic de tu main.py (S3).
function aPeticion(fila: Fila, fuera?: Fuera) {
  const {
    person_age,
    person_income,
    person_home_ownership,
    person_emp_length,
    loan_intent,
    loan_grade,
    loan_amnt,
    loan_int_rate,
    loan_percent_income,
    cb_person_default_on_file,
    cb_person_cred_hist_length,
  } = fila;
  return {
    person_age,
    person_income,
    person_home_ownership,
    person_emp_length,
    loan_intent,
    loan_grade,
    loan_amnt,
    loan_int_rate,
    loan_percent_income,
    cb_person_default_on_file,
    cb_person_cred_hist_length,
  };
  // Si tu modelo usa el dato de fuera (la temperatura para la demanda de bicis, por ejemplo),
  // añádelo aquí: return { ...lo de arriba, temperatura: fuera?.temperatura_c };
}

// La probabilidad de impago que devuelve /predict, en porcentaje (0 a 100).
function leerPrediccion(respuesta: any): number {
  const probabilidad = respuesta.probabilidad_impago_porcentaje;
  if (typeof probabilidad !== "number" || !Number.isFinite(probabilidad) || probabilidad < 0 || probabilidad > 100) {
    throw new Error("La respuesta de /predict no trae una probabilidad de impago válida");
  }
  return probabilidad;
}

// =====================================================================================
// CAMBIA AQUÍ (5 de 7): la regla. Decide el código, nunca el LLM.
// =====================================================================================
const UMBRAL = 50;
const REGLA = "probabilidad prevista de impago igual o superior al 50 % (riesgo alto)";
const REGLA_SIN_MODELO = "no disponible: falta la URL del modelo API_MODELO";

// ¿Esta fila merece un aviso? prediccion es undefined si no tienes modelo; fuera, si el
// patrón no es "fuera" o la API falló. Con "caso_del_dia" el caso va siempre: esto solo
// dice si cumple la regla.
function esAviso(fila: Fila, prediccion?: number, fuera?: Fuera): boolean {
  return prediccion !== undefined && prediccion >= UMBRAL;
}

// El orden de la lista: primero, los de más importancia.
function importancia(fila: Fila, prediccion?: number): number {
  return prediccion ?? Number.NEGATIVE_INFINITY;
}

// =====================================================================================
// CAMBIA AQUÍ (6 de 7): el mensaje. Texto plano: un asterisco sale tal cual.
// =====================================================================================
const NOMBRE = "CrediGo · Préstamo del día";
const QUE_SE_LEE = "préstamo histórico";
const APP = "https://proyecto-financiera-neon.vercel.app";
const PIE = "Datos históricos; la estimación no constituye una aprobación ni un rechazo bancario.";
const MAX_EN_LISTA = 5;

const numero = (n: number) => new Intl.NumberFormat("es-ES", { maximumFractionDigits: 2 }).format(n);
const pct = (n: number) => `${numero(n)} %`;

// Una línea por caso, con las cifras que calcula el código.
function lineaDe(fila: Fila, prediccion?: number, fuera?: Fuera): string {
  const prestamo = `Préstamo histórico #${fila.id} (${fila.loan_intent}): edad ${fila.person_age}, ` +
    `vivienda ${fila.person_home_ownership}, importe ${numero(fila.loan_amnt)}, ` +
    `ingresos anuales ${numero(fila.person_income)} e interés ${pct(fila.loan_int_rate)}.`;
  if (prediccion === undefined) {
    return `${prestamo} No se pudo obtener una predicción de riesgo.`;
  }
  const nivel = prediccion < 25 ? "BAJO" : prediccion < UMBRAL ? "MEDIO" : "ALTO";
  return `${prestamo} RIESGO ${nivel}: ${pct(prediccion)} de probabilidad prevista de impago.`;
}

// =====================================================================================
// CAMBIA AQUÍ (7 de 7): quién habla y a quién, para Gemini. Gemini solo escribe una o dos
// frases de entrada con los datos que le pasa el código. Las cifras de la lista no las toca.
// =====================================================================================
const CONTEXTO = "Eres el agente de avisos de CrediGo. Presentas un ejemplo histórico para fines educativos: la predicción es orientativa y no una decisión bancaria.";

// =====================================================================================
// NO HACE FALTA TOCAR NADA DE AQUÍ PARA ABAJO
// =====================================================================================

declare const EdgeRuntime: { waitUntil(promesa: Promise<unknown>): void };
type Caso = { fila: Fila; prediccion?: number; error?: string };

const env = (nombre: string) => Deno.env.get(nombre) ?? "";
const modelo = () => env("API_MODELO").replace(/\/+$/, ""); // sin la / del final

// Un error, en una línea y sin el token del bot (algunos errores de red llevan la URL).
function limpio(e: unknown): string {
  let texto = String(e).replace(/^Error: /, "");
  if (env("TELEGRAM_BOT_TOKEN")) texto = texto.replaceAll(env("TELEGRAM_BOT_TOKEN"), "<token del bot>");
  return texto.slice(0, 200);
}

function respuesta(datos: unknown, estado = 200) {
  return new Response(JSON.stringify(datos, null, 2) + "\n", {
    status: estado,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

// La clave publicable la pone Supabase en la función. CLAVE_PUBLICABLE, por si no la encuentra.
function clavePublicable(): string {
  if (env("CLAVE_PUBLICABLE")) return env("CLAVE_PUBLICABLE");
  try {
    const claves = JSON.parse(env("SUPABASE_PUBLISHABLE_KEYS") || "{}");
    if (claves.default) return claves.default;
  } catch { /* sigue con la antigua */ }
  return env("SUPABASE_ANON_KEY");
}

// ---------- 1. Leer ----------
async function pedirASupabase(consulta: string, cabeceras: Record<string, string> = {}) {
  const clave = clavePublicable();
  if (!clave) throw new Error("No encuentro la clave publicable: añade el secreto CLAVE_PUBLICABLE");
  const r = await fetch(`${env("SUPABASE_URL")}/rest/v1/${TABLA}?select=${COLUMNAS}${FILTRO}${consulta}`, {
    headers: { apikey: clave, Authorization: `Bearer ${clave}`, ...cabeceras },
  });
  if (!r.ok) throw new Error(`Supabase respondió ${r.status} al leer ${TABLA}: ${(await r.text()).slice(0, 200)}`);
  return r;
}

async function leerFilas(): Promise<Fila[]> {
  if (PATRON === "caso_del_dia") {
    const r = await pedirASupabase("&limit=1", { Prefer: "count=exact" });
    await r.body?.cancel();
    const total = Number(r.headers.get("content-range")?.split("/")[1] ?? 0);
    if (!total) return [];
    return await (await pedirASupabase(`&limit=1&offset=${Math.floor(Math.random() * total)}`)).json();
  }
  let consulta = "&limit=500";
  if (COLUMNA_FECHA) {
    const desde = encodeURIComponent(new Date(Date.now() - HORAS * 3600_000).toISOString());
    const ahora = encodeURIComponent(new Date().toISOString());
    consulta += `&${COLUMNA_FECHA}=gt.${desde}&${COLUMNA_FECHA}=lte.${ahora}&order=${COLUMNA_FECHA}.asc`;
  } else if (PATRON === "nuevo_de_hoy") {
    throw new Error('Con PATRON "nuevo_de_hoy" hace falta COLUMNA_FECHA (bloque 2)');
  }
  return await (await pedirASupabase(consulta)).json();
}

// ---------- 2. Preguntar al modelo ----------
// Render gratis se duerme: antes de nada, lo despertamos (tarda casi un minuto).
async function despertarModelo(): Promise<number> {
  const inicio = Date.now();
  const r = await fetch(`${modelo()}/health`, { signal: AbortSignal.timeout(90_000) });
  if (!r.ok) throw new Error(`El modelo no despierta: /health respondió ${r.status}`);
  await r.body?.cancel();
  return Math.round((Date.now() - inicio) / 1000);
}

async function predecir(fila: Fila, fuera?: Fuera): Promise<Caso> {
  try {
    const r = await fetch(`${modelo()}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(aPeticion(fila, fuera)),
      signal: AbortSignal.timeout(30_000),
    });
    if (!r.ok) return { fila, error: `/predict respondió ${r.status}: ${(await r.text()).slice(0, 150)}` };
    const prediccion = leerPrediccion(await r.json());
    if (typeof prediccion !== "number" || !Number.isFinite(prediccion)) {
      return { fila, error: "la respuesta de /predict no trae el número que espera leerPrediccion" };
    }
    return { fila, prediccion };
  } catch (e) {
    return { fila, error: limpio(e) };
  }
}

// De diez en diez: rápido, sin ahogar al Render gratis.
async function predecirTodas(filas: Fila[], fuera?: Fuera): Promise<Caso[]> {
  const casos: Caso[] = [];
  for (let i = 0; i < filas.length; i += 10) {
    casos.push(...await Promise.all(filas.slice(i, i + 10).map((f) => predecir(f, fuera))));
  }
  return casos;
}

// ---------- 3. Decidir: la regla la pone el código ----------
function decidir(casos: Caso[], fuera?: Fuera): Caso[] {
  if (PATRON === "caso_del_dia") return casos; // el caso del día va siempre
  return casos
    .filter((c) => !c.error) // sin predicción no se decide: va como nota en el aviso
    .filter((c) => esAviso(c.fila, c.prediccion, fuera))
    .sort((a, b) => importancia(b.fila, b.prediccion) - importancia(a.fila, a.prediccion));
}

// ---------- 4. Redactar: Gemini escribe la entrada; la lista, el código ----------
const hoy = () =>
  new Intl.DateTimeFormat("es-ES", { timeZone: "Europe/Madrid", weekday: "long", day: "numeric", month: "numeric" })
    .format(new Date());

async function entradaDeGemini(datos: string): Promise<string> {
  if (!env("GEMINI_API_KEY")) throw new Error("sin GEMINI_API_KEY");
  const nombre = env("GEMINI_MODEL") || "gemini-3.8-flash";
  const peticion = `${CONTEXTO} Escribe una o dos frases, en español de España, para abrir el aviso de hoy. ` +
    "Tono cercano y concreto. Usa solo estos datos, no inventes cifras, no repitas la lista, sin emojis ni formato:\n" +
    datos;
  const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${nombre}:generateContent`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-goog-api-key": env("GEMINI_API_KEY") },
    body: JSON.stringify({ contents: [{ role: "user", parts: [{ text: peticion }] }] }),
    signal: AbortSignal.timeout(25_000),
  });
  if (!r.ok) throw new Error(`Gemini respondió ${r.status}`);
  const d = await r.json();
  const texto = (d.candidates?.[0]?.content?.parts ?? []).map((p: any) => p.text ?? "").join("").trim();
  if (!texto) throw new Error("Gemini no devolvió texto");
  return texto.slice(0, 400);
}

async function redactar(leidas: number, casos: Caso[], avisos: Caso[], fuera?: Fuera, errorFuera?: string) {
  const cabecera = `${NOMBRE}, ${hoy()}`;
  const regla = modelo() ? REGLA : REGLA_SIN_MODELO;
  const notas: string[] = [];
  if (PATRON === "fuera") notas.push(fuera ? textoFuera(fuera) : `No he podido leer el dato de fuera (${errorFuera}).`);
  const fallidos = casos.filter((c) => c.error);
  if (fallidos.length) notas.push(`Ojo: ${fallidos.length} de ${casos.length} sin predicción (${fallidos[0].error}).`);
  const pie = `${PIE} Más en ${APP}`;
  const juntar = (...partes: string[]) => partes.filter(Boolean).join("\n\n");

  if (leidas === 0) {
    const nada = PATRON === "caso_del_dia"
      ? `Hoy no hay caso: ${TABLA} no tiene filas que pueda leer.`
      : COLUMNA_FECHA ? `Hoy no ha llegado nada nuevo (últimas ${HORAS} horas).` : `No he leído ninguna fila de ${TABLA}.`;
    return { texto: juntar(cabecera, nada, notas.join("\n"), pie), con: "plantilla" };
  }
  if (avisos.length === 0) {
    const nada = `Hoy no hay avisos: he mirado ${leidas} ${QUE_SE_LEE} y ningún caso cumple la regla (${regla}).`;
    return { texto: juntar(cabecera, nada, notas.join("\n"), pie), con: "plantilla" };
  }

  const lista = avisos.slice(0, MAX_EN_LISTA).map((c, i) => `${i + 1}. ${lineaDe(c.fila, c.prediccion, fuera)}`);
  if (avisos.length > MAX_EN_LISTA) lista.push(`Y ${avisos.length - MAX_EN_LISTA} más.`);
  const primero = avisos[0];
  let datos: string;
  let plantilla: string;
  if (PATRON === "caso_del_dia") {
    const evaluable = !primero.error && primero.prediccion !== undefined;
    const cumple = evaluable && esAviso(primero.fila, primero.prediccion, fuera);
    datos = `El caso de hoy, una fila al azar: ${lineaDe(primero.fila, primero.prediccion)} ` +
      (evaluable ? `¿Cumple la regla (${regla})? ${cumple ? "Sí" : "No"}.` : "La predicción no está disponible.");
    plantilla = evaluable
      ? `El caso de hoy, elegido al azar. ${cumple ? "Cumple" : "No cumple"} la regla: ${regla}.`
      : "El caso de hoy se ha elegido al azar, pero no se pudo estimar su riesgo.";
  } else {
    datos = `${QUE_SE_LEE} mirados hoy: ${leidas}. Cumplen la regla (${regla}): ${avisos.length}. ` +
      `El primero: ${lineaDe(primero.fila, primero.prediccion, fuera)} ${fuera ? textoFuera(fuera) : ""}`;
    plantilla = `Hoy he mirado ${leidas} ${QUE_SE_LEE} y ${avisos.length} ` +
      `${avisos.length === 1 ? "cumple" : "cumplen"} la regla: ${regla}.`;
  }

  let entrada: string;
  let con = "gemini";
  try {
    entrada = await entradaDeGemini(datos);
  } catch (e) {
    entrada = plantilla; // si Gemini falla, el aviso sale igual: con una plantilla
    con = `plantilla (${limpio(e).slice(0, 60)})`;
  }
  return { texto: juntar(cabecera, entrada, lista.join("\n"), notas.join("\n"), pie), con };
}

// ---------- 5. Avisar ----------
async function enviarTelegram(texto: string) {
  let r: Response;
  try {
    r = await fetch(`https://api.telegram.org/bot${env("TELEGRAM_BOT_TOKEN")}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        chat_id: env("TELEGRAM_CHAT_ID"),
        text: texto.slice(0, 4000), // Telegram corta en 4096 caracteres
        link_preview_options: { is_disabled: true },
      }), // texto plano: sin parse_mode, un asterisco no rompe nada
      signal: AbortSignal.timeout(20_000),
    });
  } catch (e) {
    throw new Error(`Telegram no responde (${limpio(e)})`);
  }
  const d = await r.json().catch(() => ({}));
  if (!r.ok || !d.ok) throw new Error(`Telegram respondió ${r.status}: ${d.description ?? "sin detalle"}`);
}

// ---------- El trabajo entero ----------
async function trabajo(sinEnviar: boolean) {
  const inicio = Date.now();
  let paso = "leer el dato de fuera";
  try {
    let fuera: Fuera | undefined;
    let errorFuera: string | undefined;
    if (PATRON === "fuera") {
      try {
        fuera = await leerFuera();
      } catch (e) {
        errorFuera = limpio(e); // sin el dato de fuera, el aviso sale igual y lo dice
      }
    }
    paso = "leer";
    const filas = await leerFilas();
    let casos: Caso[] = filas.map((fila) => ({ fila }));
    let despertar_s = 0;
    if (modelo() && filas.length > 0) {
      paso = "despertar el modelo";
      despertar_s = await despertarModelo();
      paso = "predecir";
      casos = await predecirTodas(filas, fuera);
    }
    paso = "decidir";
    const avisos = decidir(casos, fuera);
    paso = "redactar";
    const { texto, con } = await redactar(filas.length, casos, avisos, fuera, errorFuera);
    if (!sinEnviar) {
      paso = "enviar";
      await enviarTelegram(texto);
    }
    const resultado = {
      ok: true,
      patron: PATRON,
      filas: filas.length,
      con_modelo: Boolean(modelo()),
      sin_prediccion: casos.filter((c) => c.error).length,
      avisos: avisos.length,
      dato_de_fuera: PATRON === "fuera" ? (fuera ?? `sin dato: ${errorFuera}`) : undefined,
      redactado_con: con,
      enviado: !sinEnviar,
      despertar_modelo_s: despertar_s,
      segundos: Math.round((Date.now() - inicio) / 1000),
      texto: sinEnviar ? texto : undefined,
    };
    console.log(JSON.stringify({ ...resultado, texto: undefined }));
    return resultado;
  } catch (e) {
    const resultado = { ok: false, paso, error: limpio(e), segundos: Math.round((Date.now() - inicio) / 1000) };
    console.error(JSON.stringify(resultado));
    return resultado;
  }
}

Deno.serve(async (req) => {
  // La puerta: sin el token, nadie dispara el agente (tampoco desde el navegador).
  if (!env("AGENTE_TOKEN")) return respuesta({ error: "Falta el secreto AGENTE_TOKEN en la función" }, 500);
  if (req.headers.get("authorization") !== `Bearer ${env("AGENTE_TOKEN")}`) {
    return respuesta({ error: "Falta el token o no es el bueno" }, 401);
  }
  if (req.method !== "POST") return respuesta({ error: "Usa POST" }, 405);

  const texto = await req.text();
  let cuerpo: Record<string, unknown> = {};
  if (texto.trim()) {
    let datos: unknown;
    try {
      datos = JSON.parse(texto);
    } catch {
      return respuesta({ error: "El cuerpo debe ser JSON válido" }, 400);
    }
    if (typeof datos !== "object" || datos === null || Array.isArray(datos)) {
      return respuesta({ error: "El cuerpo debe ser un objeto JSON" }, 400);
    }
    cuerpo = datos as Record<string, unknown>;
  }

  if (cuerpo.sin_enviar !== undefined && typeof cuerpo.sin_enviar !== "boolean") {
    return respuesta({ error: "sin_enviar debe ser booleano" }, 400);
  }
  if (cuerpo.segundo_plano !== undefined && typeof cuerpo.segundo_plano !== "boolean") {
    return respuesta({ error: "segundo_plano debe ser booleano" }, 400);
  }
  const sinEnviar = cuerpo.sin_enviar === true;

  const faltan = (sinEnviar ? [] : ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]).filter((n) => !env(n));
  if (faltan.length) return respuesta({ error: `Faltan estos secretos: ${faltan.join(", ")}` }, 500);

  if (cuerpo.segundo_plano === true) {
    EdgeRuntime.waitUntil(trabajo(sinEnviar));
    return respuesta({ ok: true, en_marcha: true }, 202);
  }
  const resultado = await trabajo(sinEnviar);
  return respuesta(resultado, resultado.ok ? 200 : 502);
});
