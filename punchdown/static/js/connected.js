/* What a document's text links to is what it is connected to: a [[link]] to
 * hardware or software written while the form is open puts it in the field,
 * and taking the link out again takes that one back. What was chosen by hand
 * stays, and one taken out of the field stays out while its link does. */
import { chipItems, tickChips } from "./chips.js";

// Returns what to call with the records the text links to, whenever that may
// have changed. The first time only says what was linked already.
export function followLinks(field) {
  const brought = new Set();
  let before = null;
  return (records) => {
    const linked = new Map(records.map((record) => [String(record.value), { ...record, value: String(record.value) }]));
    const chosen = chipItems(field);
    const fresh = [...linked.values()].filter(({ value }) => before && !before.has(value) && !chosen.some((item) => item.value === value));
    const gone = new Set([...brought].filter((value) => !linked.has(value)));
    before = linked;
    if (!fresh.length && !gone.size) return;
    fresh.forEach(({ value }) => brought.add(value));
    gone.forEach((value) => brought.delete(value));
    tickChips(field, [...chosen.filter(({ value }) => !gone.has(value)), ...fresh]);
  };
}
