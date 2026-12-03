import "./style.css";
import rawDevices from "./data/devices.json";
import deviceSpecificationUrl from "../Matter/Matter-1.5-Device-Library-Specification.pdf?url";
import type { DeviceType } from "./types";
import { describe, hideTooltip } from "./tooltips";

const devices = rawDevices as DeviceType[];
const categories = [...new Set(devices.map((device) => device.category))];

document.querySelector<HTMLDivElement>("#app")!.innerHTML = `
  <div class="app-shell">
    <aside class="sidebar">
      <a class="brand" href="#"><span class="brand-mark">M</span><strong>Matter Atlas</strong></a>
      <div class="side-label">Device categories</div>
      <nav class="filters" aria-label="Filter by category">
        <button class="filter active" data-category="all"><span>All devices</span><sup>${devices.length}</sup></button>
        ${categories.map((category) => `<button class="filter" data-category="${category}"><span>${category}</span><sup>${devices.filter((d) => d.category === category).length}</sup></button>`).join("")}
      </nav>
      <div class="sidebar-note">
        <span class="status-dot"></span>
        <p><strong>Matter 1.5</strong><br>Device Library Specification</p>
      </div>
    </aside>
    <div class="workspace">
      <header class="topbar">
        <div>
          <p class="eyebrow">Device Library Field Guide</p>
          <h1 id="catalog-title">Devices <span id="result-count" aria-live="polite"></span></h1>
        </div>
        <div class="legend" aria-label="Cluster status legend">
          <span><i class="required-dot"></i> Mandatory</span>
          <span><i class="optional-dot"></i> Optional</span>
          <span><i class="conditional-dot"></i> Conditional</span>
        </div>
      </header>
      <main class="catalog" aria-labelledby="catalog-title">
        <div class="toolbar">
          <label class="search">
            <span>Search</span>
            <input id="search" type="search" placeholder="Search device, ID, or cluster..." autocomplete="off" />
          </label>
          <div class="progress-copy">
            <strong id="completion-count"></strong>
            <p>Direct cluster requirements and conformance</p>
          </div>
        </div>
        <div id="device-grid" class="device-grid"></div>
        <div id="empty" class="empty" hidden>No device types match this view.</div>
      </main>
    </div>
  </div>
  <div id="scrim" class="scrim" hidden></div>
  <aside id="detail" class="detail" aria-labelledby="detail-title" aria-hidden="true"></aside>
`;

const grid = document.querySelector<HTMLDivElement>("#device-grid")!;
const detail = document.querySelector<HTMLElement>("#detail")!;
const scrim = document.querySelector<HTMLDivElement>("#scrim")!;
const search = document.querySelector<HTMLInputElement>("#search")!;
const empty = document.querySelector<HTMLDivElement>("#empty")!;
const resultCount = document.querySelector<HTMLParagraphElement>("#result-count")!;
const completionCount = document.querySelector<HTMLElement>("#completion-count")!;
const completedDevices = new Set<string>(loadStored<string[]>("matter-atlas-completed", []));
const deviceNotes = loadStored<Record<string, string>>("matter-atlas-notes", {});
let activeCategory = "all";
let lastFocused: HTMLElement | null = null;

function loadStored<T>(key: string, fallback: T): T {
  try {
    return JSON.parse(localStorage.getItem(key) ?? "") as T;
  } catch {
    return fallback;
  }
}

function visibleDevices(): DeviceType[] {
  const query = search.value.trim().toLowerCase();
  return devices.filter((device) => {
    const inCategory = activeCategory === "all" || device.category === activeCategory;
    const searchable = `${device.name} ${device.id} ${device.clusters.map((cluster) => cluster.name).join(" ")}`.toLowerCase();
    return inCategory && searchable.includes(query);
  });
}

