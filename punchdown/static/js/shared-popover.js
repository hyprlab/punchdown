/* One popover for the same button in many rows: which it was opened for, and
 * the field in it ready to type in. */

// opened(button) is called before it shows, and once at the start with the first.
export function shareAmong(root, pop, opened) {
  const mine = `[popovertarget="${pop.id}"]`;
  let last = root.querySelector(mine);
  if (last) opened(last);
  root.addEventListener("click", (event) => {
    const button = event.target.closest(mine);
    if (!button) return;
    const other = pop.matches(":popover-open") && last !== button;
    // The browser would only close it: it is open, for another row.
    if (other) { event.preventDefault(); pop.hidePopover(); }
    last = button;
    opened(button);
    if (other) pop.showPopover();
  }, true);
}

export function readyToType(input, button) {
  // Not where that brings up a keyboard over the list.
  if (!window.matchMedia("(pointer: coarse)").matches) input.focus({ preventScroll: true });
  else if (button.contains(document.activeElement)) document.activeElement.blur();
}
