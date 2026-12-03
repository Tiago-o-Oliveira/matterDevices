let descriptions: Promise<Record<string, string>> | undefined;
let active: HTMLElement | null = null;
let dismissTimer: ReturnType<typeof setTimeout> | undefined;
const tooltip = document.createElement("div");
tooltip.id = "description-tooltip";
tooltip.className = "description-tooltip";
tooltip.setAttribute("role", "tooltip");
tooltip.hidden = true;
document.body.append(tooltip);

export function hideTooltip(): void {
  clearTimeout(dismissTimer);
  active?.removeAttribute("aria-describedby");
  active = null;
  tooltip.hidden = true;
}

export function describe(element: HTMLElement | null, key: string): void {
  if (!element) return;
  element.dataset.description = key;
  element.dataset.descriptionMeta = element.title;
  element.removeAttribute("title");
  element.tabIndex = 0;
}

async function show(element: HTMLElement): Promise<void> {
  hideTooltip();
  active = element;
  tooltip.textContent = "Loading description…";
  element.setAttribute("aria-describedby", tooltip.id);
  tooltip.hidden = false;
  position(element);
  try {
    descriptions ??= import("./data/descriptions.json").then(module => module.default);
    const data = await descriptions;
    if (active !== element) return;
    const description = data[element.dataset.description!] || "No description available in the source model.";
    tooltip.textContent = [description, element.dataset.descriptionMeta].filter(Boolean).join("\n\n");
    position(element);
  } catch {
    descriptions = undefined;
    if (active === element) tooltip.textContent = "Description could not be loaded. Try again.";
  }
}

function position(element: HTMLElement): void {
  const rect = element.getBoundingClientRect();
  tooltip.style.left = `${Math.max(8, Math.min(rect.left, innerWidth - tooltip.offsetWidth - 8))}px`;
  tooltip.style.top = `${Math.max(8, rect.bottom + tooltip.offsetHeight + 8 < innerHeight ? rect.bottom + 8 : rect.top - tooltip.offsetHeight - 8)}px`;
}

document.addEventListener("pointerover", event => {
  if (event.pointerType === "touch") return;
  if (event.target === tooltip || active?.contains(event.target as Node)) clearTimeout(dismissTimer);
  const element = (event.target as HTMLElement).closest<HTMLElement>("[data-description]");
  if (element && active !== element) void show(element);
});
document.addEventListener("pointerout", event => {
  if (active?.contains(event.target as Node) && !active.contains(event.relatedTarget as Node) && event.relatedTarget !== tooltip) dismissTimer = setTimeout(hideTooltip, 150);
  if (event.target === tooltip && event.relatedTarget !== active) hideTooltip();
});
document.addEventListener("focusout", event => {
  if (active?.contains(event.target as Node)) hideTooltip();
});
document.addEventListener("focusin", event => {
  const element = (event.target as HTMLElement).closest<HTMLElement>("[data-description]");
  if (element) void show(element);
  else hideTooltip();
});
document.addEventListener("click", event => {
  const element = (event.target as HTMLElement).closest<HTMLElement>("[data-description]");
  if (element) {
    event.stopPropagation();
    void show(element);
  } else hideTooltip();
}, true);
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && active) {
    hideTooltip();
    event.stopImmediatePropagation();
  }
}, true);
document.addEventListener("scroll", hideTooltip, true);
window.addEventListener("resize", hideTooltip);