function render(): void {
  hideTooltip();
  const visible = visibleDevices();
  resultCount.textContent = `(${visible.length} / ${devices.length})`;
  completionCount.textContent = `${completedDevices.size} of ${devices.length} completed`;
  empty.hidden = visible.length > 0;
  grid.innerHTML = visible.map((device, index) => {
    const completed = completedDevices.has(device.id);
    return `
      <article class="device-card${completed ? " completed" : ""}" data-id="${device.id}" style="--delay:${Math.min(index, 12) * 25}ms">
        <span class="device-icon" aria-hidden="true">${device.name.charAt(0)}</span>
        <span class="card-copy">
          <strong>${device.name}</strong>
          <span class="card-meta">${device.id} · ${device.category}</span>
        </span>
        <label class="completion-check" title="Mark ${device.name} as completed">
          <input type="checkbox" ${completed ? "checked" : ""} aria-label="Mark ${device.name} as completed" />
          <span aria-hidden="true"></span>
        </label>
        <span class="cluster-tags">
          ${device.clusters.map((cluster) => `<span class="cluster-tag ${cluster.status}" title="${cluster.role} · ${cluster.id}${cluster.condition ? ` · ${cluster.condition}` : ""}">${cluster.name}${cluster.condition ? `<small>${cluster.condition}</small>` : ""}</span>`).join("") || `<span class="cluster-tag composition">Composed device</span>`}
        </span>
        <button class="open-mark" aria-label="Open ${device.name} details">+</button>
      </article>`;
  }).join("");
  grid.querySelectorAll<HTMLElement>(".device-card").forEach(card => {
    const device = devices.find(item => item.id === card.dataset.id)!;
    describe(card.querySelector(".card-copy strong"), `d/${device.id}`);
    card.querySelectorAll<HTMLElement>(".cluster-tag:not(.composition)").forEach((tag, index) => {
      describe(tag, `c/${device.clusters[index].id}`);
    });
  });
}

function clusterGroup(device: DeviceType, status: "required" | "optional" | "conditional"): string {
  const clusters = device.clusters.filter((cluster) => cluster.status === status);
  if (!clusters.length) return "";
  return `
    <section class="cluster-group">
      <h3>${status} <span>${clusters.length}</span></h3>
      <ul>${clusters.map((cluster) => `
        <li class="cluster-detail">
          <div class="cluster-row"><span>${cluster.id}</span><strong>${cluster.name}</strong><small>${cluster.role}</small></div>
          ${cluster.mandatoryAttributes.length || cluster.optionalAttributes.length || cluster.conditionalAttributes.length ? `
            <div class="attribute-block">
              <h4>Attributes</h4>
              <div class="attribute-tags">
                ${cluster.mandatoryAttributes.map((attribute) => `
                  <span class="attribute-tag required" title="Mandatory · ${attribute.id} · ${attribute.type} · ${attribute.requirementSource === "device" ? "Device-specific requirement" : "Cluster baseline requirement"}">${attribute.name}</span>
                `).join("")}
                ${cluster.optionalAttributes.map((attribute) => `
                  <span class="attribute-tag optional" title="Optional · ${attribute.id} · ${attribute.type} · ${attribute.requirementSource === "device" ? "Device-specific requirement" : "Cluster baseline requirement"}">${attribute.name}</span>
                `).join("")}
                ${cluster.conditionalAttributes.map((attribute) => `
                  <span class="attribute-tag conditional" title="Conditional · ${attribute.id} · ${attribute.type} · ${attribute.condition} · ${attribute.requirementSource === "device" ? "Device-specific requirement" : "Cluster baseline requirement"}">${attribute.name}<small>${attribute.condition}</small></span>
                `).join("")}
              </div>
            </div>` : `<p class="no-attributes">No unconditional mandatory or optional attributes</p>`}
        </li>
      `).join("")}</ul>
    </section>`;
}

