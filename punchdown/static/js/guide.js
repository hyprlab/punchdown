/* Adding several things at once: a kind adds a row, and a row is saved on
 * Enter or Add and turns into a link to its page. */
import { api } from "../ui/js/api.js";
import { formError } from "../ui/js/dom.js";
import { iconOf } from "./suggest.js";

const guide = document.getElementById("guide");

function addRow(button) {
  const row = document.getElementById("guide-row").content.firstElementChild.cloneNode(true);
  row.dataset.kind = button.dataset.kind;
  row.querySelector(".plate").append(button.querySelector("svg").cloneNode(true));
  const { name, ip, url, host_id: host } = row.elements;
  name.placeholder = `${button.dataset.label} name`;
  name.setAttribute("aria-label", name.placeholder);
  if (!button.dataset.network) ip.remove();
  if (!button.dataset.hosted) host.remove();
  if (!button.dataset.url || button.dataset.network) url.remove();
  button.closest(".guide-family").querySelector(".guide-rows").append(row);
  name.focus();
}

function done(row, saved) {
  const line = document.createElement("p");
  line.className = "guide-done";
  const link = document.createElement("a");
  link.href = saved.url;
  link.textContent = saved.name;
  const kind = document.createElement("small");
  kind.textContent = saved.kind;
  line.append(iconOf("tick"), link, kind);
  row.replaceWith(line);
  // It can now be what another runs on.
  const option = new Option(saved.name, saved.id);
  document.getElementById("guide-row").content.querySelector("select").append(option.cloneNode(true));
  guide.querySelectorAll('select[name="host_id"]').forEach((select) => select.append(option.cloneNode(true)));
}

async function save(row) {
  const field = (name) => row.elements[name]?.value || "";
  const data = { kind: row.dataset.kind, name: field("name"), ip: field("ip"), url: field("url"), host_id: Number(field("host_id")) || null };
  const button = row.querySelector('[type="submit"]');
  button.disabled = true;
  try {
    done(row, await api(guide.dataset.url, data));
  } catch (err) {
    button.disabled = false;
    formError(row.querySelector(".form-error"), err.message);
  }
}

if (guide) {
  guide.addEventListener("click", (event) => {
    const kind = event.target.closest("[data-kind]:is(button)");
    if (kind) addRow(kind);
    if (event.target.closest("[data-row-remove]")) event.target.closest("form").remove();
  });
  guide.addEventListener("submit", (event) => { event.preventDefault(); save(event.target); });
  // A row with something typed in it isn't lost by leaving.
  window.addEventListener("beforeunload", (event) => {
    if ([...guide.querySelectorAll('[name="name"]')].some((input) => input.value.trim())) event.preventDefault();
  });
}
