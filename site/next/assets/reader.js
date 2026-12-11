/*
  The proposal reader on the /next/ pages.

  tools/site_reader.mjs writes every synthetic proposal with text into the
  page, each with its own link: one read in full, the others in a list below
  it. This script shows one proposal at a time where the first one stands,
  and moves to another when the reader follows its link: from the list, from
  the proposals closest to it, or to the one before or after it. The address
  keeps the proposal's link, so Back returns to the one read before, and in
  the list the arrow keys, Home and End move between proposals. It adds no
  words of its own; without it, every proposal stays in the page.
*/

const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");

/* "#usulan-Sintetis_018" reads as "usulan-Sintetis_018". */
function idOf(hash) {
  try {
    return decodeURIComponent(String(hash || "").replace(/^#/, ""));
  } catch {
    return "";
  }
}

function reader(root) {
  const pane = root.querySelector("[data-reader-pane]");
  const index = root.querySelector("[data-reader-index]");
  const first = pane?.querySelector(":scope > .reader-view");
  if (!index || !first) return;

  /* Every proposal goes where the first one stands; the list keeps only their links. */
  const rest = root.querySelector("[data-reader-rest]");
  if (rest) {
    pane.append(...rest.querySelectorAll(":scope > .reader-view"));
    rest.remove();
  }
  const views = new Map([...pane.querySelectorAll(":scope > .reader-view")].map((view) => [view.id, view]));
  const links = [...index.querySelectorAll('a[href^="#"]')];
  let current = "";

  function show(id) {
    const view = views.get(id);
    if (!view || id === current) return view;
    for (const [key, node] of views) node.hidden = key !== id;
    current = id;
    for (const link of links) {
      const on = idOf(link.getAttribute("href")) === id;
      link.tabIndex = on ? 0 : -1;
      if (on) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
    return view;
  }

  /* Bring a proposal into view when it is not, and give its title the focus when the reader asked for it. */
  function bring(view, focus) {
    const top = view.getBoundingClientRect().top;
    if (top < 0 || top > innerHeight * 0.5) view.scrollIntoView({ block: "start", behavior: lessMotion.matches ? "auto" : "smooth" });
    if (focus) view.querySelector(".reader-view__title")?.focus({ preventScroll: true });
  }

  root.classList.add("is-live");
  for (const node of root.querySelectorAll("[data-reader-live]")) node.hidden = false;

  const asked = idOf(location.hash);
  if (views.has(asked)) bring(show(asked), false);
  else show(first.id);

  root.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest('a[href^="#"]');
    const id = link ? idOf(link.getAttribute("href")) : "";
    if (!views.has(id)) return;
    event.preventDefault();
    if (id !== current) history.pushState(null, "", `#${id}`);
    bring(show(id), true);
  });

  /* Back and Forward, and a link typed into the address bar. */
  addEventListener("popstate", () => {
    const id = location.hash ? idOf(location.hash) : first.id;
    if (views.has(id) && id !== current) bring(show(id), false);
  });

  index.addEventListener("keydown", (event) => {
    const at = links.indexOf(document.activeElement);
    const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: links.length - 1 }[event.key];
    if (at < 0 || to === undefined || to < 0 || to >= links.length) return;
    event.preventDefault();
    links[at].tabIndex = -1;
    links[to].tabIndex = 0;
    links[to].focus();
  });
}

for (const root of document.querySelectorAll("[data-reader]")) reader(root);