function openDetail(device: DeviceType): void {
  hideTooltip();
  lastFocused = document.activeElement as HTMLElement;
  detail.innerHTML = `
    <button class="close" aria-label="Close device details">Close <span>×</span></button>
    <div class="detail-heading">
      <p>${device.category} · Section ${device.section}</p>
      <h2 id="detail-title">${device.name}</h2>
      <code>${device.id}</code>
      <a class="spec-link" href="${deviceSpecificationUrl}#page=${device.pdfPage}" target="_blank" rel="noopener noreferrer" aria-label="Open ${device.name} in the local Matter 1.5 Device Library PDF, page ${device.pdfPage}, in a new tab">Open specification ↗ <small>PDF page ${device.pdfPage}</small></a>
    </div>
    <div class="cluster-list">
      ${clusterGroup(device, "required")}
      ${clusterGroup(device, "optional")}
      ${clusterGroup(device, "conditional")}
      ${device.clusters.length ? "" : `<p class="no-clusters">This composite device type defines its composition through child device types rather than direct cluster requirements.</p>`}
    </div>
    <section class="device-notes">
      <label for="device-note">Device notes</label>
      <textarea id="device-note" data-device-id="${device.id}" placeholder="Add meeting notes, owner, decisions, or next steps..."></textarea>
      <small>Saved automatically in this browser</small>
    </section>
    <p class="detail-note">Attribute statuses apply device-specific requirements, including inherited rules, over the cluster baseline. Requirements apply when the cluster is implemented. Feature-dependent expressions remain conditional until evaluated. Deprecated and provisional-only entries are excluded.</p>`;
  detail.querySelector<HTMLTextAreaElement>("#device-note")!.value = deviceNotes[device.id] ?? "";
  describe(detail.querySelector("#detail-title"), `d/${device.id}`);
  const orderedClusters = ["required", "optional", "conditional"].flatMap(status => device.clusters.filter(cluster => cluster.status === status));
  detail.querySelectorAll<HTMLElement>(".cluster-detail").forEach((row, index) => {
    const cluster = orderedClusters[index];
    describe(row.querySelector(".cluster-row strong"), `c/${cluster.id}`);
    const attributes = [...cluster.mandatoryAttributes, ...cluster.optionalAttributes, ...cluster.conditionalAttributes];
    row.querySelectorAll<HTMLElement>(".attribute-tag").forEach((tag, attributeIndex) => {
      describe(tag, `a/${cluster.id}/${attributes[attributeIndex].id}`);
    });
  });
  detail.setAttribute("aria-hidden", "false");
  scrim.hidden = false;
  requestAnimationFrame(() => document.body.classList.add("panel-open"));
  detail.querySelector<HTMLButtonElement>(".close")!.focus();
}

function closeDetail(): void {
  hideTooltip();
  document.body.classList.remove("panel-open");
  detail.setAttribute("aria-hidden", "true");
  window.setTimeout(() => { scrim.hidden = true; }, 250);
  lastFocused?.focus();
}

document.querySelector(".filters")!.addEventListener("click", (event) => {
  const button = (event.target as HTMLElement).closest<HTMLButtonElement>(".filter");
  if (!button) return;
  document.querySelectorAll(".filter").forEach((item) => item.classList.remove("active"));
  button.classList.add("active");
  activeCategory = button.dataset.category!;
  render();
});

grid.addEventListener("click", (event) => {
  const target = event.target as HTMLElement;
  if (target.closest(".completion-check")) return;
  const card = target.closest<HTMLElement>(".device-card");
  const device = devices.find((item) => item.id === card?.dataset.id);
  if (device) openDetail(device);
});

grid.addEventListener("change", (event) => {
  const checkbox = (event.target as HTMLElement).closest<HTMLInputElement>(".completion-check input");
  const card = checkbox?.closest<HTMLElement>(".device-card");
  if (!checkbox || !card?.dataset.id) return;
  if (checkbox.checked) completedDevices.add(card.dataset.id);
  else completedDevices.delete(card.dataset.id);
  localStorage.setItem("matter-atlas-completed", JSON.stringify([...completedDevices]));
  render();
});

search.addEventListener("input", render);
detail.addEventListener("click", (event) => {
  if ((event.target as HTMLElement).closest(".close")) closeDetail();
});
detail.addEventListener("input", (event) => {
  const textarea = (event.target as HTMLElement).closest<HTMLTextAreaElement>("#device-note");
  if (!textarea?.dataset.deviceId) return;
  deviceNotes[textarea.dataset.deviceId] = textarea.value;
  localStorage.setItem("matter-atlas-notes", JSON.stringify(deviceNotes));
});
scrim.addEventListener("click", closeDetail);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && document.body.classList.contains("panel-open")) closeDetail();
});

render();
