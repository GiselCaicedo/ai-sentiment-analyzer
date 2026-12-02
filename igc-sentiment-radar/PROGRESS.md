# PROGRESS — IGC Sentiment Radar

## Tarea 1 — Más datos (2026-12-01)
**Hecho**
- `src/collect_stocktwits.py`: recolector del stream público con paginación por `max`, pausa de 3 s y corte ante cualquier respuesta distinta de 200.
- `src/collect_market.py`: precio diario de IGC (yfinance), 85 sesiones del 2026-08-03 al 2026-12-01 → `data/igc_prices.csv`. Eventos → `data/events.csv`.
- `src/build_dataset.py` → `data/social_all.csv` (186 filas, todas `origin = luis_master`, 0 duplicados exactos).

**Problemas (no se intentó rodear ningún bloqueo)**
- StockTwits: una prueba manual con curl devolvió 200 (30 mensajes, 23-nov a 1-dic), pero el script de Python recibió **HTTP 403** en la primera página. Se tomó como bloqueo y no se cambió de cliente. 0 mensajes nuevos.
- Reddit `search.json`: **HTTP 403**.
- Comunicados: investor.igcpharma.com y igcpharma.com/news dieron 404; ACCESS Newswire dio 403. yfinance solo trae 2 titulares, ninguno de IGC. Las fechas de los comunicados salen de los reposts que ya están en el master (IDs 1, 30, 47, 181, 182), con su sello de hora del newswire.
- X: sin API; solo lo que está en el CSV.

**Pendiente**
- Ampliar más allá del 5-nov: hay que pedir acceso a StockTwits (API oficial o acuerdo) o que alguien exporte la conversación a mano, como hizo Luis.

## Tarea 2 — Pipeline de análisis (2026-12-01)
**Hecho** (todo corre con `python src/run_all.py`; `--api` usa la API de Anthropic en los pasos 2 y 6)
1. `clean.py`: 11 casi duplicados (coseno > 0,95, all-MiniLM-L6-v2), 31 reposts de comunicados y 7 posts sin texto. Se marcan, no se borran.
2. `teacher.py`: esquema JSON completo para los 186 comentarios, con 0 inválidos (la `evidencia` es una subcadena exacta en todos). **No había `ANTHROPIC_API_KEY`**: por decisión de Gisel, las etiquetas las escribió Claude Code a mano (`data/labels/teacher_labels_claude_code.tsv`). El modo API está implementado pero no se ha corrido. No se usó langextract: se verifica la subcadena y se guarda `evidencia_start`.
3. `hf_models.py`: FinBERT-tone 48 % de exactitud / F1 macro 0,41 frente a Claude Sentiment; RoBERTa-StockTwits 39 % / 0,32 (66 % en los 109 comentarios con dirección); BERTweet-Hedge F1 0,38 frente a la duda del profesor; irony F1 0,33.
4. `analysis.py`: los hallazgos verificados se reproducen (45/56, −2,8, +63,3, 20 contra 10, 20 de 54, 23 menciones de IA con 22 neutrales). El patrón de IA excluye #AI como hashtag (ID 99). Ponderado 1/n: +37,8.
5. `narratives.py`: BERTopic encuentra 3 temas (con 186 docs no da para más). ruptures con Pelt y penalización BIC: **ningún punto de cambio robusto**. Binseg (exploratorio) marca 12 y 17 de oct; sin los 2 autores bajistas, ese tramo desaparece.
6. `agents.py`: optimista, escéptico y jefe de comunicaciones, con 37 IDs citados y todos validados. Los textos los escribió Claude Code (sin clave de API), con las mismas reglas.

**Problemas**
- Las etiquetas del profesor y las de «Claude Sentiment» vienen de la misma familia de modelos, y el etiquetado se hizo viendo las del master: el 97 % de acuerdo **no** es una validación independiente.
- `openai` 0.28 instalado globalmente rompe el import de BERTopic; `narratives.py` crea un sustituto solo dentro de su proceso (no se tocó el paquete).

## Tarea 3 — Entregables
- `outputs/report.html` (autocontenido, inglés, usuarios anonimizados; se comprobó que no aparecen nombres reales).
- `outputs/labeled_comments.csv` (sin la columna User; el texto del comentario va tal cual para que la evidencia siga siendo verificable).
- `outputs/memo_for_ram.md`.
- `app.py` (Streamlit): probado sin navegador con AppTest, 0 excepciones.
- `src/sft/train_lora.py`: preparado, **no ejecutado**. Se niega a entrenar si encuentra un ID del master.

