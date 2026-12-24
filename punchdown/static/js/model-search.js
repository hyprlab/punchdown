/* The makes and models that match what is typed in a dropdown: there are far
 * too many to have in the form (catalog/makes.py), so the server finds them. */
import { get } from "../ui/js/api.js";

const WAIT = 120;
const makerField = (form) => form.querySelector('[name="details.maker"]');

// Whose models to show: those of the maker already chosen, if there is one.
export const makerFor = (form, pop) => (pop.matches("[data-of-maker]") ? makerField(form)?.value ?? "" : "");

// A model chosen says who makes it.
export function fillMaker(form, maker, showChoice) {
  const input = makerField(form);
  if (!maker || !input || input.value === maker) return;
  input.value = maker;
  showChoice(input.parentElement);
}

/* Returns what to call when something is typed. Its promise is done once what
 * is shown answers the last thing typed, so Enter can wait for that. */
export function setUpSearch(form, pop, show) {
  const none = { options: [], more: 0 };
  let last = "";
  let answer = Promise.resolve();
  const ask = async (address) => {
    await new Promise((done) => { setTimeout(done, WAIT); });
    if (address !== last) return answer;
    const found = await get(address).catch(() => none); // one can still add one's own
    if (address === last) show(found);
    return address === last ? undefined : answer;
  };
  return (query) => {
    const maker = makerFor(form, pop);
    last = query || maker ? `${pop.dataset.search}?${new URLSearchParams({ q: query, maker })}` : "";
    if (last) answer = ask(last);
    else show(none);
    return answer;
  };
}
