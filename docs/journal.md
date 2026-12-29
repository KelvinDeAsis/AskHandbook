# Project journal

Newest entry first.

## 2026-12-30: Tests run on GitHub

**Done**
- Added a GitHub workflow that runs the tests and the lint check on every pull request and on every change to `main`. Before, they only ran on a computer at home.
- It uses fake models like the tests always have, so it needs no API key.

**Known problems**
- One test is skipped on GitHub. It compares the saved examples with the handbook's text, which is kept off GitHub, so it still has to run at home.

## 2026-12-28: Step 5, the final website and the recording

**Done**
- Made a new free Render site with the project's name: https://askhandbook.onrender.com. It has the same settings as the first test site, which stays up for now because older links point to it.
- Checked the new site in Chrome at phone and desktop width, using only the keyboard for the examples and the live questions. Saved examples open without an invite, and the server refuses questions without a valid one. The limit and failure messages were tested with made-up replies.
- Asked live questions there. One about service incentive leave got the right page. One about work uniforms, which the handbook does not cover, was refused.
- Added a 30-second recording to the README. It shows the real app on a computer at home, answering one question and refusing another. The waits are shortened.
- Renamed one score so that every file calls it "Handled correctly when it should not answer". No score changed.

**Problems and fixes**
- The recording is an animated GIF, because a GIF saved in the project plays by itself in the README.
- In an earlier take, the answer added a formula that its quote did not show. The question was changed to one that a single quote can back up.

## 2026-12-27: Step 4, the scored test and the README

**Done**
- Drafted the scoring rules, then wrote 30 questions with an answer key. The rules were final before the first run. Ten are for practice and 20 were held out.
- Ran the 10 practice questions, changed nothing in the app, then ran the 20 held-out questions once. The main model was unavailable (error 503) on one held-out question. The backup answered it, and no question needed repeating.
- Two AI models from different companies graded the answers without seeing each other's grades. They agreed on every score.
- Held-out results: right page 13 of 13, right answer 13 of 13, quotes fully support the answer 12 of 13, questions the app should not answer handled correctly 6 of 7.
- Wrote the README with the results and both misses.
- Fixed the test runner after the run: a bad reply from the backup model now counts as a failure even when the main model's daily quota is used up. This never happened in the saved runs, so no score changed.

**Known problems**
- One answer was right, but its quote was too short to back all of it. The same happened on one practice question.
- Asked for a combined holiday, overtime and night rate, the app listed the separate rates and did not say that the combined rate is not stated.
- A fix can no longer be scored on these 20 questions as held out.
- A second AI checked the answer key. No line-by-line human check is recorded.

## 2026-12-24: Step 3b, question limits and saved answers

**Done**
- Added one shared limit for live questions: 5 a minute and 50 a day. At the limit, the page says when to try again and points to the saved examples.
- The example questions now open saved answers at once. Anyone can read them without an invite, even when the limit is used up or the AI is down.
- The six examples include a Taglish question and one the handbook does not answer.
- Every answer now links to DOLE's labor advisories for rules newer than the 2024 edition.
- Visitors without an invite see the examples and a line saying that live questions need an invite link. Before, they saw a question box that refused them.
- Added a small icon for the browser tab.
- Tested the real app with a stand-in AI in Chrome: phone and desktop width, light and dark mode, by keyboard, with and without an invite, at the limit, and with the AI down. An automatic accessibility check found no problems.

**Problems and fixes**
- Google does not publish the free limits for our models, and its replies do not state them. We chose cautious numbers and made them settings.
- On a slow connection, the examples could load after an answer and push it off a phone screen. The page now scrolls back to it.
- A first test of many questions at once passed even with the safety lock removed, so it proved nothing. The new test fails without the lock.
- DOLE's site shows a robot check to automated browsers. The link opens normally in ordinary Chrome.

## 2026-12-24: Step 3a, an easier page

**Done**
- Added four example questions for people who do not know what to ask. Tapping one puts it in the box.
- Changed the colors to calm versions of the blue, red and gold on the handbook cover.
- Moved the exact quote behind "Show the handbook's exact words", so the answer is easier to read.
- Added "This is not an official DOLE website".
- Tested every state of the page in Chrome with made-up replies: phone and desktop width, light and dark mode, and by keyboard. An automatic accessibility check found no problems.
- Asked the example questions live.

