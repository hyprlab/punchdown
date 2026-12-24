/* Where icons come from, and how each place is searched. */
import { get } from "../ui/js/api.js";

export const SOURCES = {
  all: { find: "Search every icon", title: "Search every icon", text: "Your uploads, app logos, Material, Font Awesome and 200,000 more from Iconify." },
  logos: { find: "Search app logos", browse: true, plain: "App logos keep their own colors." },
  mdi: { find: "Search Material", title: "Search Material Design Icons", text: "7,000 plain symbols, in any color you like." },
  fa: { find: "Search Font Awesome", title: "Search Font Awesome", text: "The free solid, regular and brand sets." },
  iconify: { find: "Search Iconify", title: "Search Iconify", text: "Over 200,000 icons from 150 sets." },
  uploads: { find: "Search your uploads", browse: true, plain: "Uploads keep their own colors." },
};
const SETS = { mdi: "Material", "simple-icons": "Simple Icons", "fa6-solid": "Font Awesome", "fa6-regular": "Font Awesome", "fa6-brands": "Font Awesome" };
const MOST_LOGOS = 240;
const RETRY = 60000;
let logos = null;
let failedAt = 0;

// The name of every app logo, asked for once.
function logoFiles() {
  logos ||= get("/artwork/logos").then((data) => data.found);
  logos.catch(() => { logos = null; failedAt = Date.now(); });
  return logos;
}

const has = (query) => (text) => query.toLowerCase().split(/\s+/).every((word) => text.toLowerCase().includes(word));
const logo = (file) => ({ source: file, url: `/artwork/logos/${file}`, label: file.replace(/\.svg$/, ""), from: "App logo" });

async function appLogos(query, most) {
  const found = (await logoFiles()).filter(has(query));
  // plex.svg before plexamp.svg before nginx-proxy-for-plex.svg.
  const rank = (file) => (file === `${query}.svg` ? 0 : file.startsWith(query) ? 1 : 2);
  if (query) found.sort((a, b) => rank(a) - rank(b));
  return { total: found.length, icons: found.slice(0, most).map(logo) };
}

export async function uploads(query = "") {
  const { found } = await get("/artwork/uploads");
  return found.filter((file) => has(query)(file.name)).map((file) => ({ upload: file.id, icon: file.icon, url: file.icon, label: file.name, from: "Your upload" }));
}

async function iconify(query, set = "") {
  const { found } = await get(`/artwork/search?${new URLSearchParams({ q: query, set })}`);
  return found.map((source) => {
    const [prefix, name] = source.split(":");
    return { source, label: name, from: SETS[prefix] || prefix };
  });
}

// Uploads and logos at once, then the rest, which may not come.
async function* everywhere(query) {
  const rest = iconify(query);
  rest.catch(() => {}); // reported below, once these are up
  const [mine, { icons }] = await Promise.all([uploads(query), appLogos(query, 24).catch(() => ({ icons: [] }))]);
  const here = [...mine, ...icons];
  yield { done: false, icons: here };
  try {
    yield { done: true, icons: [...here, ...(await rest)] };
  } catch (problem) {
    if (!here.length) throw problem;
    yield { done: true, icons: here, note: problem.message };
  }
}

// Yields { icons, done, note } as the answers come in.
export async function* search(place, query) {
  if (place === "uploads") {
    yield { done: true, icons: await uploads(query) };
  } else if (place === "logos") {
    const { icons, total } = await appLogos(query, MOST_LOGOS);
    yield { done: true, icons, note: total > icons.length ? `${icons.length} of ${total.toLocaleString()}. Type to narrow them down.` : "" };
  } else if (place === "all") {
    yield* everywhere(query);
  } else if (place === "fa") {
    const sets = await Promise.all(["fa6-solid", "fa6-regular", "fa6-brands"].map((set) => iconify(query, set)));
    yield { done: true, icons: sets.flat() };
  } else {
    yield { done: true, icons: await iconify(query, place === "mdi" ? "mdi" : "") };
  }
}

// "Home Assistant (copy)": home-assistant, and the files that start so.
function scored(name) {
  const words = name.toLowerCase().replace(/\(.*?\)/g, "").match(/[a-z0-9]+/g) || [];
  const slug = words.join("-");
  return (file) => {
    const stem = file.replace(/\.svg$/, "");
    if (stem === slug || stem === words.join("")) return 0;
    if (stem.startsWith(`${slug}-`)) return 1;
    return words[0].length > 3 && (stem === words[0] || stem.startsWith(`${words[0]}-`)) ? 2 : 9;
  };
}

// The logos that go by any of these names, the best of each first.
export async function logosFor(names) {
  // Asked while typing, so a library that can't be reached is left alone a while.
  if (Date.now() - failedAt < RETRY) return [];
  const files = await logoFiles().catch(() => []);
  const found = names.filter((name) => /[a-z0-9]{3}/i.test(name)).flatMap((name) => {
    const score = scored(name);
    return files.map((file) => [score(file), file]).filter(([rank]) => rank < 9)
      .sort((a, b) => a[0] - b[0] || a[1].length - b[1].length).slice(0, 4).map(([, file]) => file);
  });
  return [...new Set(found)].slice(0, 6).map(logo);
}
