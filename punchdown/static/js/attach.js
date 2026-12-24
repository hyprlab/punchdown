/* Attaching a document that already exists to the hardware or software on
 * screen: a search in a popover. */
import { api } from "../ui/js/api.js";
import { toastError } from "../ui/js/toast.js";
import { lookUp, pickButton } from "./suggest.js";

const pop = document.querySelector("[data-attach]");

if (pop) {
  const input = pop.querySelector("input");
  const picks = pop.querySelector(".picks");
  const show = async () => {
    const typed = input.value;
    const found = await lookUp("document", typed.trim());
    if (input.value !== typed) return;
    picks.replaceChildren(...found.map((item) => {
      const button = pickButton({ ...item, hint: "" });
      button.addEventListener("click", () => {
        api(pop.dataset.attach, { document_id: item.value }).then(() => location.reload()).catch(toastError);
      });
      return button;
    }));
    if (!found.length) picks.textContent = "No document has that in its title.";
  };
  input.addEventListener("input", show);
  input.addEventListener("keydown", (event) => { if (event.key === "Enter") picks.querySelector("button")?.click(); });
  pop.addEventListener("toggle", (event) => { if (event.newState === "open") { show(); input.focus(); } });
}
