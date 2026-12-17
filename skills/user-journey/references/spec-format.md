# User journey spec format

One JSON object. Text fields `intro`, `glance`, step `points` and `closing.text` accept `**bold**`.

```json
{
  "type": "journey",
  "project": "PROJECT NAME",
  "kicker": "USER JOURNEY",
  "title": "Patient booking journey",
  "intro": "Whose journey, **from where to where**, how to read it.",
  "per_row": 5,
  "actors": [ Actor, ... ],
  "stages": [ Stage, ... ],
  "glance": "Two or three sentences.",
  "steps_heading": "The journey, step by step",
  "closing": { "title": "What the user never has to do.", "text": "One line." },
  "footer": "Optional small footer line, e.g. version and date"
}
```

`kicker`, `per_row` (3 to 6, default 5), `steps_heading`, `closing` and `footer` are optional.

## Actor

```json
{ "id": "patient", "label": "Patient", "color": "orange" }
```

Colours: `orange`, `blue`, `purple`, `grey`, `green`, `teal`, `red`. Usual choice: main user orange, system blue, other people purple.

## Stage

```json
{ "label": "Book", "steps": [ Step, ... ] }
```

Stages are drawn in order, left to right, wrapping to a new row after `per_row` cards.

## Step

```json
{
  "title": "Pay",
  "actor": "patient",
  "icon": "card",
  "lines": ["Card or UPI through Stripe"],
  "alt": "retry or choose pay at clinic",
  "tag": "Stripe screen",
  "points": ["The patient pays on a secure Stripe screen.", "Card details are never stored."]
}
```

- Steps are numbered automatically in order. Set `"n"` only to force a number.
- `title` and `lines` and `alt` go on the card. `tag` and `points` go in the text below. `alt` is also printed in the text as a red "If not:" bullet.
- `actor` is an actor id; it sets the card colour and the label at the bottom of the card.
- Icons: monitor, laptop, phone, lock, database, gear, shield, chip, cloud, user, users, server, file, globe, card, mail, chat, search, check, calendar, mic, bell, chart, bolt, key, box, robot.
