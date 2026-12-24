/* The hostname follows the name while that is typed ("Zoë's NAS #2" is
 * zoes-nas-2) until the person gives it one of its own, and only takes what a
 * hostname can have. hostname.py does the same when it is saved. */
const LONGEST = 63;

const letters = (text) => text.normalize("NFKD").replace(/[\u0300-\u036f'\u2019]/g, "").toLowerCase();
const part = (text) => letters(text).replace(/[^a-z0-9]+/g, "-").slice(0, LONGEST).replace(/^-|-$/g, "");

export const hostnameOf = (name) => part(name);
const cleaned = (typed) => typed.split(".").map(part).filter(Boolean).join(".");
// While typing, a dot or a hyphen may still have something coming after it.
const typing = (typed) => letters(typed).replace(/[^a-z0-9.]+/g, "-").replace(/\.\.+/g, ".").replace(/^[-.]+/, "");

function keepClean(host) {
  const at = host.selectionStart;
  const clean = typing(host.value);
  if (clean === host.value) return;
  const end = typing(host.value.slice(0, at)).length;
  host.value = clean;
  host.setSelectionRange(end, end);
}

export function setUpHostname(form) {
  const name = form.elements.name;
  const host = form.elements["details.hostname"];
  if (!host) return;
  let follows = false;
  let domain = "";
  const look = () => {
    const [first, ...rest] = host.value.split(".");
    follows = first === part(name.value);
    domain = rest.map((label) => `.${label}`).join("");
  };
  // Not only at the start: a draft fills the form in after this.
  name.addEventListener("focus", look);
  look();
  name.addEventListener("input", () => {
    if (follows) host.value = part(name.value) && part(name.value) + domain;
  });
  host.addEventListener("input", (event) => { if (!event.isComposing) keepClean(host); });
  host.addEventListener("change", () => { host.value = cleaned(host.value); });
}
