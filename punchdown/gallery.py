"""The UI kit gallery: every part of the kit on one page, each with its name
and class, the palette in both themes with its contrast, and the layout and
rules around them. For admins, from Settings > About, while tuning the kit or
an app's overrides of it.

The kit's sections are templates/ui/gallery/; the app's own (its lists, pages
and forms) are templates/partials/gallery/, listed in APP_SECTIONS.
"""

import json

from flask import Blueprint, current_app, render_template

from . import admin, markdown
from .icons import PATHS
from .security import admin_required

bp = Blueprint("gallery", __name__)

#: The app's own sections, after the kit's: (id, label, group, icon). Each is
#: partials/gallery/<id>.html.
APP_SECTIONS = [
    ("library", "Lists", "This app", "all"),
    ("record", "Pages", "This app", "document"),
    ("writing", "Forms and text", "This app", "edit"),
]

#: Markdown with one of everything the renderer draws in its own way.
SAMPLE = """\
Every machine on [[a name nobody has]] is backed up. #backup and ==highlighted== text, <kbd>Ctrl</kbd>.[^1]

- [x] A task that is done
- [ ] One that isn't

> [!NOTE]
> A note.

> [!TIP]
> A tip.

> [!IMPORTANT]
> Important.

> [!WARNING] Its own title
> A warning.

> [!DANGER]
> Danger.

```python
def backup(name: str) -> int:  # a comment
    return 42 if name == "tank" else 0
```

| VLAN | Subnet |
| --- | --- |
| 20 | 10.0.20.0/24 |

[^1]: A footnote.
"""


def kit_version() -> str:
    path = current_app.static_folder + "/ui/kit.json"
    with open(path, encoding="utf-8") as kit:
        return json.load(kit)["version"]


@bp.get("/ui-kit")
@admin_required
def index():
    return render_template(
        "gallery.html",
        app_sections=APP_SECTIONS,
        icon_names=sorted(PATHS),
        kit_version=kit_version(),
        sample=markdown.render(SAMPLE).html,
        **admin.pane_context(),
    )
