# Project journal

Newest entry first.

## 2026-12-23: Step 1, ask a question and get an answer with pages

**Done**
- Split the handbook into 133 searchable pieces, usually one per section, each with its page numbers and footnotes. Left out the scrambled tables and peso examples.
- Built the search and answer steps with LangChain and LangGraph, and the web service with FastAPI.
- Tested with real questions in English, Filipino and Taglish.
- Made the web page and tested it in Chrome at phone width. The page link opened DOLE's PDF at the right page.
- Measured memory: 162 MB with five questions at once. The free website allows 512 MB.
- Put a test copy on Render's free plan. The private handbook index loads there, questions without the invite code are refused, and memory peaked at 143 MB.
- Had another AI model audit the work twice, and fixed what it found.

**Problems and fixes**
- Even with a backup, both free models are sometimes busy at once. The page then asks the visitor to try again.
- The larger free Gemini models were too busy to answer. We switched to a lighter model and added a backup.
- The first version answered Filipino questions in English. The model must now name the question's language before it answers.
- The handbook's PDF drops the multiplication sign in four overtime formulas, which led to an incomplete formula in one test answer. We put the signs back, using the handbook's own rate table on page 2 as proof.
- An audit by another AI model found that the app could show a page that did not support the answer. The app now checks that the quoted sentence is really on the page it cites.
- The handbook contradicts itself on double holiday pay: its words say 200% and its formula says 300%. The AI did not point this out reliably, so the app adds a fixed note to every answer that cites that section.

## 2026-12-23: Planning

**Done**
- Read the brief and agreed on the goal: a free RAG demo to show hiring teams. RAG means the app finds the right parts of a document first, then an AI answers from them.
- Checked the free plans of Hugging Face, Groq, Render and Gemini. Hugging Face and Groq were dropped. See [Tools and services](tools.md).
- Settled the first set of decisions.
- Created this documentation folder.
- Looked at running a local model. Rejected, because the free website is too small for one.
- Chose the balanced build size and drafted the build plan.
- Had a second AI model review the spec, then checked Google's terms and corrected the spec.
- Switched to a DOLE handbook, because it suits visitors in the Philippines. Checked the 2023 edition for text and reuse terms.
- Updated the spec for the DOLE handbook and asked for another second opinion.
- Discussed the plan with a second AI model until neither side had objections. Main changes: keep the handbook text off GitHub, drop the pay tables, and cite both pages when a rule spans two.
- Approved the plan.
- Downloaded the official 2024 handbook and checked its text, page numbers and reuse notice. All passed.
- Made the Word project guide.
