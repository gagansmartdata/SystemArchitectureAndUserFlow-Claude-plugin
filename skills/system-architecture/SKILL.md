---
name: system-architecture
description: >
  This skill should be used when the user asks to "create a system architecture",
  "make an architecture design", "architecture diagram for this project",
  "system architecture document", "architecture PDF for the client",
  "update the architecture design", or shares a proposal, feature list, SRS or
  notes and wants a one-sheet architecture diagram with a numbered
  point-by-point explanation below it.
metadata:
  version: "0.1.0"
---

# System Architecture document

Produce a client-ready PDF: a one-sheet architecture diagram with numbered flows on top, and a "How it works, point by point" section below that explains each number in plain language.

The diagram and PDF are drawn by a script from a JSON spec. Never hand-draw the diagram. The work is: collect facts, fill gaps with the user, write the spec, build, look at the result, fix, deliver.

## Step 1 - Read what already exists

Before asking anything, read every source available: attached files (proposal, feature list, SRS, meeting notes, older architecture), links, connected folders, and anything already known about the project in this conversation. Extract:

- Project name and one-line purpose
- People who use it and the app each one uses (web, mobile, admin portal, voice, kiosk)
- Platform parts: API or backend, login, main business services, AI parts, background jobs
- Data: databases, file storage, search or vector store, and how one customer's data is kept apart from another's
- Outside services: payments, SMS, email, maps, AI model providers, e-sign
- Hosting and operations: cloud, containers, CI/CD, monitoring, backups
- Rules the client cares about: privacy, compliance, what is optional or off by default
- The main flows: what happens, in order, when a user does the main thing

## Step 2 - Ask only for what is missing, with suggestions

List the gaps. Ask about them with AskUserQuestion: at most four questions per round, most important first, at most two rounds.

For every question offer two to four concrete options and put the recommended one first with "(Recommended)". Base the recommendation on the project type and on what the sources already say. Explain each technical option in one plain line so a non-specialist can choose (for example "pgvector - keeps the AI search data inside the same PostgreSQL database, less to manage"). Do not ask about anything the sources already answer.

If the user has given no material at all, start with one round: what the product does, who uses it and on which apps, whether it serves many customers from one deployment, and which outside services it needs. Then suggest the rest.

Typical gaps worth asking about: tenant or customer data separation, login method, where AI models run (private or outside provider), hosting, and which five to nine flows to number.

If something stays unknown after asking, pick the most sensible option, and list it under "Assumptions" in the reply (not inside the document).

## Step 3 - Confirm the outline

Before building, show a short outline in chat and ask for a go-ahead:

- Zones and the boxes in each one
- The numbered flows as one line each ("3 Access check - gateway asks the SaaS engine")

Skip this confirmation when the user said to just build it, or when working unattended.

## Step 4 - Write the spec

Write the spec as a JSON file in the working directory. Read `references/spec-format.md` for the exact fields, the colours and the icon list. `examples/architecture-example.json` is a complete working spec to copy the shape from.

Diagram rules:

- Use three zones left to right: people and apps (orange), shared platform (blue, the widest), data (purple). Put outside or optional services in the `bottom` band (grey). Change the zones only when the system truly has a different shape.
- 3 to 5 boxes per zone, 14 boxes at most in total. Merge small things into one box and name the tools on its tech line.
- Box title: 4 words at most. Tech line: tool names joined with " / ". Then one or two short lines (about 45 characters each) saying what it does.
- Add one dashed `"style": "note"` box per zone for "Good to know" or rules, when there is something worth saying.
- 5 to 9 numbered flows. Number them in story order: the order a request travels. Several arrows may share one number when they are the same step.
- Use `"style": "dashed"` for optional routes and `"both": true` for request-and-reply pairs.

Writing rules for the text:

- Write for the client, not for developers. Short sentences. One idea per bullet. No jargon without a plain explanation.
- `intro`: one or two sentences that tell the reader how to read the sheet, with the layout in bold, and how many numbered flows there are.
- `glance`: two or three sentences that sum up the design.
- Each step: a 2 to 4 word title, a short tag (the part of the system), and 2 or 3 bullets. Bold a component name once, where it matters most.
- State limits and safety rules plainly ("Off by default.", "If a check fails, the response is withheld.").
- `closing`: one rule that ties it together (for example the data access rule).
- Match the client's spelling (British or American). Keep one style in the whole document.
- Every number on the diagram needs a step in the text, and the reverse.

## Step 5 - Build and look at it

Run the builder from this skill's folder:

```bash
python3 <this skill's folder>/scripts/build_doc.py spec.json --out "<Project> - System Architecture.pdf" --png preview.png
```

The script writes the PDF, an HTML copy, and PNG previews, and prints warnings. Fix every warning.

Then open `preview-1.png` with the Read tool and check the diagram with your own eyes:

- Text cut off or running out of a box: shorten the text.
- A line running behind a box or two number badges touching: reorder boxes inside the row or zone so that connected boxes sit closer. A box that talks to the zone on the right should be the last one in its row; one that talks to the left should be first.
- Too many lines in one gap: merge flows that are the same step, or drop minor arrows (not every connection needs an arrow; the text can say it).
- One zone much taller than the others: move a box or use `rows` with two or three boxes side by side.

Rebuild until the sheet is clean. Three rounds is normally enough.

If the script reports that no PDF engine was found, run `pip install weasyprint --break-system-packages` and build again. If that also fails, deliver the HTML file and say that it can be printed to PDF from a browser.

## Step 6 - Deliver

Send the PDF to the user. In the reply give: one line on what the document shows, the list of assumptions (if any), and an offer to change boxes, flows or wording. Keep the spec JSON in the working directory; changes are made by editing the spec and rebuilding, not by starting again.

When the user asks for an update to an existing architecture PDF and the spec is not available, read the PDF, rebuild the spec from it, apply the change, and build.
