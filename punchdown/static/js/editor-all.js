/* Ctrl+A in a text with tables in it: all of it, over all of its fields, to
 * copy, cut, delete or type over. */

export function selectsAll(flow) {
  const { el } = flow;
  const on = () => el.classList.contains("is-all");
  const off = () => el.classList.remove("is-all");
  const replace = (event, text) => {
    event.preventDefault();
    off();
    flow.write(text, { block: 0, from: text.length, to: text.length });
  };

  el.addEventListener("keydown", (event) => {
    const command = event.ctrlKey || event.metaKey;
    if (command && event.key.toLowerCase() === "a" && flow.blocks.length > 1 && !flow.viewOf(event.target)) {
      event.preventDefault();
      event.target.select();
      el.classList.add("is-all");
    } else if (!on()) {
      return;
    } else if (["Backspace", "Delete"].includes(event.key)) {
      event.stopPropagation();
      replace(event, "");
    } else if (event.key.length > 1 && !["Control", "Meta", "Shift", "Alt", "Enter"].includes(event.key)) {
      off();
    }
  }, true);
  el.addEventListener("beforeinput", (event) => { if (on()) replace(event, event.data ?? ""); }, true);
  for (const type of ["copy", "cut"]) {
    el.addEventListener(type, (event) => {
      if (!on()) return;
      event.preventDefault();
      event.clipboardData.setData("text/plain", flow.store.value);
      if (type === "cut") replace(event, "");
    });
  }
  el.addEventListener("pointerdown", off);
  el.addEventListener("focusout", off);
}
