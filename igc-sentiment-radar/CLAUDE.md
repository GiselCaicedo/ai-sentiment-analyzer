# IGC Sentiment Radar — instrucciones para Claude Code

## Contexto
Trabajo para IGC Pharma (NYSE American: IGC; CEO Ram Mukunda). Ram pidió que un agente lea lo que se dice en redes sobre IGC y dé una medida del sentimiento. **Mañana (miércoles 2 de diciembre de 2026) presento resultados en la reunión de producto.** El objetivo de esta noche es tener resultados reales e interesantes sobre los datos, no un sistema perfecto.

IGC está a la espera del resultado (topline) de su ensayo de fase 2 CALMA (IGC-AD1 para agitación en Alzheimer), previsto para diciembre de 2026 o enero de 2027. Por eso el sentimiento de los inversionistas importa ahora.

La metodología completa está en este documento (léelo como referencia de diseño):
https://claude.ai/artifact/1iYPGPCujpyLhc6h8npRJ7

## Datos que ya tengo (carpeta `data/`)
- `social_master_sep28_nov5.csv`: 186 comentarios de StockTwits (103), Yahoo Finance (60), X (22) y Reddit (1), del 2026-09-28 al 2026-11-05. Los recopiló Luis Castro.
  Columnas: ID, Date, Week Start (Mon), Medium, User, Type, Platform Tag, Comment, Claude Sentiment, Confidence, Rationale, Link.
  `Claude Sentiment` fue etiquetado por un LLM. **No es oro humano todavía.** Úsalo como conjunto de evaluación provisional.
- `email_metrics.csv`: aperturas y clics por audiencia de los correos de comunicados de prensa (semanas del 28 de septiembre y del 12 de octubre).

Hallazgos ya verificados (reprodúcelos en el reporte):
- 45 de los 56 comentarios bajistas son de 2 autores (`spencerhyman` y `_jaydub_`). Puntaje (alcistas − bajistas) / (alcistas + bajistas) × 100: −2,8 con todos; +63,3 sin esos dos; un voto por autor: 20 alcistas y 10 bajistas.
- De 54 comentarios con etiqueta «Bullish» en StockTwits, 20 son neutrales al leer el texto.
- 23 comentarios mencionan IA; 22 son neutrales (reposts de comunicados).

## Tarea 1 — Conseguir más datos (primero, con un límite de tiempo de ~1 hora)
Objetivo: ampliar la base más allá del 5 de noviembre (hasta hoy) y, si se puede, hacia atrás.
1. **StockTwits** (fuente principal; ahí está la conversación de inversionistas): intenta el stream público del símbolo, `https://api.stocktwits.com/api/2/streams/symbol/IGC.json`, paginando con el parámetro `max` (ID del mensaje más antiguo). Guarda id, fecha, usuario, texto y la etiqueta Bullish/Bearish del usuario si existe. Respeta los límites de uso (pausas entre llamadas) y los términos del sitio. Si el endpoint no responde o lo bloquea, no intentes rodearlo: anótalo y sigue.
2. **Reddit**: busca "IGC Pharma" y "$IGC" con el JSON público (`https://www.reddit.com/search.json?q=...`). Hay poco volumen; no inviertas mucho tiempo.
3. **Noticias y comunicados**: comunicados de IGC (ACCESS Newswire, investor.igcpharma.com) desde septiembre de 2026, con fecha y titular. Sirven para marcar eventos en la línea de tiempo.
4. **Precio diario de IGC** (yfinance) desde septiembre de 2026: cierre y volumen.
5. **X**: no hay acceso a la API. No hacer scraping. Usa solo lo que ya está en el CSV.
Une todo en `data/social_all.csv` con el mismo esquema que el master, deduplicando por texto + usuario + fecha. Marca la fuente de cada fila (`origin`: luis_master / stocktwits_api / reddit_api).
Si el volumen nuevo es pequeño, sigue con lo que haya. **El análisis importa más que el volumen.**

## Tarea 2 — Pipeline de análisis (la arquitectura de la metodología, versión MVP)
Estructura sugerida: `src/` con un módulo por paso, `outputs/` para resultados, `notebooks/` opcional.

