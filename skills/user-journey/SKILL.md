---
name: user-journey
description: >
  This skill should be used when the user asks to "create a user journey",
  "user journey document", "user journey map", "user flow document",
  "show the journey of a patient / customer / admin", "journey PDF for the client",
  "update the user journey", or shares a proposal, feature list or notes and
  wants a visual step-by-step journey on top with the steps explained in text below.
metadata:
  version: "0.1.0"
---

# User Journey document

Produce a client-ready PDF: a visual journey on top (numbered step cards grouped into stages, coloured by who does the step) and "The journey, step by step" below, which explains each numbered step in plain language.

The visual and PDF are drawn by a script from a JSON spec. Never hand-draw the visual. The work is: collect facts, fill gaps with the user, write the spec, build, look at the result, fix, deliver.

## Step 1 - Read what already exists

Before asking anything, read every source available: attached files (proposal, feature list, SRS, wireframes, meeting notes, a system architecture document), links, connected folders, and anything already known about the project in this conversation. Extract:

- Project name
- The user roles (patient, customer, staff, admin and so on)
- For the main role: where the journey starts, what the user wants to achieve, where it ends
- The steps in order, and for each one: who does it (the user, the system on its own, or another person), on which screen or channel, and what the user sees after it
- What can go wrong at a step and what happens then (payment fails, slot taken, not approved)

## Step 2 - Ask only for what is missing, with suggestions

List the gaps. Ask about them with AskUserQuestion: at most four questions per round, most important first, at most two rounds. For every question offer two to four concrete options, recommended one first with "(Recommended)", each explained in one plain line. Do not ask about anything the sources already answer.

Always settle these first:

- **Whose journey.** One document covers one role and one goal. If the product has several roles, ask which journey to make first and suggest the most important one. Offer the others as separate documents afterwards.
- **Start and end.** Suggest them (for example "from installing the app to finishing the first visit").

If the user has given no material at all, ask what the product does, who the main user is, what they are trying to get done, and on which app. Then propose the stages and steps yourself and let the user correct them.

If something stays unknown after asking, pick the most sensible option, and list it under "Assumptions" in the reply (not inside the document).

## Step 3 - Confirm the outline

Before building, show the outline in chat and ask for a go-ahead: stages, and under each one the numbered steps as one line each with who does it. Skip this when the user said to just build it, or when working unattended.

## Step 4 - Write the spec

Write the spec as a JSON file in the working directory. Read `references/spec-format.md` for the exact fields, the colours and the icon list. `examples/journey-example.json` is a complete working spec to copy the shape from.

Visual rules:

- 3 to 5 stages (for example Get started, Book, Visit, After the visit). Stage names: one to three words.
- 6 to 14 steps in total. If there are more, merge small steps or split the journey into two documents.
- Each card: a title of 2 to 4 words that starts with a verb where possible, one short line (about 30 characters) saying what happens, an icon, and the actor.
- Actors: the main user is orange, the system is blue, other people (staff, admin) are purple. Use two to four actors.
- Use `alt` on a step that can fail. Write only what happens then, in a few words ("retry or pay at clinic"). The script adds "If not:".
- Keep `per_row` at 5. Use 4 when card text is long.

Writing rules for the text:

- Write for the client. Short sentences. One idea per bullet. Describe what the user does and sees, not how the code works.
- `intro`: one or two sentences saying whose journey it is, from where to where (in bold), how to read the cards, and how many steps there are.
- `glance`: two or three sentences that sum up the journey (how many steps each actor does, where it can fail).
- Each step: 1 to 3 `points`. The `tag` is optional; when left out the actor name is shown.
- `closing`: one line on the main benefit for the user.
- Match the client's spelling (British or American). Keep one style in the whole document.

## Step 5 - Build and look at it

Run the builder from this skill's folder:

```bash
python3 <this skill's folder>/scripts/build_doc.py spec.json --out "<Project> - <Role> Journey.pdf" --png preview.png
```

The script writes the PDF, an HTML copy, and PNG previews, and prints warnings. Fix every warning.

Then open `preview-1.png` with the Read tool and check the visual with your own eyes:

- Text cut off or touching the card edge: shorten it, or set `per_row` to 4.
- Cards of very different height in one row: trim the long card.
- A stage split across two rows is fine; the script marks it "(cont.)". If it looks odd, move a step to the neighbouring stage or change `per_row`.

Rebuild until it is clean.

If the script reports that no PDF engine was found, run `pip install weasyprint --break-system-packages` and build again. If that also fails, deliver the HTML file and say that it can be printed to PDF from a browser.

## Step 6 - Deliver

Send the PDF to the user. In the reply give: one line on what the document shows, the list of assumptions (if any), and an offer to change steps or wording, or to make the journey for another role. Keep the spec JSON in the working directory; changes are made by editing the spec and rebuilding.
