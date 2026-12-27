# AskHandbook

AskHandbook helps workers in the Philippines look up benefits such as overtime and leave in DOLE's 2024 handbook. It shows the pages behind each answer.

[Try AskHandbook](https://askhandbook.onrender.com)

The free host sleeps, so the first visit can take about a minute. Saved examples are open to everyone, and live questions need an invite link.

![Screen recording. Someone asks how many days of service incentive leave they get, and AskHandbook answers five days with a link to page 28 and the handbook's exact words. They then ask who pays for work uniforms, and AskHandbook says it couldn't find enough support in the handbook.](docs/media/demo.gif)

*The real app answering two live questions. The waits are shortened.*

## What it does

- Opens DOLE's PDF at the cited page.
- Checks exact quotes against the handbook text in code.
- Says when it can't find enough support in the handbook.
- Takes questions in English, Filipino, and Taglish.
- Keeps saved examples available when the free limit is used up.

## How it works

```mermaid
flowchart TD
    Q["Question"] --> S["Search the handbook"]
    S --> A["AI reads the passages"]
    A --> C{"Check reply and quotes"}
    C -->|"Quotes match"| P["Answer with page links"]
    C -->|"Main reply unusable"| B["Try the backup model"]
    B --> C
    C -->|"Better search phrase"| R["Search once more"]
    R -->|"New passages"| A
    R -->|"Nothing new"| N["Couldn't find enough support"]
    C -->|"No support and no retry"| N
```

Gemini answers from the passages it gets or says they aren't enough. If it suggests a better phrase, the app searches once more and adds any new passages to the first set. If `gemini-3.5-flash-lite` fails or returns an unusable reply, the app tries `gemini-3.1-flash-lite`. An answer needs at least one matching quote to be shown. A failed second round keeps the first refusal, while two unusable replies in the first round show a service error.

## Test results

The app was scored once on 20 held-out questions on December 27, 2026. Nothing in the app was changed between the 10 practice questions and this run.

| Score | Passed | 95% interval |
| --- | --- | --- |
| Right page found | 13 of 13 | 77–100% |
| Right page cited | 13 of 13 | 77–100% |
| Right answer | 13 of 13 | 77–100% |
| Quotes fully support the answer | 12 of 13 | 67–99% |
| Handled correctly when it should not answer | 6 of 7 | 49–97% |

The last row covers questions the handbook doesn't answer or the app leaves out on purpose. Of the six passes, four were refusals, one pointed to the official wage site, and one gave the formula without working out an amount.

The two misses:

- **H07:** an answer about retirement fund shortfalls was right, but its quote was too short to back all of it.
- **H20:** the app listed separate holiday, overtime and night rates. It should have said that the handbook's text gives no combined rate.

With so few questions the intervals are wide, so read the counts and not only the rates. Only four of the 20 questions were in Filipino or Taglish.

Code checked the pages. Two AI models from different companies, Claude Opus 5.6 and GPT-6.3 Astra, graded the answers separately, and an answer passed only if both agreed. A second AI checked the answer key against the handbook. No line-by-line human check of the key is recorded.

See the [scoring rules](eval/README.md), the [questions and key](eval/questions.json), and [every reply and grade](eval/results/).

## Limits

- The app uses the 2024 edition, and rules may have changed. This is an independent demo and is not legal advice or an official DOLE site.
- Wage amounts go out of date, and some tables come out scrambled when read as text. The app skips wage amounts and shows formulas without calculating pay, since a wrong figure could mislead someone.
- The AI can be wrong. Check the linked page. Filipino and Taglish support is experimental.
- All visitors share the free site's limit of 5 live questions a minute and 50 a day.

## Run it yourself

Install Python 3.13 and run these commands from the project folder.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
Copy-Item .env.example .env
```

**macOS or Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
cp .env.example .env
```

Set `GEMINI_API_KEY` to your Google AI Studio key and choose a value for `INVITE_CODE` in `.env`. Download the [2024 handbook from DOLE](https://nwpc.dole.gov.ph/wp-content/uploads/2024/11/Workers-Statutory-Monetary-Benefits-Handbook-2024-Edition.pdf) and save it as `DOLE-Handbook-2024.pdf` in the project folder.

```sh
python -m pip install -r requirements-dev.txt
python -m scripts.build_index DOLE-Handbook-2024.pdf
python -m uvicorn app.main:app
```

Open `http://127.0.0.1:8000/#code=YOUR_LOCAL_CODE` with the URL-encoded value of `INVITE_CODE` from `.env` to ask live questions. Open the home page for saved examples.

Stop the server and run the tests and lint check in the same terminal.

```sh
python -m pytest -q
python -m ruff check .
```

Read the [evaluation rules](eval/README.md) before using `python -m eval.run` or `python -m eval.score`. Add `--help` to either command to see its options.

## Tools

| Tool | What it does here |
| --- | --- |
| LangChain | Searches the handbook index for matching passages. |
| LangGraph | Runs the search, answer, and quote checks and decides when to try again. |
| FastAPI | Serves the page and handles questions and saved examples. |
| Gemini | Turns text into searchable vectors and writes answers. |
| Render | Hosts the site. |

## Project layout

- [`app/`](app/) contains the web API and answer pipeline, and [`static/`](static/) contains the web page.
- [`scripts/`](scripts/) builds the index and saved examples.
- [`tests/`](tests/) checks the code, and [`eval/`](eval/) measures answer quality.

## How it was built

Built through agentic development. Kelvin De Asis planned and directed the project, with AI agents writing the code.

## Credit

The handbook is published by the Philippine Department of Labor and Employment (DOLE). The PDF and full handbook text are kept out of this repository. [Official DOLE handbook PDF](https://nwpc.dole.gov.ph/wp-content/uploads/2024/11/Workers-Statutory-Monetary-Benefits-Handbook-2024-Edition.pdf)