1. **Limpieza**: quitar duplicados y casi duplicados (similitud de embeddings > 0,95), marcar reposts de comunicados y posts sin texto.
2. **Etiquetado con LLM (profesor)** usando este esquema JSON por comentario:
   `tema` (eficacia clínica CALMA, seguridad, caja/dilución, precio/trading, regulación, plataformas de IA, gestión, otro) · `quien_habla` (empresa, medio/agregador, inversionista minorista, analista, otro) · `polaridad` (−2..+2) · `duda` (ninguna, implícita, explícita) · `ironia` (sí/no) · `evidencia` (frase exacta del texto) · `accion_sugerida` (ninguna, aclarar, reforzar, corregir dato, escalar).
   Usa la API de Anthropic con la clave de la variable de entorno `ANTHROPIC_API_KEY` (no escribas claves en el código). Temperatura 0 y salida JSON validada. Si `langextract` funciona con el proveedor disponible, úsalo para ligar `evidencia` a su posición en el texto; si no, verifica que `evidencia` sea una subcadena del comentario.
3. **Comparación con modelos ya entrenados de Hugging Face** sobre los mismos comentarios:
   - `yiyanghkust/finbert-tone` (tono financiero, 3 clases)
   - `zhayunduo/roberta-base-stocktwits-finetuned` (alcista/bajista; ver su preprocesamiento en la model card)
   - `ChrisLiewJY/BERTweet-Hedge` (hedging/duda)
   - `cardiffnlp/twitter-roberta-base-irony` (ironía)
   Reporta el acuerdo de cada uno con `Claude Sentiment` (exactitud y F1 macro) y con tu etiquetado. **El mensaje clave: los modelos de 3 clases no capturan la duda ni la concentración por autor.**
4. **Agregación por autor**: puntaje por comentario, por autor (un voto por autor) y ponderado (cada autor pesa 1 / número de sus comentarios). Lista de autores más activos con su sesgo. Muestra cómo cambia la conclusión.
5. **Narrativas en el tiempo**: BERTopic sobre los comentarios (con representación por LLM si hay tiempo), `topics_over_time` por semana y detección de puntos de cambio (librería `ruptures`) en el puntaje semanal y por tema. Marca en la línea de tiempo los comunicados de IGC y el precio/volumen.
6. **Debate entre agentes (memo para Ram)**: tres llamadas al LLM con roles (agente optimista, agente escéptico, jefe de comunicaciones), al estilo de TradingAgents pero sin lógica de trading. Solo pueden citar comentarios reales por ID. El jefe de comunicaciones escribe un memo de una página: qué dicen los inversionistas, qué tan fuerte es la señal (teniendo en cuenta la concentración por autor), qué hacer antes del resultado de CALMA. Es una recomendación para una persona, nunca una acción automática.

## Tarea 3 — Entregables para mañana (prioridad en este orden)
1. `outputs/report.html`: reporte autocontenido para presentar, en inglés (Ram trabaja en inglés). Secciones: hallazgo principal (concentración por autor) · sentimiento semanal por medio con eventos y precio · temas y duda implícita · comparación con modelos estándar · ejemplos de comentarios con la evidencia resaltada · memo de los agentes · limitaciones (pocos datos, etiquetas de LLM sin validar, cobertura incompleta por semana).
2. `outputs/labeled_comments.csv` con todas las etiquetas.
3. `outputs/memo_for_ram.md`.
4. Opcional, si sobra tiempo: una app Streamlit (`app.py`) con los mismos paneles.
5. Opcional: script `src/sft/` preparado (no ejecutar esta noche) para SFT con LoRA usando el dataset público `FinGPT/fingpt-sentiment-train` y luego los comentarios de IGC; los 186 del master se reservan como prueba y nunca se usan para entrenar.

## Reglas
- No inventes datos ni cifras: todo número del reporte sale de los datos y es reproducible con el código.
- Indica siempre el tamaño de la muestra al lado de cada porcentaje o puntaje.
- Anonimiza los nombres de usuario en el reporte para Ram (por ejemplo, «Autor A», «Autor B»), salvo las cuentas de la empresa o de medios.
- IGC cotiza en bolsa: nada de recomendaciones de compra o venta de acciones.
- Al terminar cada tarea, deja un resumen corto en `PROGRESS.md` con lo hecho, lo pendiente y los problemas.
