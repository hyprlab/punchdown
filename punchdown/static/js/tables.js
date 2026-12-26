/* Tables in Markdown as data and back: which parts of a text are tables, by
 * the rules the server draws them by (markdown.py), and what a changed one is
 * written as. One nobody changes keeps its text to the letter. */
const RULE = /^\s{0,3}\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/;
const FENCE = /^\s{0,3}(`{3,}|~{3,})/;

// A line's cells. A \| is a pipe in one, and <br> a new line.
function cellsOf(line) {
  const cells = line.trim().replace(/^\|/, "").split(/(?<!\\)\|/);
  if (cells.length > 1 && !cells.at(-1).trim()) cells.pop();
  return cells.map((cell) => cell.trim().replaceAll("\\|", "|").replace(/ ?<br ?\/?> ?/gi, "\n"));
}

const alignOf = (rule) => ({ ":-": "left", "-:": "right", "::": "center" })[(rule[0] + rule.at(-1)).replace("--", "")] || "";

const fits = (row, width) => Array.from({ length: width }, (_, at) => row[at] ?? "");

// The table that starts at this line, or null.
function tableAt(lines, at) {
  const [head, rule] = [lines[at], lines[at + 1]];
  if (!rule?.includes("-") || !head.includes("|") || !RULE.test(rule) || /^(\s*>|\s{4}|\t)/.test(head)) return null;
  const heads = cellsOf(head);
  const aligns = cellsOf(rule).map(alignOf);
  if (heads.length !== aligns.length) return null;
  let end = at + 2;
  while (end < lines.length && lines[end].trim() && lines[end].includes("|") && !/^\s*>/.test(lines[end])) end++;
  const rows = [heads, ...lines.slice(at + 2, end).map((line) => fits(cellsOf(line), heads.length))];
  return { rows, aligns, source: lines.slice(at, end).join("\n"), lines: end - at };
}

// Which lines are in a block of code, where nothing is a table.
function codeLines(lines) {
  let fence = null;
  return lines.map((line) => {
    const mark = line.match(FENCE)?.[1];
    if (!fence) { fence = mark ?? null; return Boolean(mark); }
    if (mark?.startsWith(fence) && line.trim() === mark) fence = null;
    return true;
  });
}

// The text in parts: strings, and between any two of them a table.
export function partsOf(text) {
  const lines = text.split("\n");
  const code = codeLines(lines);
  const parts = [];
  let from = 0;
  let place = 0;
  for (let at = 0; at < lines.length;) {
    const table = code[at] ? null : tableAt(lines, at);
    const end = place + (table?.source ?? lines[at]).length;
    if (table) { parts.push(text.slice(from, place), table); from = end; }
    place = end + 1;
    at += table?.lines ?? 1;
  }
  return [...parts, text.slice(from)];
}

const written = (cell) => cell.trim().replaceAll("|", "\\|").replaceAll("\n", "<br>");
const RULES = { left: ":---", right: "---:", center: ":---:" };

export function writeTable({ rows, aligns }) {
  const line = (cells) => `| ${cells.join(" | ")} |`;
  const [heads, ...rest] = rows.map((row) => row.map(written));
  return [line(heads), line(aligns.map((align) => RULES[align] || "---")), ...rest.map(line)].join("\n");
}

export const EMPTY = writeTable({ rows: [["", ""], ["", ""]], aligns: ["", ""] });

// Changes to a table, each on its rows and alignments in place.
const every = (table, change) => { table.rows.forEach(change); change(table.aligns); };
export const addColumn = (table, at) => every(table, (row) => row.splice(at, 0, ""));
export const dropColumn = (table, at) => every(table, (row) => row.splice(at, 1));
export const moveColumn = (table, at, to) => every(table, (row) => row.splice(to, 0, ...row.splice(at, 1)));
export const addRow = (table, at) => table.rows.splice(at, 0, table.aligns.map(() => ""));
export const dropRow = (table, at) => table.rows.splice(at, 1);
export const moveRow = (table, at, to) => table.rows.splice(to, 0, ...table.rows.splice(at, 1));

// Cells copied from a spreadsheet, put in from this cell on. The table grows to hold them.
export function putCells(table, text, row, column) {
  const pasted = text.replace(/\r?\n$/, "").split(/\r?\n/).map((line) => line.split("\t"));
  while (table.rows.length < row + pasted.length) addRow(table, table.rows.length);
  while (table.aligns.length < column + Math.max(...pasted.map((cells) => cells.length))) addColumn(table, table.aligns.length);
  pasted.forEach((cells, down) => cells.forEach((cell, along) => { table.rows[row + down][column + along] = cell.trim(); }));
}
