/*
  Starts the evidence sections of the /next/ pages.

  The results charts are already in the page as HTML and SVG, written by
  tools/site_evidence.mjs, so with scripts on their tables only fold away, one
  click from each chart; without scripts they stay open. The explorer of the
  Lintas bahasa (Across languages) section loads its script and its data only
  when the reader comes near it; until then, and if it never comes, the first
  sentence stays as a table.
*/

for (const details of document.querySelectorAll("details[data-ev-table]")) details.open = false;

const across = document.querySelector("[data-across]");
if (across) {
  let started = false;
  const start = () => {
    if (started) return;
    started = true;
    import("./across.js")
      .then((module) => module.explore(across))
      .catch((error) => {
        across.dataset.lazy = "failed";
        console.warn(`The explorer keeps its first sentence as a table: ${error.message}`);
      });
  };
  if ("IntersectionObserver" in window) {
    const watch = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) {
        watch.disconnect();
        start();
      }
    }, { rootMargin: "100% 0px" });
    watch.observe(across);
  } else {
    start();
  }
}
