/*
 * Parcel card for Home Assistant dashboards.
 * Bundled with the Parcel App integration; no build step, no dependencies.
 *
 *   type: custom:parcelapp-card
 */

const REFRESH_MS = 60000;

// tone: which theme colour the row uses. rank: sort order, lowest first.
const STATUS = {
  exception: { icon: "mdi:alert-circle-outline", tone: "error", rank: 0, label: "Needs attention" },
  failed_attempt: { icon: "mdi:alert-outline", tone: "warning", rank: 0, label: "Delivery failed" },
  out_for_delivery: { icon: "mdi:truck-fast-outline", tone: "success", rank: 1, label: "Out for delivery" },
  pickup: { icon: "mdi:storefront-outline", tone: "info", rank: 2, label: "Ready for pickup" },
  in_transit: { icon: "mdi:truck-delivery-outline", tone: "info", rank: 3, label: "In transit" },
  info_received: { icon: "mdi:clipboard-text-clock-outline", tone: "neutral", rank: 3, label: "Label created" },
  not_found: { icon: "mdi:help-circle-outline", tone: "neutral", rank: 4, label: "Not found" },
  frozen: { icon: "mdi:snowflake", tone: "neutral", rank: 4, label: "No recent updates" },
  unknown: { icon: "mdi:package-variant-closed", tone: "neutral", rank: 4, label: "Unknown" },
  delivered: { icon: "mdi:package-variant-closed-check", tone: "neutral", rank: 5, label: "Delivered" },
};

const STYLE = `
  :host { display: block; height: 100%; }
  ha-card {
    padding: 16px; height: 100%; box-sizing: border-box; overflow: hidden;
    display: flex; flex-direction: column; container-type: inline-size;
  }
  .header { display: flex; align-items: baseline; justify-content: space-between; gap: 8px; }
  .title { font-size: 1.25rem; font-weight: 500; color: var(--primary-text-color); }
  .summary { font-size: 0.875rem; color: var(--secondary-text-color); margin-top: 2px; }
  .list { margin-top: 8px; flex: 1 1 auto; min-height: 0; overflow-y: auto; }
  .when { display: none; }
  .row {
    display: grid; grid-template-columns: 24px minmax(0, 1fr) auto; column-gap: 12px;
    align-items: center; padding: 10px 0; border-top: 1px solid var(--divider-color);
    cursor: pointer; background: none; border-left: 0; border-right: 0; border-bottom: 0;
    width: 100%; text-align: left; font: inherit; color: inherit;
  }
  .row:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; border-radius: 4px; }
  .name { font-weight: 500; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { font-size: 0.875rem; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .chip { font-size: 0.75rem; padding: 2px 8px; border-radius: 12px; white-space: nowrap; }
  .tone-success { --tone: var(--success-color, #43a047); }
  .tone-warning { --tone: var(--warning-color, #ffa600); }
  .tone-error { --tone: var(--error-color, #db4437); }
  .tone-info { --tone: var(--info-color, #039be5); }
  .tone-neutral { --tone: var(--secondary-text-color); }
  ha-icon { color: var(--tone); --mdc-icon-size: 22px; }
  .chip { color: var(--tone); background: color-mix(in srgb, var(--tone) 14%, transparent); }
  .tone-neutral .chip { background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent); }
  .delivered .name { color: var(--secondary-text-color); font-weight: 400; }
  .details {
    grid-column: 2 / -1; margin-top: 8px; font-size: 0.875rem; color: var(--secondary-text-color);
    display: grid; grid-template-columns: auto minmax(0, 1fr); gap: 2px 12px;
  }
  .details dt { margin: 0; }
  .details dd { margin: 0; color: var(--primary-text-color); overflow-wrap: anywhere; user-select: text; }
  .message { padding: 16px 0 4px; color: var(--secondary-text-color); font-size: 0.875rem; }
  .more { flex: none; padding-top: 8px; font-size: 0.875rem; color: var(--secondary-text-color); border-top: 1px solid var(--divider-color); }
  /* Keep these last so they override the base rules above. */
  @container (max-width: 300px) {
    .chip-time { display: none; }
    .when { display: block; }
    .row { column-gap: 8px; }
  }
  @container (max-width: 240px) {
    .row { grid-template-columns: 24px minmax(0, 1fr); }
    .chip { grid-column: 2; justify-self: start; margin-top: 4px; }
  }
`;

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function daysBetween(fromIso, toIso) {
  const from = Date.parse(`${fromIso}T00:00:00Z`);
  const to = Date.parse(`${toIso}T00:00:00Z`);
  if (Number.isNaN(from) || Number.isNaN(to)) return null;
  return Math.round((to - from) / 86400000);
}

class ParcelAppCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._data = null;
    this._error = null;
    this._open = new Set();
    this._timer = null;
    this._loading = false;
  }

  static getStubConfig() {
    return { title: "Parcels" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "show_delivered", selector: { boolean: {} } },
        { name: "max_items", selector: { number: { min: 1, max: 50, mode: "box" } } },
        { name: "entry_id", selector: { config_entry: { integration: "parcelapp" } } },
      ],
      computeLabel: (field) =>
        ({
          title: "Title",
          show_delivered: "Show delivered parcels",
          max_items: "Maximum parcels shown",
          entry_id: "Parcel account (all accounts when empty)",
        })[field.name],
    };
  }

  setConfig(config) {
    if (config.max_items !== undefined && !(Number(config.max_items) >= 1)) {
      throw new Error("max_items must be 1 or more");
    }
    this._config = { title: "Parcels", show_delivered: true, ...config };
    this._render();
    if (this._hass && this.isConnected) this._load();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first && this.isConnected) this._load();
  }

  connectedCallback() {
    this._render();
    if (this._hass) this._load();
    this._timer = window.setInterval(() => this._load(), REFRESH_MS);
  }

  disconnectedCallback() {
    window.clearInterval(this._timer);
    this._timer = null;
  }

  getCardSize() {
    const count = this._data ? this._visible().length : 3;
    return Math.max(2, 1 + count);
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, min_rows: 2 };
  }

  async _load() {
    if (!this._hass || this._loading) return;
    this._loading = true;
    const message = { type: "parcelapp/deliveries" };
    if (this._config.entry_id) message.entry_id = this._config.entry_id;
    try {
      this._data = await this._hass.callWS(message);
      this._error = null;
    } catch (err) {
      this._error = (err && err.message) || "Could not load parcels";
    } finally {
      this._loading = false;
    }
    this._render();
  }

  _visible() {
    const today = this._data.today;
    let items = this._data.deliveries.slice();
    if (!this._config.show_delivered) {
      items = items.filter((item) => item.status !== "delivered");
    }
    const rank = (item) => (STATUS[item.status] || STATUS.unknown).rank;
    const days = (item) => {
      const diff = item.expected_date ? daysBetween(today, item.expected_date) : null;
      return diff === null ? Number.MAX_SAFE_INTEGER : diff;
    };
    return items.sort((a, b) => rank(a) - rank(b) || days(a) - days(b));
  }

  _language() {
    return (this._hass && this._hass.locale && this._hass.locale.language) || navigator.language;
  }

  _formatDay(iso) {
    const diff = daysBetween(this._data.today, iso);
    if (diff === 0) return "Today";
    if (diff === 1) return "Tomorrow";
    if (diff === -1) return "Yesterday";
    const date = new Date(`${iso}T12:00:00`);
    const options =
      diff > 1 && diff < 7
        ? { weekday: "short" }
        : { month: "short", day: "numeric" };
    return new Intl.DateTimeFormat(this._language(), options).format(date);
  }

  _formatTime(clock) {
    const [hour, minute] = clock.split(":").map(Number);
    const date = new Date(2000, 0, 1, hour, minute);
    return new Intl.DateTimeFormat(this._language(), { hour: "numeric", minute: "2-digit" }).format(date);
  }

  _etaTime(item) {
    if (!item.expected_date || !item.expected_time) return null;
    if (item.expected_time_end) {
      return `${this._formatTime(item.expected_time)} – ${this._formatTime(item.expected_time_end)}`;
    }
    return item.expected_time !== "00:00" ? this._formatTime(item.expected_time) : null;
  }

  _eta(item) {
    if (!item.expected_date) return null;
    const time = this._etaTime(item);
    const day = this._formatDay(item.expected_date);
    return time ? `${day}, ${time}` : day;
  }

  // Whether the chip shows the expected date (true) or a status label (false).
  _chipShowsEta(item) {
    return (
      !["exception", "failed_attempt", "not_found", "frozen", "delivered", "pickup"].includes(item.status) &&
      Boolean(item.expected_date)
    );
  }

  _chip(item, status) {
    if (!this._chipShowsEta(item)) {
      return el("span", "chip", item.status === "pickup" ? "Pick up" : status.label);
    }
    const chip = el("span", "chip", this._formatDay(item.expected_date));
    const time = this._etaTime(item);
    // The time moves to its own line under the name when the card is narrow.
    if (time) chip.append(el("span", "chip-time", `, ${time}`));
    return chip;
  }

  _row(item) {
    const status = STATUS[item.status] || STATUS.unknown;
    const key = `${item.entry_id}|${item.carrier_code}|${item.tracking_number}`;
    const open = this._open.has(key);

    const row = el("button", `row tone-${status.tone}${item.status === "delivered" ? " delivered" : ""}`);
    row.type = "button";
    row.setAttribute("aria-expanded", String(open));
    row.addEventListener("click", () => {
      if (window.getSelection && String(window.getSelection())) return;
      if (open) this._open.delete(key);
      else this._open.add(key);
      this._render();
    });

    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", status.icon);
    row.append(icon);

    const text = el("div");
    text.style.minWidth = "0";
    text.append(el("div", "name", item.description || item.tracking_number || "Parcel"));
    const sub = [item.carrier, item.event || status.label].filter(Boolean).join(" · ");
    text.append(el("div", "sub", sub));
    if (this._chipShowsEta(item) && this._etaTime(item)) {
      text.append(el("div", "sub when", this._etaTime(item)));
    }
    row.append(text);

    row.append(this._chip(item, status));

    if (open) {
      const details = el("dl", "details");
      const add = (label, value) => {
        if (!value) return;
        details.append(el("dt", null, label), el("dd", null, value));
      };
      add("Status", status.label);
      add("Expected", this._eta(item));
      add("Carrier", item.carrier || item.carrier_code);
      add("Tracking", item.tracking_number);
      add("Last update", [item.event, item.event_location, item.event_date].filter(Boolean).join(" · "));
      row.append(details);
    }
    return row;
  }

  _render() {
    const root = this.shadowRoot;
    root.replaceChildren();
    const style = document.createElement("style");
    style.textContent = STYLE;
    const card = document.createElement("ha-card");
    root.append(style, card);

    const header = el("div", "header");
    const heading = el("div");
    if (this._config.title) heading.append(el("div", "title", this._config.title));
    header.append(heading);
    card.append(header);

    if (this._error) {
      card.append(el("div", "message", `${this._error}.`));
      return;
    }
    if (!this._data) {
      card.append(el("div", "message", "Loading parcels…"));
      return;
    }

    const all = this._data.deliveries;
    const active = all.filter((item) => item.status !== "delivered");
    const today = active.filter((item) => item.expected_date === this._data.today).length;
    const parts = [`${active.length} active`];
    if (today) parts.push(`${today} arriving today`);
    heading.append(el("div", "summary", parts.join(" · ")));

    const items = this._visible();
    if (!items.length) {
      card.append(el("div", "message", "No parcels on the way."));
      return;
    }
    const limit = Number(this._config.max_items) || items.length;
    const list = el("div", "list");
    items.slice(0, limit).forEach((item) => list.append(this._row(item)));
    card.append(list);
    if (items.length > limit) {
      card.append(el("div", "more", `${items.length - limit} more not shown`));
    }
  }
}

if (!customElements.get("parcelapp-card")) {
  customElements.define("parcelapp-card", ParcelAppCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "parcelapp-card")) {
  window.customCards.push({
    type: "parcelapp-card",
    name: "Parcel card",
    description: "Lists your Parcel deliveries with status and expected date.",
    preview: true,
    documentationURL: "https://github.com/jmdevita/parcel-ha#dashboard-card",
  });
}
