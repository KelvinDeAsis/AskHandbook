# AskHandbook: project brief

Status: idea only. Nothing is built. Planning comes first.

## What it does

AskHandbook answers questions about your own document and shows where each answer came from.

1. You upload a PDF, such as a handbook.
2. You ask a question.
3. The app searches the PDF for the matching parts.
4. An AI writes an answer from those parts.
5. It shows the page number.
6. If the PDF doesn't say, it tells you so.

## Why

- A portfolio project that a hiring team can try from a link.
- Practice with tools that job posts ask for.

## Proposed tools

- LangChain: read and search the PDF.
- LangGraph: search again when results are weak.
- FastAPI: connect the web page to the rest.
- A hosted model API, with a spending limit.

## First version

One PDF at a time, on a public website.

## Still to decide

- Which documents it is for.
- Which model provider and monthly spending limit.
- Where to host it.
- How uploaded files are deleted.
- What test results to measure.