**Pendiente**
- Definir la clave y correr `python src/run_all.py --api` para tener etiquetas de API reproducibles.
- Que una persona valide unas 100 etiquetas.
- Conseguir datos posteriores al 5 de noviembre.
- `data/interim/` contiene los nombres de usuario reales: no distribuir.

## SFT con LoRA en GPU (2026-12-01, a pedido de Gisel)
- Entorno propio `.venv-gpu` con PyTorch para CUDA (cu126) en la RTX 3060 de 12 GB. El Python global (PyTorch solo CPU) no se tocó.
- `src/sft/train_lora.py`: Qwen2.5-1.5B-Instruct con LoRA r=16 (4,4 M parámetros entrenables), bf16, pérdida solo sobre la respuesta.
- `src/sft/evaluate.py`: evalúa sobre los 186 del master, que nunca se usan para entrenar.
- Prueba corta (30 pasos, 2.000 ejemplos): 11 ejemplos/s; pérdida de 8,4 a 0,30.
- Línea base sobre los 186 (exactitud / F1 macro frente a Claude Sentiment):
  - Qwen base sin entrenar: 54,8 % / 0,52 (FinBERT: 48 % / 0,41).
  - Adaptador de la prueba corta: 54,3 % / 0,54. Predice mucho más «Bullish» (97 de 186).
- Etapa 1 completa (76.772 ejemplos de FinGPT, ~1,9 h) lanzada en segundo plano: log en `outputs/sft_stage1.log`, evaluación en `outputs/sft/eval_summary.json`.
- Etapa 2 pendiente: no hay comentarios de IGC para entrenar fuera de los 186 de prueba.

## Para la reunión: simulador y alerta temprana (2026-12-01)
- Reporte, sección 2 «Who is the market?»: simulador interactivo (JS sin librerías, datos incrustados) para silenciar autores y ver cómo cambia el puntaje por comentario, por autor y por medio. Las cifras se verificaron en el navegador contra `metrics.json`: −2,8 / +63,3 / +33,3. Al silenciar al Author A, Yahoo Finance pasa de −60,9 a +25,0.
- `src/early_warning.py` → sección 4: repetición día a día con una regla fija. **Solo hay fechas, no horas**, así que la repetición es por día. Dispara en 2 de 34 días: el 13 de octubre (reacción a PRISM, 0 pedidos de respuesta) y el 29 de octubre (35 comentarios orgánicos, 14 veces la base, 5 pedidos de respuesta).
- El umbral de volumen mínimo (8 comentarios orgánicos) se fijó después de ver estos datos: el reporte lo presenta como ilustración, sin validar.
- Detector de mismo texto en cuentas distintas (ignora números): 2 pares, IDs 87/92 y 129/148.

## Del reporte al radar: propuesta de proceso diario (2026-12-01)
- La transcripción de la reunión con Jennifer (23-nov) solo tiene el primer minuto (se reagendó). Datos útiles: el contacto con periodistas es nuevo, Ram lo está probando y Jennifer construye una base de datos de periodistas.
- `src/daily_digest.py` → `outputs/digests/<fecha>.md`: resumen diario para PR/IR con el ánimo por autor, quién pide qué a la empresa (con la evidencia), textos idénticos entre cuentas y un filtro de lenguaje de posibles eventos adversos (0 en estos datos). Ejemplos generados para el 13-oct, 29-oct y 5-nov.
- Reporte, sección 9 «From report to radar»: flujo diario (recolectar → entender → decide una persona → aprender), ritmo del día, modo «war room» para el día del resultado de CALMA, módulo de periodistas, qué hacen otras empresas (con fuentes), salvaguardas (Reg FD, §401(d), eventos adversos, sin scraping), plan a 30/60/90 días y lo que se pide.
- Hallazgo del correo: la lista de Influencers (~5.737 contactos) tuvo 10 clics en 2 envíos (0,09 %), contra 7,1 % de los inversionistas institucionales.
- Memo: se agregó el punto 6 (piloto del resumen diario hasta el resultado de CALMA).
- Encabezado del reporte: guía con 4 accesos directos (hallazgo, simulador, alerta, propuesta).
- **Pendiente:** confirmar con regulatory counsel las obligaciones de reporte de eventos adversos antes de lanzar el monitoreo; la transcripción completa de la reunión reagendada con Jennifer.

