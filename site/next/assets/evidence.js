/*
  Starts the evidence sections of the /next/ pages.

  The results charts are already in the page as HTML and SVG, written by
  tools/site_evidence.mjs, so with scripts on their tables only fold away, one
  click from each chart; without scripts they stay open. The explorer of the
  Lintas bahasa (Across languages) section loads its script and its data only
  when the reader comes within two screens of it; until then, and if it never
  comes, the first sentence stays as a table.
*/

for (const details of document.querySelectorAll("details[data-ev-table]")) details.open = false;

const across = document.querySelector("[data-across]");
if (across) {
  /*
    Until the live explorer is drawn, its table is folded as it will be, and
    two empty boxes keep the room of its buttons, and of its picture, card and
    hint (assets/evidence.css sizes them), so the page does not move when it
    comes. If it never comes, the table opens again.
  */
  const table = across.querySelector("[data-across-table]");
  const rooms = [["controls", "[data-across-where]", "before"], ["body", "[data-across-result]", "after"]].map(([kind, anchor, side]) => {
    const box = document.createElement("div");
    box.className = `across__room across__room--${kind}`;
    across.querySelector(anchor)?.[side](box);
    return box;
  });
  if (table) table.open = false;
  const restore = () => {
    for (const box of rooms) box.remove();
    if (table && across.dataset.lazy !== "ready") table.open = true;
  };
  let started = false;
  const start = () => {
    if (started) return;
    started = true;
    import("./across.js")
      .then((module) => module.explore(across))
      .catch((error) => {
        across.dataset.lazy = "failed";
        console.warn(`The explorer keeps its first sentence as a table: ${error.message}`);
      })
      .finally(restore);
  };
  if ("IntersectionObserver" in window) {
    const watch = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        watch.disconnect();
        start();
      }
    }, { rootMargin: "200% 0px" });
    watch.observe(across);
  } else {
    start();
  }
}
