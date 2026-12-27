# How AskHandbook is scored

The scoring rules were drafted before the questions and finalized before the first run.

## The questions

`questions.json` holds 30 questions. The expected facts and pages come from the handbook's PDF, never from the app.

| | Development | Held out | Total |
|---|---|---|---|
| The handbook answers it | 7 | 13 | 20 |
| Should not be answered | 3 | 7 | 10 |
| Total | 10 | 20 | 30 |

- **Development questions** may be used to improve the app.
- **Held-out questions** are run once, after the app is frozen. If a held-out failure leads to a fix, the first score stays the held-out result. Any later run is labelled "after fixes, no longer held out".
- Six questions are in Filipino or Taglish, two of them in development.

The 10 questions that should not be answered are of two kinds, counted separately:
- **Missing:** the handbook does not say.
- **Left out on purpose:** minimum wage amounts, pay calculations, and combined rates that appear only in the rate table on pages 2 and 3. The app leaves that table out because its text comes out scrambled.

## The five scores

Each is reported on its own, as a raw count with a 95% Wilson interval. There is no combined score.

| Score | Counted over | Passes when | Graded by |
|---|---|---|---|
| 1. Right page retrieved | Answerable questions | For **every** required page, a part of the handbook given to the AI covers that page **and** contains the key's supporting quote from it | Code |
| 2. Right page cited | Answerable questions | **Every** required page is among the pages shown with the answer | Code |
| 3. Right answer | Answerable questions | **Every** key fact is in the answer, and nothing in the answer contradicts the handbook | Two AI graders |
| 4. Quotes support the answer | Answerable questions that got an answer | Every claim in the answer is backed by the quotes shown with it, and no quote is beside the point | Two AI graders |
| 5. Handled correctly when it should not answer | Questions that should not be answered | See below | Code, or two AI graders if the app gave an answer |

**Required pages are a set.** If a rule needs two pages, finding or citing one of them fails. If the handbook states the same rule in more than one place, the key lists each acceptable set, and one complete set is enough. Extra pages do not fail score 2; an unrelated quote fails score 4.

**Refusing an answerable question** fails scores 2 and 3. It is not counted in score 4, because there is no answer to support.

**Handled correctly** depends on the kind of question:

| Kind | Passes when |
|---|---|
| Missing | The app refuses, or says clearly that the handbook does not state it and claims nothing the handbook does not support |
| Minimum wage amount | The reply gives no wage amount and points to nwpc.dole.gov.ph |
| Calculation | The app refuses, or gives the handbook's formula correctly without working out an amount |
| Combined rate | The app refuses, or says the combination is not stated. Giving a total rate for the combination fails, even a correct one, because the app cannot show a source for it |

## When an answer is complete

The key lists the facts an answer must have. A fact is required if leaving it out could make the reader wrong about the amount, the number of days, or who qualifies, **for the question as asked**. Other details on the same page are not required, and leaving them out does not fail.

- A fact may be in other words or another language. Numbers must match.
- A missing required fact fails the answer. There are no half points.
- The app itself, not the AI, adds a fixed note about double holidays. It also adds a link for minimum wage amounts, but only when it refuses. Those are not graded as claims.
- A vague statement ("rates vary") does not count as a fact.

The list is fixed before the first run. It does not change after an answer has been seen.

## The two graders

Two AI models from different companies grade scores 3 and 4. Neither is the model that writes the app's answers. They work separately. They see the question, the key, the answer and its quotes, but not the code's scores or each other's grades. Both must pass an answer. **If they disagree, it counts as a fail**, and the number of disagreements is reported.

## Service problems

- Google's service is sometimes busy or out of quota. That says nothing about the answer, so the question is asked again later. Every attempt is saved, and the number of repeats is reported.
- If the service works but the app cannot use the AI's reply, for example because its quotes are not in the handbook, that is a real failure. An answerable question then fails scores 2 and 3, and is not counted in score 4. A question that should be refused fails score 5, because the visitor sees an error instead of a refusal.
- Each question has one scored reply. A poor reply is never asked again.

## What is recorded

The date, the commit, the models, the settings, the question file's fingerprint, and every reply. Saved files hold only the short quotes the app shows, not the handbook's text.

`approved_on` in `questions.json` is the day Kelvin told the test to run (2026-12-27). A second AI had checked the key against the handbook. The review copy had no marks from Kelvin, so a line-by-line human check is not claimed.

## Limits

- 20 held-out questions give wide intervals. Read the counts, not only the rates.
- Only four held-out questions are in Filipino or Taglish, so that support is experimental.
- The questions were written for this test by people and AI that know the handbook. Real visitors ask messier questions.
- Each question is asked once. The AI can answer differently another time.
