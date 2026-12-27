# How AskHandbook works

AskHandbook is a free web page that answers questions about one handbook: the 2024 DOLE Handbook on Workers' Statutory Monetary Benefits. Each answer shows the pages it came from, so readers can check it. When the app cannot find enough support in the handbook, it says so.

The website is https://askhandbook.onrender.com. It sleeps when nobody uses it, so the first visit can take about a minute.

It is a small example of a RAG system built with LangChain, LangGraph and FastAPI. RAG means the app finds the right parts of a document first, and then an AI writes an answer from those parts only.

## What happens when someone asks a question

1. The visitor types a question in English, Filipino or Taglish.
2. FastAPI receives it and checks the invite code, the question's length, and the shared limits: 5 questions a minute and 50 a day.
3. LangChain searches the handbook for the parts that match the question.
4. Gemini, Google's AI, reads those parts and writes an answer, or says they are not enough.
5. If they are not enough, Gemini can suggest a better search phrase. If it does, LangGraph searches once more. If that finds new parts, Gemini reads the old and new ones together. The page says that the app searched twice.
6. The app checks that the sources are real, then shows the answer with page links. It adds a note that the answer comes from the 2024 edition, with a link to DOLE's newer labor advisories.

The example questions skip all of this. Their answers were made earlier by the same steps and saved in a file, so they open at once, without an invite, even when the limit is used up or the AI is down. The page marks them as saved.

## Progress

| Step | What gets built | Status |
|---|---|---|
| 1 | Ask a question and get an answer with page links | Done |
| 2 | Search again on weak results, and say when support is missing | Done |
| 3a | Easier page: example questions, calm colors, invite link | Done |
| 3b | Usage limits and saved example answers | Done |
| 4 | Test with 30 questions, and the README | Done |
| 5 | Public website and a 30-second recording | Done |

## Choices and reasons

**One handbook and no uploads.** This keeps the demo easy to test, and there are no strangers' files to store.

**No pay or wage tables.** Wage amounts go out of date. When read as text, one table came out scrambled and showed the wrong holiday rate. The written rules cover the main rates.

**Formulas, but no calculations.** A wrong pay figure could mislead someone.

**Live questions need an invite link.** Google's free plan cannot be offered to users in the European Economic Area, Switzerland or the UK, or in apps that people under 18 are likely to use. Everyone can read the saved examples.

**One shared limit, not one per visitor.** All live questions use the same free Google account, so one count protects it. Counting per visitor would mean keeping data about people. The count is kept in memory, so it starts again when the site restarts. Google's own limit is the backstop.

**Saved answers are real answers.** A script asks the example questions and saves what the app says. Nobody writes them by hand. Tests check that every saved quote is in the handbook.

**The app adds the note about newer rules, not the AI.** The AI could forget it. Code does not.

**The handbook's full text stays off GitHub.** Its notice bars commercial copying without permission. The app credits DOLE, shows short quotes and links to the official PDF.

**Only one extra search.** Each search and answer uses up the free daily limit, and the visitor is waiting. If the second try fails for any reason, the visitor gets the plain "not enough support" message.

## Words to know

| Word | Meaning |
|---|---|
| RAG | Find the right parts of a document, then answer from them |
| Chunk | A short piece of the handbook that can be searched |
| Embedding | A list of numbers that stands for the meaning of a text |
| Index | The saved chunks and their embeddings |
| Pull request | A set of code changes, checked before it joins the project |
| Held-out question | A test question kept aside until the app is finished |
