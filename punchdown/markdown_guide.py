"""What Markdown can do in a document, shown as it is typed and as it looks:
the page behind the editor's help button."""

GUIDE = [
    (
        "Text",
        "**Bold**, *italic*, ~~struck out~~, ==highlighted== and `code`.\n\n"
        "A [link](https://example.com), or just https://example.com.",
    ),
    (
        "Links to other records",
        "[[Backup schedule]] links to the document or hardware of that name.\n\n"
        "[[Backup schedule#Monthly|the monthly one]] goes to a heading, in other words.\n\n"
        "A name nobody has written yet starts the document when it is clicked.",
    ),
    ("Tags", "#backup tags the document from its text. #network/vlan is a tag inside another."),
    (
        "Lists",
        "- One\n- Two\n  - Under two\n\n1. First\n2. Second\n\n- [x] Done\n- [ ] To do: tick it on the page",
    ),
    ("Code", "```yaml\nservices:\n  web:\n    image: nginx:1.29  # colored by language\n```"),
    ("Tables", "| Port | For |\n| ---: | --- |\n| 22 | SSH |\n| 443 | The web |"),
    (
        "Callouts",
        "> [!NOTE]\n> Also tip, important, warning and danger.\n\n"
        "> [!WARNING] With a title of its own\n> And text under it.",
    ),
    (
        "Folded text",
        "<details><summary>The long output</summary>\n\nHidden until it is opened.\n\n</details>",
    ),
    ("Footnotes", "Said here[^1].\n\n[^1]: Explained at the end."),
    (
        "Images and files",
        "Paste or drop one into the text. It is stored with the library and only seen after signing in.",
    ),
]
