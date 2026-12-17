# Architecture spec format

One JSON object. Text fields `intro`, `glance`, step `points` and `closing.text` accept `**bold**`.

```json
{
  "type": "architecture",
  "project": "PROJECT NAME",            
  "kicker": "SYSTEM ARCHITECTURE",      
  "title": "Project system architecture",
  "intro": "How to read the sheet, with **the layout in bold**.",
  "zones": [ Zone, Zone, Zone ],
  "bottom": Zone,                        
  "flows": [ Flow, ... ],
  "glance": "Two or three sentences.",
  "steps": [ Step, ... ],
  "steps_heading": "How it works, point by point",
  "closing": { "title": "Access rule.", "text": "One tying rule." },
  "footer": "Optional small footer line, e.g. version and date"
}
```

`kicker`, `bottom`, `steps_heading`, `closing` and `footer` are optional.

## Zone

```json
{
  "id": "platform",
  "label": "Shared platform",        
  "legend": "Shared services",       
  "color": "blue",                   
  "width": 2,                        
  "nodes": [ Node, ... ]             
}
```

- `label` is printed above the zone. `legend` (optional) is the shorter name used in the colour legend.
- `color`: `orange`, `blue`, `purple`, `grey`, `green`, `teal`, `red`.
- `width`: relative column width. Use about 1 / 2 / 1.15 for the usual three zones.
- Use `nodes` for one box per row. Use `rows` instead to put boxes side by side:
  `"rows": [ [Node], [Node, Node, Node], [Node] ]`. Three per row is the most that reads well in the wide zone; the narrow zones should have one per row.
- The `bottom` zone is a full-width band under the columns. Give it one row: `"rows": [[Node, Node, Node]]`.

## Node

```json
{
  "id": "gateway",
  "title": "API gateway",
  "tech": "NestJS / TypeScript",
  "lines": ["One entry point for every app."],
  "items": [ { "label": "MongoDB", "value": "lc_sdm" } ],
  "icon": "globe",
  "style": "note"
}
```

- `id` is required for any box that a flow touches. `title` is required. All else is optional.
- `items` are small label + value rows (for data locations, hostnames).
- `style: "note"` draws a dashed box for notes and rules; give it no icon.
- Icons: monitor, laptop, phone, lock, database, gear, shield, chip, cloud, user, users, server, file, globe, card, mail, chat, search, check, calendar, mic, bell, chart, bolt, key, box, robot.

## Flow

```json
{ "n": 3, "from": "gateway", "to": "booking", "both": false, "style": "dashed" }
```

- `from` / `to` are node ids. The arrow points at `to`.
- `n` is the number in the badge. Leave it out for an arrow with no number. Several flows may share one `n`.
- `both: true` draws arrowheads at both ends. `style: "dashed"` marks an optional route.
- The arrow takes the colour of the zone it starts in.

## Step

```json
{ "n": 3, "title": "Access check", "tag": "The control centre", "points": ["Bullet one.", "Bullet two."] }
```

One step for each number used in `flows`. The script warns when they do not match.

## Layout behaviour to know

- Arrows between neighbouring zones bend in the gap between them. Arrows that skip a zone travel along the top.
- Arrows to the bottom band leave through the nearest gap between zones.
- If a box has a neighbour on the side an arrow must leave from, the arrow leaves from the top or bottom instead. Putting that box at the end of its row gives a cleaner line.
- All zones are stretched to the height of the tallest one.
