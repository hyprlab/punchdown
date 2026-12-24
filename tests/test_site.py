"""The two files the app writes for the browser: its icons and its manifest."""


def test_the_icons_and_the_manifest_are_served_before_setup(client):
    icons = client.get("/icons.svg")
    assert icons.mimetype == "image/svg+xml" and 'id="i-kind-server"' in icons.get_data(as_text=True)
    manifest = client.get("/site.webmanifest")
    assert manifest.mimetype == "application/manifest+json"
    assert manifest.get_json()["name"] == "Punchdown" and len(manifest.get_json()["icons"]) == 4
