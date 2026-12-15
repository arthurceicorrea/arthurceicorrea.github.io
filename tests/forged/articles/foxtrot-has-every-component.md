---
title: "Foxtrot, with Every Component"
slug: foxtrot-has-every-component
date: 2026-02-14
updated: 2026-02-20
kind: article
category: devops
summary:
  en: "A forged article, for the tests only: it is never published."
  pt: "Um artigo forjado, só para os testes: nunca é publicado."
  es: "Un artículo falso, solo para las pruebas: nunca se publica."
  it: "Un articolo falso, solo per i test: non viene mai pubblicato."
publish: true
---

![Four boxes in a row, joined by arrows: Note, Check, Build and Page](the-path-of-a-note.png)

This article is forged for the tests, which build a site with it in a temporary folder and open its page in a browser. It has every component the body of an article may have.[^size] It opens with an image, so the large initial goes on the first letter of this paragraph, which is the first text, and not on the image above it.

The second paragraph cites a longer note,[^long] cites the first one again,[^size] and has a note written where it is cited.^[A short note, with *emphasis*, some `code` and a [link](https://example.org/).] A passage in another language, *[sapientis est ordinare]{lang=la}*, a link between notes, [[Echo, a Research Note]], and **bold text** are in it too, with a small image ![a check mark](check-mark.png) inside the sentence.

## Code after a heading that takes more than one line

```python
"""A module, with a string, a number and a comment."""
import os


@functools.cache
def longest(names: list[str], limit: int = 80) -> str | None:
    # A comment: the line below is longer than any screen the tests open, and scrolls inside its block
    return max((name for name in names if len(name) <= limit and not name.startswith('.') and os.path.isfile(os.path.join('articles', name))), key=len, default=None)
```

A block in another language, with keywords, strings and a variable:

```bash
# Build the site, then serve it
for name in *.md; do echo "Reading $name"; done && python ci/build.py --no-cv
```

```yaml
title: "A title"   # a comment
publish: true
tags: [forged, 2026]
```

```html
<!-- A comment -->
<p class="note">Fish &amp; chips</p>
```

```diff
@@ -1,2 +1,2 @@
-a line that was taken out
+a line that was put in
 a line that stayed
```

A block that names no language, and one that is indented:

```
plain text, < and > and & as they are written
```

    an indented block

## An image after a heading

![A tower of nine dark blocks, each narrower than the one under it](a-tower-of-blocks.jpg)

A tall image, and then a small one, narrower than the column, which keeps its size:

![Four bars, the last one the tallest and in gold](four-bars.webp)

> A quotation, with a note[^quoted] and a block of code:
>
> ```toml
> key = "value"
> ```

- An item of a list, with `inline code`
- An item with an image of its own:

  ![Four bars again, the last one the tallest](four-bars.webp)

1. An item of a numbered list
2. Another, with a block:

   ```json
   {"key": [1, 2.5, true, null]}
   ```

### A smaller heading

The last paragraph of the text.

[^size]: The first note, cited twice: it has two ways back.

[^long]: The first paragraph of a longer note.

    The second paragraph of the same note, and then a block of code and an image.

    ```python
    answer = 'a long line inside a note, which scrolls inside its block as the others do, and does not push the page'  # 42
    ```

    ![Four bars, seen from a note](four-bars.webp)

[^quoted]: A note cited inside a quotation.
