# Tools and services

## Chosen tools

| Tool | Job | Why we chose it | Cost |
|---|---|---|---|
| LangChain | Reads the PDF and searches it | Job posts ask for it | Free |
| LangGraph | Searches again when results are weak | Job posts ask for it | Free |
| FastAPI | Connects the web page to the pipeline | Job posts ask for it | Free |
| Google Gemini API, free tier | Turns text into searchable form and writes answers | One free service covers both jobs | Free |
| Render, free plan | Hosts the website | Runs Python apps for free | Free |

## Limits to remember

Checked 2026-12-23. Free plans can change.

**Render** ([source](https://render.com/docs/free))
- 512 MB of memory. The app used up to 143 MB in our first test.
- Private files work on the free plan. The handbook index is stored that way, up to 1 MB.
- Sleeps after 15 minutes without visitors. Waking takes about a minute.
- 750 running hours a month.
- Saved files are lost when it restarts.
- Do not add a payment card. With a card on file, extra usage can be billed.
- The site is https://askhandbook.onrender.com. It is updated by hand from `main`, not on every change.
- The first test site is still up under its old address. The two sites share the 750 hours and the same Google account, but each counts its own 50 questions a day.

**Gemini models**
- `gemini-embedding-001` turns text into searchable form.
- `gemini-3.5-flash-lite` writes the answers. `gemini-3.1-flash-lite` is the backup when the first is busy.
- One question makes at most 4 answer calls (2 to each model) and 2 search calls.
- We tried the larger Flash models (3.5 to 3.8) on 2026-12-23. All of them failed four times out of four, because Google's free service was overloaded.

**Gemini free tier** ([pricing](https://aistudio.google.com/docs/pricing), [billing](https://aistudio.google.com/docs/billing))
- Google may use the content sent to it to improve its products. The website must tell visitors.
- Google does not publish the free limits for our three models. Its [limits page](https://aistudio.google.com/docs/rate-limits) says to check them in the account, that they apply to the whole project, and that they are not guaranteed. The day resets at midnight Pacific time, which is 3 or 4 PM in the Philippines.
- On 2026-12-24 we sent 17 short requests at once to each answer model. All worked, and the replies did not state any limit.
- Our limits are 5 questions a minute and 50 a day. **These are cautious estimates, not Google's numbers.** At worst, 5 questions make 10 calls to each model, and 50 make 100. A slow question can make some of its calls in the next minute, so this is a budget, not an exact cap. Change them with `QUESTIONS_PER_MINUTE` and `QUESTIONS_PER_DAY`.
- Do not link a billing account.
- [Google's terms](https://aistudio.google.com/docs/terms) do not allow offering an app on the free tier to users in the European Economic Area, Switzerland or the UK, or an app likely to be used by under-18s.
- Do not send personal or confidential information. Google staff may read what is sent.

## The handbook

[DOLE Handbook on Workers' Statutory Monetary Benefits, 2024 edition](https://nwpc.dole.gov.ph/wp-content/uploads/2024/11/Workers-Statutory-Monetary-Benefits-Handbook-2024-Edition.pdf), from the website of DOLE's National Wages and Productivity Commission.

- This is the newest edition we found. In February 2026, DOLE said the 2025 and 2026 editions were [still being finalized](https://www.foi.gov.ph/agencies/dole/handbook-2026/).
- It has 81 PDF pages and about 21,000 words of selectable text.
- Printed page numbers are 10 behind PDF page numbers. Printed page 1 is PDF page 11, and the last is printed page 66.
- The pay rate tables come out scrambled when read as text. Example: in both the 2023 and 2024 editions, one table lines up "regular holiday" with 300%, but the handbook's own rule says 200%.
- Its notice bars commercial copying without written permission from the Bureau of Working Conditions.

## Considered and rejected

| Service | Reason |
|---|---|
| Hugging Face Spaces | Docker apps now [need a paid plan](https://huggingface.co/docs/hub/spaces-overview) |
| Local model | Render's free plan has too little memory to run one |
| Groq | [Its limits page](https://console.groq.com/docs/rate-limits) showed 100 requests a day, and listed no model for search |
