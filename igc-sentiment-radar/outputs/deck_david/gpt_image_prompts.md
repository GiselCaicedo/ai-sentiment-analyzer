# Prompts para generar el piloto visual con GPT (imágenes)

Cómo usarlos: pega primero el **bloque de estilo**, luego **un** prompt de pantalla por imagen.
Pide formato horizontal 16:9 (o vertical para el celular). Revisa cada imagen: los modelos de imagen
a veces deforman el texto o los números, así que compáralos con las cifras de aquí y repite si hace falta.
En la presentación, marca cada imagen como **"Concept mockup"**.

---

## Bloque de estilo (pegar antes de cada prompt)

> Clean, realistic product UI mockup for a B2B investor-relations SaaS called "Investor Radar".
> Flat, modern, enterprise design, white background, generous spacing, rounded cards with subtle shadows.
> Brand colors only: deep indigo #191585 (primary), red #D9303A (alerts and the key number), purple #5C2299,
> lavender #ACACC6 and light lavender #E9EBF5 for cards, gray #767676 for secondary text.
> Sans-serif font (like Inter or Arial). Large, legible numbers; short labels; no lorem ipsum.
> No real people's photos, no third-party logos, no real social-media usernames: authors are shown as
> "Author A", "Author B". Small label in a corner: "Concept mockup".

---

## 1 · El resumen diario del CEO en el celular (07:00)

> A smartphone screen (iPhone-style frame, front view, slight perspective) showing a morning push
> briefing titled "IGC · Investor Radar · Oct 29, 07:00". Top: a red badge "ALERT". Below, three
> stacked cards:
> Card 1 "Volume": big red number "14×" with caption "normal investor chatter".
> Card 2 "What they ask": "5 investors asked the company to respond" and two short quotes in italics:
> "NO word from our company" — Author A; "Bad results coming?" — Author E.
> Card 3 "Who is talking": a small horizontal bar showing "21 people, 35 comments".
> Bottom button in indigo: "Open briefing for IR & counsel". Calm, executive, readable at a glance.

## 2 · La tarjeta de impacto de un comunicado (72 h)

> A desktop dashboard screen titled "Press release scorecard · first 72 hours". Three columns comparing
> releases: "CALMA enrollment", "PRISM AI platform", "Canadian patent".
> For each column show: "Reposts" (3 / 21 / 1) as lavender bars, "Investors discussing it" (3 / 2 / 2)
> as red bars, "Net opinion" (+40 in indigo / −68 in red / −20 in red), "Price, 3 days" (−3.6% / −10.7% / 0%).
> A highlighted insight box at the top in light lavender: "Reach is not resonance: PRISM was reposted 21
> times but only 2 investors discussed it." A small line chart of daily share price at the bottom.

## 3 · "¿Quién es el mercado?" — personas, no posts

> A desktop analytics screen titled "Who is the market?". Left: a huge number "−2.8" in red labeled
> "Sentiment, every post counts", and next to it a huge number "+63.3" in indigo labeled
> "Without 2 loudest accounts". Center: a bubble chart of authors where bubble size = number of posts;
> one very large red bubble "Author A · 43 posts", one large red bubble "Author C · 13", one large indigo
> bubble "Author B · 22", and many small indigo and gray bubbles. Right: a toggle list of authors with
> switches, one switched off ("Author A"). Caption at the bottom: "2 people wrote 45 of 56 negative posts".

## 4 · Modo "war room" el día del resultado de CALMA

> A large wall-screen / control-room dashboard titled "CALMA readout day · live". Dark indigo header bar,
> white panels. Panels: (1) a live line chart of comments per hour with a vertical red marker "Topline
> released 07:00"; (2) "Top questions right now" — a ranked list of 5 short questions such as
> "When is the full data?", "Is the safety profile clean?", "Will there be dilution?", each with a count;
> (3) "Narratives growing" with up/down arrows; (4) a small panel "Safety flags → safety team: 0";
> (5) "Same text, different accounts: 2 clusters". A badge in the corner: "Informs people · never posts".
> Professional, calm, high information density but legible.

## 5 (opcional) · El flujo del servicio en una imagen

> A clean horizontal flow diagram on white background with four rounded steps connected by arrows:
> "Collect" (icons of newswire, email, social, price chart) → "Understand" (icon of a document with a
> highlighted quote) → "Decide — a person" (icon of a person at a desk, highlighted in red) → "Learn"
> (icon of a loop arrow). Under the flow, three small output cards: "07:00 digest", "72 h release
> scorecard", "Alert to IR & counsel". Brand colors, flat icons, no extra text.

---

### Números que deben aparecer tal cual (fuente: outputs/*.json)
- 45 de 56 comentarios negativos los escriben 2 autores; −2,8 con todos y +63,3 sin ellos.
- 29-oct: 35 comentarios, 14 veces lo normal, 5 piden respuesta a la empresa, mínimo intradía $0,08.
- PRISM: 21 reposts, 2 de 30 opiniones sobre el comunicado, sentimiento neto −68, precio −10,7 % en 3 días.
- Inscripción completa de CALMA: 3 reposts, sentimiento neto +40.
- La pantalla 4 (war room) es un **concepto a futuro**: sus preguntas son ejemplos, no datos reales.

---

## 1b · El resumen diario en formato WEB (reemplaza al del celular)

> A desktop web app screen (browser window frame, 16:9) of "Investor Radar", page titled
> "Daily briefing · Oct 29 · 07:00". Left sidebar in deep indigo with menu items: "Daily briefing"
> (selected), "Release scorecards", "Who is the market", "Alerts". Main area, top row: a red "ALERT" pill
> and three KPI cards: "14× normal volume" (big red number), "5 asked the company to respond"
> (big indigo number), "21 people · 35 comments" (indigo). Middle: a card "What investors are asking"
> with three rows, each with a small tag and a short quote in italics: [escalate] "NO word from our
> company" — Author A · Yahoo; [escalate] "Bad results coming?" — Author E · StockTwits;
> [same text, 2 accounts] "someone other than any of us knows something". Right column: card
> "Suggested next step — for a person to decide": "IR + counsel: decide whether a holding statement is
> appropriate". Small card below it: "Safety flags: 0". Clean, executive, readable at a glance.

## 4b · War room CORREGIDO (escala realista de IGC)

Cambios frente a la versión anterior: el eje va de 0 a 60 comentarios por hora (IGC tuvo 35 en todo su
peor día) y se quita "Enrollment pace", porque la inscripción de CALMA ya terminó.

> Same layout as before: "CALMA readout day · live", badges "Future concept · illustrative data" and
> "Informs people · never posts". Panel "Comments per hour": y-axis 0 to 60, a flat line around 2-3 per
> hour that jumps to about 45 per hour right after a vertical red marker "Topline released 07:00", then
> eases to about 20. Panel "Top questions right now" with counts: "When is the full data?" 12,
> "Is the safety profile clean?" 9, "Will there be dilution?" 7, "What was the primary endpoint?" 5,
> "When is the investor call?" 3. Panel "Narratives growing": "Full data timing ↑", "Cash runway ↑",
> "Safety questions ↑". Panel "Safety flags → safety team: 0". Panel "Same text, different accounts: 2 clusters".
