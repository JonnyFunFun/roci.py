---
title: "Shakedown cruise: a Markdown test flight"
subtitle: Every element the theme knows how to style, in one place.
date: 2026-01-01 09:00
tags: [meta, markdown]
summary: A reference post that exercises headings, code, tables, alerts and more, to test what the Expanse theme does with each. Delete me once you've seen it.
---

This post exists to put the theme through its paces. If you're reading it on the live site,
I forgot to delete it.

## Text and inline elements

Paragraphs get a comfortable measure and generous leading. You get **bold**, *italic*,
~~strikethrough~~, `inline code`, [internal links](/about/) and
[external links](https://en.wikipedia.org/wiki/The_Expanse_(novel_series)) with a small
arrow. Typographer mode turns "straight quotes" into curly ones and `--` into an em dash -- like this.

Keyboard keys use <kbd>Ctrl</kbd> + <kbd>C</kbd>, written as raw HTML because Markdown allows it.

### Lists

1. Plot a course for Tycho Station.
2. Fire the Epstein drive.
3. Remember to take the juice.

- Unordered items get orange markers
- They can nest:
    - like this
    - and this

## Code

A fence with a language and a filename (```` ```python:drive.py ````):

```python:drive.py
from dataclasses import dataclass

@dataclass
class EpsteinDrive:
    thrust_g: float = 0.3

    def burn(self, hours: float) -> str:
        if self.thrust_g > 7:
            return "juice up or black out"
        return f"burning at {self.thrust_g}g for {hours}h"

print(EpsteinDrive(thrust_g=1.0).burn(hours=6))
```

A shell session:

```console
$ python roci.py build
▸ Burn complete: 2 posts, 1 pages, 31 files → _site in 0.18s
```

And something with no language at all:

```
PLOTTING COURSE...
DESTINATION: CERES STATION
ETA: 4d 07h 12m
```

## Alerts

GitHub-style alert syntax (`> [!NOTE]`) renders as a comms panel:

> [!NOTE]
> A plain note. Useful context that doesn't fit the flow.

> [!TIP]
> `roci.py check` builds the site and reports any broken internal links.

> [!IMPORTANT]
> Something readers really shouldn’t skip.

> [!WARNING]
> Yellow alert. Proceed with caution.

> [!CAUTION]
> Red alert. Doing this will hurt.

An ordinary blockquote still works too:

> Doors and corners, kid. That's where they get you.

## Tables

| Ship | Class | Drive | Notes |
| --- | --- | --- | --- |
| Rocinante | Corvette | Epstein | Legitimate salvage |
| Canterbury | Ice hauler | Epstein | Gone, but remembered |
| Enterprise-D | Galaxy | Warp | Had carpet. On a warship. |
| Millennium Falcon | YT-1300 | Hyperdrive | Made the Kessel Run in under 12 parsecs |

## Horizontal rule

A horizontal rule (`---`)

---