## Reenfoque tras la reunión con Jennifer (transcripción del 24-nov y mensaje posterior)
- Lo que dijo Jennifer: el contacto con periodistas apenas empieza (4 correos, sin respuesta, con embargo; Ram quiere periodistas «top»), así que no hay datos. Los comunicados salen por ACCESS Newswire a unos 600 medios (~30 reales) y eso sí genera muchos datos. Después de la reunión escribió: «le veo más fit a analizar el impacto de los press releases… tiene más data para entrenarse».
- `src/release_impact.py` → `outputs/release_impact.json`: impacto de los 3 comunicados (28-sep, 13-oct, 5-nov) en una ventana de 3 días: reposts, opiniones, puntaje neto, voz dominante, preguntas a la empresa, precio y volumen, correo por audiencia.
  - PRISM: 21 reposts de 18 cuentas, pero solo 2 de 30 opiniones hablan del comunicado; puntaje neto −68 y −10,7 % en el precio.
  - Inscripción completa de CALMA: 3 reposts y puntaje neto +40.
  - Patente: solo el día 0 (los datos terminan el 5-nov).
- Reporte, sección 9 reenfocada en «medir cada comunicado» (tabla comparativa y tarjeta de resultados a 72 h). Los periodistas y las llamadas con inversionistas quedan para «más adelante, cuando haya volumen». Memo, punto 6, actualizado.
- **Pendiente:** pedir los reportes de difusión (pickup) de ACCESS Newswire de comunicados anteriores; con 3 comunicados es ilustración, no patrón.

## Resultado del SFT etapa 1 (2026-12-01)
- 1 época sobre FinGPT (76.772 ejemplos) en la RTX 3060: 1 h 35 min, 13,5 ejemplos/s, pérdida final ~0,09. Adaptador en `outputs/sft/stage1` (ignorado por git).
- Sobre los 186 de prueba (nunca usados para entrenar), frente a Claude Sentiment: **58,1 % de exactitud / F1 macro 0,58** (base 54,8 % / 0,52; FinBERT 48 % / 0,41). Frente al profesor: 59,1 % / 0,59.
- Error principal: 31 de 77 neutrales los predice como Bullish (reposts y tickers). La etapa 2, con comentarios de IGC revisados por una persona, es la que debería corregirlo.
- Se evaluó una sola vez sobre el conjunto de prueba; no se ajustó nada mirando esos resultados.

## Presentación para David (2026-12-01)
- `outputs/deck_david/Radar_IGC_David.pptx`: 10 slides con la marca IGC (plantillas Slidesgo: Ultimate Business Loan como base + List Infographics). Se arma con `plan.json` → `armar.py` y `post.py`, que llena las tablas, los pasteles y la gráfica nativa desde `outputs/*.json`.
- Historia: concentración por autor → impacto de los comunicados → alerta del 29-oct → qué ofrece el radar → trabajo de IA → modelo propio en GPU → dolor comercial (small caps) → plan → pedido.
- **Por confirmar:** que las herramientas de audiencia (Meltwater, Cision, Muck Rack) no cuenten personas ni detecten duda con evidencia («No visto» = no aparece en el material público revisado); precios y demanda de un producto para small caps.

## Presentación en inglés para David, versión 2 (2026-12-01)
- `outputs/deck_david/IGC_Investor_Radar_David.pptx`: 6 slides en inglés. Las imágenes son capturas reales del prototipo (`capture.py` con Playwright dentro de `.venv-gpu`); hay gráficas nativas, pasteles con los porcentajes reales y una pirámide del gap comercial.
- Gap: escucha social (volumen y sentimiento) → plataformas de IR (dueños institucionales) → estudios de percepción (institucionales, 1-3 meses) → **percepción minorista diaria, que nadie vende** (por confirmar en demos).
- `outputs/deck_david/gpt_image_prompts.md`: prompts para que GPT genere los mockups (celular con el resumen de las 7:00, tarjeta de comunicados, «¿quién es el mercado?», war room).
- Corregido en el reporte: en el gráfico de alerta los puntos de «piden respuesta» del 29-oct se cortaban (se veían 3 de 5).
- Versión 3 (7 slides): se integraron los mockups de GPT (portada «Who is the market?», tarjeta de comunicados en la slide 4, flujo en la slide 6), todos marcados como «Concept mockup». El war room quedó fuera hasta regenerarlo: su escala (3.000 comentarios/hora) y «Enrollment pace ↓» contradicen los datos. Prompts nuevos 1b (resumen web) y 4b (war room corregido) en `gpt_image_prompts.md`.
- Versión 4 (la vigente): `outputs/deck_david/IGC_Investor_Radar.pptx`, 8 slides armadas sobre la plantilla de PRISM_2.0_Proposal (el estilo que le gustó a David), con logos de IGC, los mockups de GPT y capturas reales del prototipo. Se arma con `plan_prism.json` → `armar.py` → `post_prism.py`. Se quitó «CEOs pay…» porque el público es un CEO.
- Versión 5 (la vigente): `outputs/deck_david/IGC_Investor_Radar_v5.pptx`, 8 slides. De PRISM 2.0 solo se tomaron la portada, el header en degradado y los colores; el contenido sale de la biblioteca (Timeline Infographics + List Infographics). Se arma con `plan_v5.json` → `armar.py` → `post_v5.py`. Los anillos de la slide 2 están dibujados con los porcentajes reales (80/23/67).

