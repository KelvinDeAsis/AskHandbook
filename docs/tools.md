# Tools and services

Everything here is planned. Nothing is installed and no accounts are set up yet.

## In use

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
- 512 MB of memory.
- Sleeps after 15 minutes without visitors. Waking takes about a minute.
- 750 running hours a month.
- Saved files are lost when it restarts.
- Do not add a payment card. With a card on file, extra usage can be billed.

**Gemini free tier** ([pricing](https://aistudio.google.com/docs/pricing), [billing](https://aistudio.google.com/docs/billing))
- Google may use the content sent to it to improve its products. The website must tell visitors.
- We did not find the daily limit for the main models. Check it in the account.
- Do not link a billing account.
- [Google's terms](https://aistudio.google.com/docs/terms) do not allow offering an app on the free tier to users in the European Economic Area, Switzerland or the UK, or an app likely to be used by under-18s.
- Do not send personal or confidential information. Google staff may read what is sent.

## The handbook

[DOLE Handbook on Workers' Statutory Monetary Benefits, 2024 edition](https://bwc.dole.gov.ph/wp-content/uploads/2024/10/Workers-Statutory-Monetary-Benefits-Handbook-2024-Edition.pdf)

- This is the newest edition we found. In February 2026, DOLE said the 2025 and 2026 editions were [still being finalized](https://www.foi.gov.ph/agencies/dole/handbook-2026/). Look again before the build.
- We have not opened the 2024 file yet. DOLE's site blocks automated downloads.
- We checked a [copy of the 2023 edition](https://library.laborlaw.ph/wp-content/uploads/2023/10/2023-Handbook-on-Workers-Statutory-Benefits.pdf) instead: 80 pages, about 20,000 words, selectable text.
- In the 2023 copy, the wage tables and a pay rate table come out scrambled when read as text. Example: the pay rate table lines up "regular holiday" with 300%, but the handbook's own rule says 200%.
- Its notice bars commercial copying without written permission from the Bureau of Working Conditions.

## Considered and rejected

| Service | Reason |
|---|---|
| Hugging Face Spaces | Docker apps now [need a paid plan](https://huggingface.co/docs/hub/spaces-overview) |
| Local model | Render's free plan has too little memory to run one |
| Groq | [Its limits page](https://console.groq.com/docs/rate-limits) showed 100 requests a day, and listed no model for search |