**Problems and fixes**
- An invite link pasted while the page was already open was ignored until a reload. The page now reads it right away.
- On a phone, the answer appeared below the screen, so it looked as if nothing had happened. The page now scrolls to it.
- Someone could pick another example while waiting, and the first answer then appeared under the wrong question. The question is now locked until the answer arrives.
- A very long answer was shown from its end, and a link pasted while waiting still got the "needs a valid invite link" message. Both are fixed.
- "How is overtime pay computed?" got a vague answer: "rates vary according to the day". The example now asks about a regular workday, and the answer gives the 25% rate and the formula.

## 2026-12-24: New name

- Renamed the project from CiteWise to AskHandbook, because the new name says what people do with it.

## 2026-12-24: Step 2, search again when results are weak

**Done**
- When the AI says the handbook parts are not enough, the app now searches once more with the AI's better search phrase, then asks again.
- The AI sees the parts from both searches, so it does not lose what the first one found.
- The page tells the visitor when the app searched twice, in English or Filipino.
- Counted the most calls one question can make: 4 to the answer models (2 each) and 2 to the search model. Step 3 sets its limits from this.

**Does the second search help?** Yes, but it is rarely needed.
- We tried about 80 questions on the search alone. It usually found the right part the first time, even with slang or Filipino.
- We then asked 8 live questions: 6 chosen because the first search missed, and 2 the handbook does not cover.
- On 4 of the 6, the AI said the parts were not enough. The second search led to an answer for 3 of them: 2 in English and 1 in Filipino. The fourth, in Filipino, was still refused.
- On the other 2, the AI answered from what it had, so there was no second search. One of those answers, on the days for each kind of leave, left out maternity leave and special leave for women.
- Both questions the handbook does not cover were still refused after the second search.
- We asked those 4 questions again, for 17 runs in total. In 14 runs the AI said the parts were not enough, and the second search then led to an answer 11 times. In the other 3 runs the AI gave a real quote that did not quite answer the question, so there was no second search.
- This is a small, hand-picked set. Step 4 measures it properly.

**Problems and fixes**
- A second search only starts when the AI admits it lacks support. It cannot catch an answer that sounds complete but is not.
- Google also limits questions per minute. After about 15 calls in a row, the main model refused for a short time and the backup answered.
- A question can now take about 100 seconds in the worst case, so the page waits 110 seconds instead of 60. The live questions with two searches took 3 to 18 seconds.

## 2026-12-23: Step 1, ask a question and get an answer with pages

**Done**
- Split the handbook into 133 searchable pieces, usually one per section, each with its page numbers and footnotes. Left out the scrambled tables and peso examples.
- Built the search and answer steps with LangChain and LangGraph, and the web service with FastAPI.
- Tested with real questions in English, Filipino and Taglish.
- Made the web page and tested it in Chrome at phone width. The page link opened DOLE's PDF at the right page.
- Measured memory: 162 MB with five questions at once. The free website allows 512 MB.
- Put a test copy on Render's free plan. The private handbook index loads there, questions without the invite code are refused, and memory peaked at 143 MB.
- Audited the work twice and fixed the problems found.

**Problems and fixes**
- Even with a backup, both free models are sometimes busy at once. The page then asks the visitor to try again.
- The larger free Gemini models were too busy to answer. We switched to a lighter model and added a backup.
- The first version answered Filipino questions in English. The model must now name the question's language before it answers.
- The handbook's PDF drops the multiplication sign in four overtime formulas, which led to an incomplete formula in one test answer. We put the signs back, using the handbook's own rate table on page 2 as proof.
- An audit found that the app could show a page that did not support the answer. The app now checks that the quoted sentence is really on the page it cites.
- The handbook contradicts itself on double holiday pay: its words say 200% and its formula says 300%. The AI did not point this out reliably, so the app adds a fixed note to every answer that cites that section.

## 2026-12-23: Planning

**Done**
- Read the brief and agreed on the goal: a free RAG demo to show hiring teams. RAG means the app finds the right parts of a document first, then an AI answers from them.
- Checked the free plans of Hugging Face, Groq, Render and Gemini. Hugging Face and Groq were dropped. See [Tools and services](tools.md).
- Settled the first set of decisions.
- Created this documentation folder.
- Looked at running a local model. Rejected, because the free website is too small for one.
- Chose the balanced build size and drafted the build plan.
- Reviewed the spec, checked Google's terms and corrected the spec.
- Switched to a DOLE handbook, because it suits visitors in the Philippines. Checked the 2023 edition for text and reuse terms.
- Updated the spec for the DOLE handbook and reviewed it again.
- Reviewed the plan until there were no objections. Main changes: keep the handbook text off GitHub, drop the pay tables, and cite both pages when a rule spans two.
- Approved the plan.
- Downloaded the official 2024 handbook and checked its text, page numbers and reuse notice. All passed.
- Made the Word project guide.
