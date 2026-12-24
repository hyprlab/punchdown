/* A panel form as data, and data back into the form: its named fields
 * ("details.serial" nests), its rows ([data-rows]) and its chips fields. */
import { chipValues, setChips } from "./chips.js";

export const rowsIn = (list) => [...list.querySelectorAll(":scope > [data-row]")];

export function addRow(list) {
  const row = list.querySelector("template").content.firstElementChild.cloneNode(true);
  list.insertBefore(row, list.querySelector("template"));
  return row;
}

function rowData(row, secrets) {
  const data = row.dataset.id ? { id: Number(row.dataset.id) } : {};
  for (const input of row.querySelectorAll("[data-name]")) {
    if (secrets || input.dataset.name !== "password") data[input.dataset.name] = input.value;
  }
  return data;
}

// secrets: with the passwords typed, for saving; never for a draft.
export function collect(form, { secrets = false } = {}) {
  const data = { version: Number(form.dataset.version), details: {} };
  for (const field of form.querySelectorAll("[name]")) {
    const [name, key] = field.name.split(".");
    if (key) data.details[key] = field.value;
    else data[name] = field.value;
  }
  for (const list of form.querySelectorAll("[data-rows]")) data[list.dataset.rows] = rowsIn(list).map((row) => rowData(row, secrets));
  for (const field of form.querySelectorAll("[data-chips]")) {
    const values = chipValues(field);
    data[field.dataset.chips] = field.dataset.chips === "host_id" ? values[0] ?? null : values;
  }
  return data;
}

function fillRows(list, rows) {
  rowsIn(list).forEach((row) => row.remove());
  for (const data of rows) {
    const row = addRow(list);
    if (data.id) row.dataset.id = data.id;
    for (const input of row.querySelectorAll("[data-name]")) input.value = data[input.dataset.name] ?? "";
  }
}

export function fill(form, data) {
  if (data.version) form.dataset.version = data.version;
  for (const field of form.querySelectorAll("[name]")) {
    const [name, key] = field.name.split(".");
    field.value = (key ? data.details?.[key] : data[name]) ?? "";
  }
  for (const list of form.querySelectorAll("[data-rows]")) fillRows(list, data[list.dataset.rows] || []);
  for (const field of form.querySelectorAll("[data-chips]")) setChips(field, [data[field.dataset.chips]].flat().filter((v) => v != null));
}
