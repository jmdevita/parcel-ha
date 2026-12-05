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

// How long a delivered parcel stays on the card. The value is the number of
// days counted from the delivery day, so 1 means "gone the next day".
const DELIVERED_MODES = {
  hide: { days: 0, label: "Never show" },
  "1_day": { days: 1, label: "Hide after 1 day" },
  "3_days": { days: 3, label: "Hide after 3 days" },
  "7_days": { days: 7, label: "Hide after 7 days" },
  always: { days: Infinity, label: "Always show" },
};
const DEFAULT_DELIVERED = "1_day";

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
    align-items: center; padding: 10px 0; cursor: pointer; background: none; border: 0;
    width: 100%; text-align: left; font: inherit; color: inherit;
  }
  .item { border-top: 1px solid var(--divider-color); }
  .row:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; border-radius: 4px; }
  .name { font-weight: 500; color: var(--primary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .sub { font-size: 0.875rem; color: var(--secondary-text-color); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .place { display: flex; align-items: center; gap: 4px; }
  .place span { min-width: 0; overflow: hidden; text-overflow: ellipsis; }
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
  .details { padding: 0 0 12px; font-size: 0.875rem; color: var(--secondary-text-color); }
  .details .event { color: var(--primary-text-color); overflow-wrap: anywhere; }
  .details .meta { overflow-wrap: anywhere; }
  .tracking {
    display: flex; align-items: center; gap: 8px; margin-top: 8px; padding: 2px 4px 2px 10px;
    border-radius: 8px; background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent);
  }
  .tracking .number {
    flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
    font-family: var(--code-font-family, ui-monospace, monospace); font-size: 0.8125rem;
    color: var(--primary-text-color); user-select: all;
  }
  .copy {
    flex: none; display: inline-flex; align-items: center; justify-content: center;
    width: 32px; height: 32px; padding: 0; border: 0; border-radius: 50%;
    background: none; color: var(--secondary-text-color); cursor: pointer;
  }
  .copy:focus-visible { outline: 2px solid var(--primary-color); }
  .place ha-icon { flex: none; --mdc-icon-size: 16px; color: inherit; opacity: 0.7; }
  .copy ha-icon { --mdc-icon-size: 18px; color: inherit; }
  .copy.done { color: var(--success-color, #43a047); }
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
    this._copied = null;
    this._copiedTimer = null;
  }

  static getStubConfig() {
    return { title: "Parcels", delivered: DEFAULT_DELIVERED };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        {
          name: "delivered",
          selector: {
            select: {
              mode: "dropdown",
              options: Object.entries(DELIVERED_MODES).map(([value, mode]) => ({ value, label: mode.label })),
            },
          },
        },
        { name: "max_items", selector: { number: { min: 1, max: 50, mode: "box" } } },
        { name: "entry_id", selector: { config_entry: { integration: "parcelapp" } } },
      ],
      computeLabel: (field) =>
        ({
          title: "Title",
          delivered: "Delivered parcels (hidden after 1 day when empty)",
          max_items: "Maximum parcels shown",
          entry_id: "Parcel account (all accounts when empty)",
        })[field.name],
    };
  }

  setConfig(config) {
    if (config.max_items !== undefined && !(Number(config.max_items) >= 1)) {
      throw new Error("max_items must be 1 or more");
    }
    if (config.delivered !== undefined && !(config.delivered in DELIVERED_MODES)) {
      throw new Error(`delivered must be one of: ${Object.keys(DELIVERED_MODES).join(", ")}`);
    }
    this._config = { title: "Parcels", ...config };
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
    window.clearTimeout(this._copiedTimer);
    this._timer = null;
  }

  getCardSize() {
    const count = this._data ? this._visible().length : 3;
    // Rows are up to three lines tall, so each takes about a unit and a half.
    return Math.max(2, 1 + Math.ceil(count * 1.5));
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

  _deliveredDays() {
    const { delivered, show_delivered: legacy } = this._config;
    if (delivered) return DELIVERED_MODES[delivered].days;
    // Cards saved before the dropdown existed used a yes/no option.
    if (legacy === false) return DELIVERED_MODES.hide.days;
    if (legacy === true) return DELIVERED_MODES.always.days;
    return DELIVERED_MODES[DEFAULT_DELIVERED].days;
  }

  // Days since delivery, or null when the carrier's date could not be read.
  _deliveredAgo(item) {
    return item.delivered_date ? daysBetween(item.delivered_date, this._data.today) : null;
  }

  _visible() {
    const today = this._data.today;
    const keepDays = this._deliveredDays();
    const items = this._data.deliveries.filter((item) => {
      if (item.status !== "delivered") return true;
      if (keepDays === 0) return false;
      const ago = this._deliveredAgo(item);
      // With no readable delivery date the parcel stays until Parcel drops it.
      return ago === null || ago < keepDays;
    });
    const rank = (item) => (STATUS[item.status] || STATUS.unknown).rank;
    const days = (item) => {
      const diff = item.expected_date ? daysBetween(today, item.expected_date) : null;
      return diff === null ? Number.MAX_SAFE_INTEGER : diff;
    };
    return items.sort((a, b) => rank(a) - rank(b) || days(a) - days(b));
  }

  // The date and time settings from the user's Home Assistant profile.
  _locale() {
    return (this._hass && this._hass.locale) || {};
  }

  // The locale to format with: the profile's language, or the browser's own
  // when the setting is "system".
  _language(setting) {
    return setting === "system" ? undefined : this._locale().language || navigator.language;
  }

  // "4 Dec" style, in the profile language's own order.
  _formatShort(date) {
    return new Intl.DateTimeFormat(this._language(this._locale().date_format), {
      month: "short",
      day: "numeric",
    }).format(date);
  }

  // A full numeric date in the profile's date order (DMY, MDY or YMD), or the
  // language's own order when the profile follows the language or system.
  _formatNumeric(date) {
    const setting = this._locale().date_format;
    const parts = new Intl.DateTimeFormat(this._language(setting), {
      year: "numeric",
      month: "numeric",
      day: "numeric",
    }).formatToParts(date);
    const order = { DMY: ["day", "month", "year"], MDY: ["month", "day", "year"], YMD: ["year", "month", "day"] }[setting];
    if (!order) return parts.map((part) => part.value).join("");
    const literal = parts.find((part) => part.type === "literal");
    const value = (type) => parts.find((part) => part.type === type).value;
    return order.map(value).join(literal ? literal.value : "/");
  }

  _formatDay(iso) {
    const diff = daysBetween(this._data.today, iso);
    if (diff === 0) return "Today";
    if (diff === 1) return "Tomorrow";
    if (diff === -1) return "Yesterday";
    const date = new Date(`${iso}T12:00:00`);
    if (diff > 1 && diff < 7) {
      return new Intl.DateTimeFormat(this._language(this._locale().date_format), { weekday: "short" }).format(date);
    }
    // "4 Dec" has no year, so dates more than about six months away get one.
    if (Math.abs(diff) > 182) return this._formatNumeric(date);
    return this._formatShort(date);
  }

  _formatTime(clock) {
    const [hour, minute] = clock.split(":").map(Number);
    const setting = this._locale().time_format;
    const options = { hour: "numeric", minute: "2-digit" };
    if (setting === "12" || setting === "24") options.hour12 = setting === "12";
    return new Intl.DateTimeFormat(this._language(setting), options).format(new Date(2000, 0, 1, hour, minute));
  }

  // When the latest event happened, in the profile's format. When the
  // integration couldn't be sure of the date, the carrier's own text.
  _eventWhen(item) {
    if (!item.event_at) return item.event_date || null;
    const day = this._formatDay(item.event_at.slice(0, 10));
    const clock = item.event_at.slice(11, 16);
    // Midnight almost always means the carrier gave no time.
    return clock && clock !== "00:00" ? `${day}, ${this._formatTime(clock)}` : day;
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
    if (item.status === "delivered") {
      const ago = this._deliveredAgo(item);
      const when = ago === 0 ? " today" : ago === 1 ? " yesterday" : "";
      return el("span", "chip", `Delivered${when}`);
    }
    if (!this._chipShowsEta(item)) {
      return el("span", "chip", item.status === "pickup" ? "Pick up" : status.label);
    }
    const chip = el("span", "chip", this._formatDay(item.expected_date));
    const time = this._etaTime(item);
    // The time moves to its own line under the name when the card is narrow.
    if (time) chip.append(el("span", "chip-time", `, ${time}`));
    return chip;
  }

  _copyWithSelection(text) {
    // Fallback for plain http, where the clipboard API is not available.
    const area = document.createElement("textarea");
    area.value = text;
    area.style.position = "fixed";
    area.style.opacity = "0";
    this.shadowRoot.append(area);
    area.select();
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch (err) {
      copied = false;
    }
    area.remove();
    return copied;
  }

  async _copy(key, text) {
    let copied = false;
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        copied = true;
      } catch (err) {
        copied = false;
      }
    }
    if (!copied) copied = this._copyWithSelection(text);
    // If the browser refuses both, the number can still be selected by hand.
    if (!copied) return;
    this._copied = key;
    this._render();
    window.clearTimeout(this._copiedTimer);
    this._copiedTimer = window.setTimeout(() => {
      this._copied = null;
      this._render();
    }, 1500);
  }

  _details(item, status, key) {
    const details = el("div", "details");
    if (item.event) details.append(el("div", "event", item.event));
    // The location is already on the row itself.
    const when = this._eventWhen(item);
    if (when) details.append(el("div", "meta", when));
    // The chip shows a status label for these, so the date would be lost.
    if (!this._chipShowsEta(item) && this._eta(item) && item.status !== "delivered") {
      details.append(el("div", "meta", `Expected ${this._eta(item)}`));
    }
    if (item.tracking_number) {
      const copied = this._copied === key;
      const box = el("div", "tracking");
      box.append(el("span", "number", item.tracking_number));
      const button = el("button", `copy${copied ? " done" : ""}`);
      button.type = "button";
      button.setAttribute("aria-label", copied ? "Copied" : "Copy tracking number");
      button.title = copied ? "Copied" : "Copy tracking number";
      const icon = document.createElement("ha-icon");
      icon.setAttribute("icon", copied ? "mdi:check" : "mdi:content-copy");
      button.append(icon);
      button.addEventListener("click", () => this._copy(key, item.tracking_number));
      box.append(button);
      details.append(box);
    }
    if (!details.childElementCount) details.append(el("div", "meta", status.label));
    return details;
  }

  _row(item) {
    const status = STATUS[item.status] || STATUS.unknown;
    const key = `${item.entry_id}|${item.carrier_code}|${item.tracking_number}`;
    const open = this._open.has(key);

    const wrapper = el("div", `item tone-${status.tone}${item.status === "delivered" ? " delivered" : ""}`);
    const row = el("button", "row");
    row.type = "button";
    row.setAttribute("aria-expanded", String(open));
    row.addEventListener("click", () => {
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
    // Opened, the latest event moves into the details, so the line shows the status.
    const second = open ? status.label : item.event || status.label;
    text.append(el("div", "sub", [item.carrier, second].filter(Boolean).join(" · ")));
    if (item.event_location) {
      const place = el("div", "sub place");
      const pin = document.createElement("ha-icon");
      pin.setAttribute("icon", "mdi:map-marker-outline");
      place.append(pin, el("span", "", item.event_location));
      text.append(place);
    }
    if (this._chipShowsEta(item) && this._etaTime(item)) {
      text.append(el("div", "sub when", this._etaTime(item)));
    }
    row.append(text);
    row.append(this._chip(item, status));
    wrapper.append(row);

    if (open) wrapper.append(this._details(item, status, key));
    return wrapper;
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
    const deliveredToday = all.filter(
      (item) => item.status === "delivered" && this._deliveredAgo(item) === 0,
    ).length;
    if (deliveredToday && this._deliveredDays() > 0) parts.push(`${deliveredToday} delivered today`);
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
