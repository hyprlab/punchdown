/* Sending a file: the one call that isn't JSON (../ui/js/api.js has the rest). */
// A photo as a card or a form shows it (files.py).
export const smallOf = (url) => `${url}?small=1`;

export async function sendFile(url, file, more = {}) {
  const body = new FormData();
  if (file) body.append("file", file);
  Object.entries(more).forEach(([name, value]) => { if (value) body.append(name, value); });
  const csrf = document.querySelector('meta[name="csrf"]').content;
  let response;
  try {
    response = await fetch(url, { method: "POST", headers: { "X-CSRF": csrf }, body });
  } catch {
    throw new Error("Can't reach the server.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || "That file can't be used.");
  return data;
}
