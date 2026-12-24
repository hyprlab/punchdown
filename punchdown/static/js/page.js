/* The screen: the regions of the page that change from one to the next
 * (app.html), fetched on their own (?partial=1) and swapped in. A screen
 * swapped out can be kept, nodes and all, and put back as it was. */
const regions = () => [...document.querySelectorAll("#content [data-region]")];

export async function fetchScreen(url) {
  const address = new URL(url, location.href);
  address.searchParams.set("partial", "1");
  let response;
  try {
    response = await fetch(address, { headers: { Accept: "text/html" } });
  } catch {
    throw new Error("Can't reach the server.");
  }
  // Signed out since: the answer is the sign-in page, which belongs in the window.
  if (response.redirected) location.assign(url);
  if (!response.ok) throw new Error("Something went wrong.");
  const holder = document.createElement("template");
  holder.innerHTML = await response.text();
  return holder.content;
}

export function showScreen(screen) {
  const title = screen.querySelector("title");
  if (title) document.title = title.textContent;
  for (const region of regions()) {
    const next = screen.querySelector(`[data-region="${region.dataset.region}"]`);
    region.replaceChildren(...(next ? next.childNodes : []));
  }
}

// Take the screen off the page; the function it returns puts it back.
export function keepScreen() {
  const kept = regions().map((region) => [region, [...region.childNodes]]);
  const { title } = document;
  const at = window.scrollY;
  return () => {
    kept.forEach(([region, nodes]) => region.replaceChildren(...nodes));
    document.title = title;
    window.scrollTo(0, at);
  };
}
