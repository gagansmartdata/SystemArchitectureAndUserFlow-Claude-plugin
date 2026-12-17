# Solution Docs

Creates two kinds of client-ready PDF documents in one consistent style: a numbered visual on top, and a plain-language, point-by-point explanation below.

## Skills

| Skill | What it makes | Say something like |
|-------|---------------|--------------------|
| System Architecture | One-sheet architecture diagram (people and apps, shared platform, data, outside services) with numbered flows, then "How it works, point by point" | "Create a system architecture for this project" |
| User Journey | Visual journey of numbered step cards grouped into stages and coloured by who does the step, then "The journey, step by step" | "Create the patient user journey for this project" |

## How it works

1. Share any project material (proposal, feature list, notes). Claude reads it first.
2. Claude asks only for what is missing, and suggests an answer for each question.
3. Claude shows a short outline for approval.
4. Claude builds the PDF, checks the picture, and sends it.

Changes later: just say what to change ("add a notifications service", "merge steps 4 and 5").

## Notes

- Output is an A4 PDF. An HTML copy is created next to it.
- The builder script (`scripts/build_doc.py`) is the same file in both skills. If it is changed, copy it to the other skill too.
- No connectors are needed.
