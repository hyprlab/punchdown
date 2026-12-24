"""The hostname made from the name, and finding a make or a model among all
there are."""

from playwright.sync_api import expect

from .conftest import choose, open_panel, wait_for_reload


def new_form(page, kind):
    page.goto("/hardware")
    page.evaluate(f"import('/static/js/panel.js').then((m) => m.openPanel('/assets/form?kind={kind}'))")
    form = page.locator("form[data-form=asset]")
    expect(form).to_be_visible()
    return form


def test_the_hostname_follows_the_name_until_it_has_its_own(page, api):
    form = new_form(page, "server")
    name, host = form.get_by_label("Name", exact=True), form.get_by_label("Hostname")
    name.press_sequentially("Zoë's Rack_Server #2 ")
    expect(host).to_have_value("zoes-rack-server-2")
    host.press("End")
    host.press_sequentially(".Home.arpa")
    name.fill("PVE 1")
    expect(host).to_have_value("pve-1.home.arpa")
    # It only takes what a hostname can have.
    host.fill("")
    host.press_sequentially("My Box!-")
    host.blur()
    expect(host).to_have_value("my-box")
    name.fill("Proxmox")
    expect(host).to_have_value("my-box")
    side = [field.bounding_box() for field in (name, host)]
    assert side[0]["y"] == side[1]["y"] and side[0]["x"] < side[1]["x"]
    page.reload()  # a draft brings back both, and then it still follows
    host.fill("proxmox")
    name.fill("Proxmox 2")
    expect(host).to_have_value("proxmox-2")
    wait_for_reload(page, lambda: page.keyboard.press("Control+s"))
    expect(page.locator(".fact", has_text="Hostname")).to_contain_text("proxmox-2")


def test_a_hostname_left_empty_stays_so(page, api):
    asset = api.asset("pve1")
    page.goto(f"/assets/{asset}")
    form = open_panel(page, "e", "asset")
    form.get_by_label("Name", exact=True).fill("pve2")
    expect(form.get_by_label("Hostname")).to_have_value("")


def test_finding_a_model_among_all_there_are(page, api):
    form = new_form(page, "server")
    maker, model, cpu = (form.get_by_role("button", name=name) for name in ("Manufacturer", "Model", "CPU"))
    cpu.click()
    pop = page.locator("#choices-cpu")
    typed = pop.locator("[data-choice-own]")
    typed.fill("xeon")
    expect(pop.locator("[data-found] .menuopt:visible").first).to_be_visible()
    expect(pop.locator("[data-more]")).to_contain_text("Keep typing")
    typed.fill("i5 8500t")
    typed.press("Enter")  # before the answer is there
    expect(cpu).to_have_text("Intel Core i5-8500T")
    expect(pop).to_be_hidden()
    # A model says who makes it, and a maker which models to show.
    model.click()
    page.locator("#choices-model [data-choice-own]").fill("dl380 gen10 plus")
    page.keyboard.press("Enter")
    expect(model).to_have_text("ProLiant DL380 Gen10 Plus")
    expect(maker).to_have_text("HPE")
    choose(page, maker, "Dell")
    model.click()
    shown = page.locator("#choices-model .menuopt:visible")
    expect(page.locator("#choices-model [data-choice-own]")).to_be_focused()
    page.keyboard.type("r730x")
    expect(shown).to_have_text(["PowerEdge R730xd"])
    expect(page.locator("#choices-model .menuopt:visible", has_text="ProLiant")).to_have_count(0)
    shown.click()
    expect(model).to_have_text("PowerEdge R730xd")
    page.reload()  # from the draft
    expect(model).to_have_text("PowerEdge R730xd")
    expect(maker).to_have_text("Dell")


def test_one_that_is_on_no_list_is_added(page, api):
    form = new_form(page, "switch")
    model = form.get_by_role("button", name="Model")
    model.click()
    pop = page.locator("#choices-model")
    typed = pop.locator("[data-choice-own]")
    typed.fill("Homemade 9000")
    typed.press("Enter")
    expect(model).to_have_text("Homemade 9000")
    model.click()
    typed.fill("GS108")  # there are such, but this one is added as it is
    expect(pop.locator("[data-found] .menuopt:visible").first).to_be_visible()
    pop.get_by_role("button", name="Add").click()
    expect(model).to_have_text("GS108")