## Segunda ronda: más fuentes y datos actualizados (2026-12-02)
**Hecho**
- `src/collect_open.py`: Bluesky (primera página por búsqueda), Mastodon, Reddit, RSS de Google News y Yahoo Finance, SEC EDGAR (presentaciones y cifras XBRL), ClinicalTrials.gov, FINRA (volumen corto) y Europe PMC. Estado por fuente en `data/raw/collect_log.json`.
- `data/social_all.csv`: 205 filas (186 `luis_master` + 19 `bluesky_api`). De los 19, 18 son reposts de noticias y 6 son posteriores al 5-nov; ninguno es una opinión clara. Los etiquetó Claude Code (no hay `ANTHROPIC_API_KEY`); el origen guardado dice 2026-12-01 aunque se hicieron el 2-dic.
- `src/official_update.py` → `outputs/official_update.json` y sección 10 del reporte (`src/report_update.py`).
- Los puntajes y la comparación de modelos se calculan solo sobre los 186 del master.
- Hallazgo: caja de $377k al 30-sep ($331k al 30-jun) y acciones en circulación de 103,4 M a 116,7 M (+12,9 %). El memo cambió: ya no recomienda pedir a Yahoo que corrija la cifra de caja.

**Problemas (no se rodeó ningún bloqueo)**
- StockTwits: el script volvió a recibir 403. Una prueba de disponibilidad con curl recibió 200, pero no se usó ni se guardó: cambiar de cliente sería rodear el bloqueo. Reddit 403, GDELT 429, EDGAR full-text 403.
- Bluesky: una corrida que paginaba recibió 403; se usa solo la primera página. Para `$IGC` hay más resultados sin recolectar.
- Europe PMC: 55 resultados sin revisar, no se usan en el reporte.

**Noviembre, leído en pantalla con la sesión de Gisel (2026-12-02)**
- A pedido de Gisel se leyeron las páginas visibles de StockTwits (96), Yahoo Finance (14) y X (6), del 6-nov al 1-dic, en el navegador integrado. Sin API internas. Reddit quedó bloqueado en ese navegador; Bluesky no se usó.
- `data/raw/browser_nov.csv`, IDs 2001-2116, `origin` = stocktwits_browser / yahoo_browser / x_browser. Las etiquetas las escribió Claude Code. `social_all.csv` tiene ahora 321 filas.
- `src/november.py` → `outputs/november.json`; sección 10 del reporte. Por comentario: −8,9 (n=146) a +38,7 (n=95); un voto por autor: +29,0 a +28,6; sin el autor más activo de noviembre: −2,2 (n=65).
- X: la búsqueda de `$IGC` trae sobre todo un token cripto ajeno y spam; no se guardó. En X la búsqueda puede estar incompleta.
- La comparación no es del todo pareja: el master es una muestra a mano; noviembre es el flujo visible completo de StockTwits.

**Pendiente**
- Revisar los términos de StockTwits, Yahoo y X antes de repetir esta lectura o automatizarla; la vía estable es la licencia.
- Los decks de `outputs/deck_david/` no se actualizaron.
- SFT: no se reentrenó. Candidatos vistos en Hugging Face (sin descargar ni revisar): `ElKulako/stocktwits-emoji` y copias recientes de `TimKoornstra/financial-tweets-sentiment` y `NOSIBLE/financial-sentiment`.
