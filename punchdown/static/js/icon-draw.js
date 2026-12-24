/* Drawing the icons of the libraries, before one is chosen. Iconify's come
 * through the server, all that are asked for in the same moment in one
 * request, and are drawn in the page, so they take the text's color and
 * another one costs nothing. Logos and uploads are pictures. */
import { get } from "../ui/js/api.js";
import { toastError } from "../ui/js/toast.js";

const SVG = "http://www.w3.org/2000/svg";
const known = new Map(); // "mdi:server": how it is drawn, or null for no such icon
let waiting = new Map();
let warnedAt = 0;

export function make(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (name === "text") el.textContent = value;
    else if (value === true) el.setAttribute(name, "");
    else if (value) el.setAttribute(name, value);
  }
  el.append(...children.filter(Boolean));
  return el;
}

function glyph(name) {
  if (known.has(name)) return Promise.resolve(known.get(name));
  return new Promise((resolve) => {
    if (!waiting.size) setTimeout(askForWaiting, 20);
    waiting.set(name, [...(waiting.get(name) || []), resolve]);
  });
}

async function askForWaiting() {
  const batch = waiting;
  waiting = new Map();
  const names = [...batch.keys()];
  for (let at = 0; at < names.length; at += 100) {
    const some = names.slice(at, at + 100);
    get(`/artwork/glyphs?names=${encodeURIComponent(some.join(","))}`).catch(() => ({ found: {}, limited: true })).then(({ found, limited }) => {
      if (limited) warn();
      some.forEach((name) => {
        // One that couldn't be asked for is not "no such icon".
        if (found[name] || !limited) known.set(name, found[name] || null);
        batch.get(name).forEach((resolve) => resolve(found[name]));
      });
    });
  }
}

function warn() {
  if (Date.now() - warnedAt < 60000) return;
  warnedAt = Date.now();
  toastError(new Error("The icon library can't answer right now, so some icons are missing."));
}

// Parsed as SVG rather than trusted as HTML, and cleaned by the server (svg.py).
function drawing(entry, color) {
  const { width, height, left, top } = entry;
  const body = new DOMParser().parseFromString(`<svg xmlns="${SVG}" xmlns:xlink="http://www.w3.org/1999/xlink">${entry.body}</svg>`, "image/svg+xml");
  const group = document.createElementNS(SVG, "g");
  group.append(...document.importNode(body.documentElement, true).childNodes);
  const turns = [];
  if (entry.rotate) turns.push(`rotate(${entry.rotate * 90} ${left + width / 2} ${top + height / 2})`);
  if (entry.hFlip) turns.push(`translate(${left * 2 + width} 0) scale(-1 1)`);
  if (entry.vFlip) turns.push(`translate(0 ${top * 2 + height}) scale(1 -1)`);
  group.setAttribute("transform", turns.join(" "));
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `${left} ${top} ${width} ${height}`);
  svg.classList.add("glyph");
  if (color) svg.style.color = color;
  svg.append(group);
  return svg;
}

function picture(url) {
  const img = make("img", { alt: "", draggable: "false" });
  return new Promise((resolve) => {
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

// "pale" or "dark" for a logo that is nearly all one or the other, which needs
// something behind it on a page of its own shade.
export function toneOf(img) {
  const size = 16;
  const context = Object.assign(document.createElement("canvas"), { width: size, height: size }).getContext("2d");
  let light = 0;
  let solid = 0;
  context.drawImage(img, 0, 0, size, size);
  const { data } = context.getImageData(0, 0, size, size);
  for (let i = 0; i < data.length; i += 4) {
    const alpha = data[i + 3] / 255;
    solid += alpha;
    light += alpha * (0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]);
  }
  const average = solid ? light / solid / 255 : 0.5;
  if (average > 0.78) return "pale";
  return average < 0.27 ? "dark" : "";
}

// Draw a search's result on its plate. Resolves to whether it could be.
export async function paint(plate, { source, url }, color = "") {
  const art = url ? await picture(url) : await glyph(source).then((entry) => entry && drawing(entry, color));
  if (!art) return false;
  if (url && source) plate.classList.add(...[toneOf(art)].filter(Boolean).map((tone) => `plate--${tone}`));
  plate.replaceChildren(art);
  return true;
}
