/* A tag's page: renaming it, and taking it off everything. */
import { api } from "../ui/js/api.js";
import { ask } from "../ui/js/ask.js";
import { formError } from "../ui/js/dom.js";
import { toastError } from "../ui/js/toast.js";

const rename = document.getElementById("tag-rename");
const remove = document.getElementById("tag-delete");

rename?.addEventListener("submit", (event) => {
  event.preventDefault();
  api("/tags/rename", { name: rename.dataset.name, new: rename.elements.new.value })
    .then(({ name }) => location.assign(`/tags/${name.split("/").map(encodeURIComponent).join("/")}`))
    .catch((err) => formError(rename.querySelector(".form-error"), err.message));
});

// Also Settings > Tags (tag-settings.js).
export async function removeTag(name, done) {
  const yes = await ask({
    title: `Remove #${name} from everything?`,
    text: "The records stay. Where a document has it in its text, the word stays without the #.",
    action: "Remove the tag",
    danger: true,
  });
  if (yes) api("/tags/delete", { name }).then(done).catch(toastError);
}

remove?.addEventListener("click", () => removeTag(remove.dataset.name, () => location.assign("/tags")));
