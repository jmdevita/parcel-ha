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

// Wait this long after the last keystroke before asking which carrier a
// tracking number belongs to.
const DETECT_DELAY_MS = 400;
// Shorter numbers are still being typed; no carrier uses them.
const MIN_TRACKING_LENGTH = 5;
// Detection below this is a guess, so the card asks instead.
const SURE_CONFIDENCE = 0.8;
// How long the "Added" message stays before it fades away.
const ADDED_MS = 6000;
// Most carriers the dropdown lists at once.
const MENU_SIZE = 6;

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
  .body { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; }
  .add { flex: none; margin-top: 12px; font-size: 0.875rem; color: var(--secondary-text-color); }
  .add [hidden] { display: none !important; }
  .add .field { display: flex; align-items: center; gap: 8px; }
  .add input {
    flex: 1 1 auto; min-width: 0; box-sizing: border-box; height: 36px; padding: 0 10px;
    border: 1px solid transparent; border-radius: 8px; font: inherit; color: var(--primary-text-color);
    background: color-mix(in srgb, var(--secondary-text-color) 10%, transparent);
  }
  .add input:focus { outline: none; border-color: var(--primary-color); }
  .add input::placeholder { color: var(--secondary-text-color); }
  .add .entry { position: relative; flex: 1 1 auto; min-width: 0; display: flex; }
  .add .entry input { padding-right: 36px; }
  .add .entry .clear { position: absolute; right: 2px; top: 2px; }
  .add .number { font-family: var(--code-font-family, ui-monospace, monospace); font-size: 0.8125rem; }
  .add .copy:disabled { opacity: 0.4; cursor: default; }
  .add .go { color: var(--primary-color); }
  .add .line { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; }
  .add .line > input { flex-basis: 140px; }
  .add .carrier-name { color: var(--primary-text-color); font-weight: 500; padding: 1px 6px; margin: 0 -6px; border-radius: 6px; }
  .add .spark { --mdc-icon-size: 18px; color: var(--primary-color); }
  .add .detecting { color: var(--secondary-text-color); }
  .add .detecting span {
    background: linear-gradient(90deg, var(--secondary-text-color) 30%, var(--primary-color) 50%, var(--secondary-text-color) 70%);
    background-size: 200% 100%; -webkit-background-clip: text; background-clip: text; color: transparent;
    animation: parcel-shimmer 1.2s linear infinite;
  }
  /* Played each time a carrier is detected. */
  .add .found { animation: parcel-slide 260ms ease-out; }
  .add .found .spark { animation: parcel-pop 420ms cubic-bezier(0.34, 1.56, 0.64, 1); }
  .add .found .carrier-name { animation: parcel-flash 1.2s ease-out; }
  @keyframes parcel-slide { from { opacity: 0; transform: translateY(-4px); } }
  @keyframes parcel-pop {
    0% { transform: scale(0) rotate(-45deg); opacity: 0; }
    60% { transform: scale(1.25) rotate(10deg); opacity: 1; }
  }
  @keyframes parcel-flash { 0%, 30% { background: color-mix(in srgb, var(--primary-color) 22%, transparent); } }
  @keyframes parcel-shimmer { from { background-position: 100% 0; } to { background-position: -100% 0; } }
  @media (prefers-reduced-motion: reduce) {
    .add .status.done, .add .status.done ha-icon, .add .status.leaving { animation: none; transition: none; }
    .add .found, .add .found .spark, .add .found .carrier-name, .add .detecting span { animation: none; }
    .add .detecting span { color: var(--secondary-text-color); background: none; }
  }
  .add .link {
    padding: 0; border: 0; background: none; font: inherit; color: var(--primary-color); cursor: pointer;
  }
  .add .combo { flex: 1 1 100%; min-width: 0; }
  .add .menu { position: relative; }
  .add .combo input { width: 100%; }
  .add .menu {
    list-style: none; margin: 4px 0 0; padding: 4px; max-height: 232px; overflow-y: auto;
    border: 1px solid var(--divider-color); border-radius: 8px;
    background: var(--card-background-color, var(--ha-card-background, #fff));
  }
  .add .menu li {
    display: flex; align-items: baseline; justify-content: space-between; gap: 8px;
    padding: 7px 10px; border-radius: 6px; cursor: pointer; color: var(--primary-text-color);
  }
  .add .menu li .code { font-size: 0.75rem; color: var(--secondary-text-color); font-family: var(--code-font-family, ui-monospace, monospace); }
  .add .menu li.active { background: color-mix(in srgb, var(--primary-color) 14%, transparent); }
  .add .menu li.hint { cursor: default; color: var(--secondary-text-color); }
  .add .menu mark { background: none; color: inherit; font-weight: 600; }
  .add .pick { padding: 2px 10px; border: 1px solid var(--divider-color); border-radius: 12px; background: none; font: inherit; color: var(--primary-text-color); cursor: pointer; }
  .add .status { margin-top: 6px; display: flex; align-items: flex-start; gap: 6px; }
  .add .status ha-icon { flex: none; --mdc-icon-size: 18px; color: inherit; }
  .add .status.done { animation: parcel-slide 260ms ease-out; }
  .add .status.done ha-icon { animation: parcel-pop 420ms cubic-bezier(0.34, 1.56, 0.64, 1); }
  .add .status.leaving { opacity: 0; transform: translateY(-4px); transition: opacity 300ms, transform 300ms; }
  .add .status.error { color: var(--error-color, #db4437); }
  .add .status.done { color: var(--success-color, #43a047); }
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
    this._form = null;
    this._carriers = null;
    this._add = this._emptyAdd();
  }

  _emptyAdd() {
    return {
      number: "",
      // The carrier the parcel is added with: { code, name } or null.
      carrier: null,
      // Set when the carrier came from detection rather than the user.
      detected: false,
      // Several carriers fit the number; the user picks one.
      choices: [],
      choosing: false,
      // Detection is waiting or running.
      detecting: false,
      postcode: false,
      busy: false,
      status: null,
      tone: null,
      detectTimer: null,
      detectFor: null,
    };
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
        { name: "add_parcel", selector: { boolean: {} } },
        {
          name: "carrier_selection",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "detect", label: "Detect from the tracking number" },
                { value: "manual", label: "Always choose by hand" },
              ],
            },
          },
        },
      ],
      computeLabel: (field) =>
        ({
          title: "Title",
          delivered: "Delivered parcels (hidden after 1 day when empty)",
          max_items: "Maximum parcels shown",
          entry_id: "Parcel account (all accounts when empty)",
          add_parcel: "Show a field to add parcels",
          carrier_selection: "Carrier when adding (detected when empty)",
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
    if (config.carrier_selection !== undefined && !["detect", "manual"].includes(config.carrier_selection)) {
      throw new Error("carrier_selection must be one of: detect, manual");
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
    window.clearTimeout(this._add.detectTimer);
    window.clearTimeout(this._addedTimer);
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

  // The card is built once. Each render replaces the header and the list
  // but keeps the add field, so typing in it survives the minute refresh.
  _skeleton() {
    if (this._card) return;
    const style = document.createElement("style");
    style.textContent = STYLE;
    this._card = document.createElement("ha-card");
    this._header = el("div", "header");
    this._body = el("div", "body");
    this._card.append(this._header, this._body);
    this.shadowRoot.append(style, this._card);
  }

  _render() {
    this._skeleton();
    const header = el("div", "header");
    const heading = el("div");
    if (this._config.title) heading.append(el("div", "title", this._config.title));
    header.append(heading);
    this._header.replaceWith(header);
    this._header = header;

    if (this._config.add_parcel) {
      if (!this._form) this._form = this._buildAddForm();
      if (this._form.parentNode !== this._card) this._header.after(this._form);
      this._syncAdd();
    } else if (this._form) {
      this._form.remove();
    }

    const card = el("div", "body");
    this._body.replaceWith(card);
    this._body = card;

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

  // ---- Adding a parcel ----------------------------------------------------

  _iconButton(className, icon, label) {
    const button = el("button", `copy ${className}`);
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.title = label;
    const glyph = document.createElement("ha-icon");
    glyph.setAttribute("icon", icon);
    button.append(glyph);
    return button;
  }

  _input(className, placeholder, label) {
    const input = el("input", className);
    input.placeholder = placeholder;
    input.setAttribute("aria-label", label);
    input.autocomplete = "off";
    input.spellcheck = false;
    return input;
  }

  // Built once; _syncAdd shows and hides its parts. The inputs are never
  // rebuilt, so focus and half-typed text stay put.
  _buildAddForm() {
    const form = el("form", "add");
    const f = (this._addEls = {});

    const field = el("div", "field");
    f.number = this._input("number", "Add a tracking number", "Tracking number");
    f.number.enterKeyHint = "go";
    f.clear = this._iconButton("clear", "mdi:close", "Clear");
    f.go = this._iconButton("go", "mdi:plus", "Add parcel");
    f.go.type = "submit";
    const entry = el("div", "entry");
    entry.append(f.number, f.clear);
    field.append(entry, f.go);

    // "Detecting carrier…" while the number is checked.
    f.detecting = el("div", "line detecting");
    f.detecting.append(el("span", "", "Detecting carrier…"));

    // "✨ DHL Express · change" when detected, "✓ DHL Express · change" when picked.
    f.detected = el("div", "line");
    f.spark = document.createElement("ha-icon");
    f.spark.className = "spark";
    f.detectedName = el("span", "carrier-name");
    f.change = el("button", "link", "change");
    f.change.type = "button";
    f.detected.append(f.spark, f.detectedName, el("span", "", "·"), f.change);

    // "Could be: [UPS] [FedEx]"
    f.choices = el("div", "line");

    // Search over Parcel's carrier list. The card draws its own list: the
    // browser's <datalist> popup is missing in some app web views.
    f.pickLine = el("div", "line");
    const combo = el("div", "combo");
    f.carrier = this._input("carrier", "Carrier – type to search", "Carrier");
    f.carrier.setAttribute("role", "combobox");
    f.carrier.setAttribute("aria-autocomplete", "list");
    f.carrier.setAttribute("aria-controls", "carrier-menu");
    f.carrier.setAttribute("aria-expanded", "false");
    f.menu = el("ul", "menu");
    f.menu.id = "carrier-menu";
    f.menu.setAttribute("role", "listbox");
    f.menu.hidden = true;
    combo.append(f.carrier, f.menu);
    f.pickLine.append(combo);

    // Name, and a postcode for the carriers that need one.
    f.extra = el("div", "line");
    f.name = this._input("name", "Name (optional)", "Parcel name");
    f.postcodeLink = el("button", "link", "+ postcode");
    f.postcodeLink.type = "button";
    f.postcodeLink.title = "Some carriers, like PostNL and DPD Germany, need the delivery postcode";
    f.postcode = this._input("postcode", "Postcode", "Postcode");
    f.extra.append(f.name, f.postcodeLink, f.postcode);

    f.status = el("div", "status");
    f.status.setAttribute("role", "status");
    f.statusIcon = document.createElement("ha-icon");
    f.statusIcon.setAttribute("icon", "mdi:check-circle-outline");
    f.statusText = el("span");
    f.status.append(f.statusIcon, f.statusText);

    form.append(field, f.detecting, f.detected, f.choices, f.pickLine, f.extra, f.status);

    f.number.addEventListener("input", () => this._numberChanged());
    f.number.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && f.number.value) {
        event.preventDefault();
        this._resetAdd();
      }
    });
    f.clear.addEventListener("click", () => this._resetAdd());
    f.carrier.addEventListener("input", () => this._openMenu());
    f.carrier.addEventListener("focus", () => this._openMenu());
    f.carrier.addEventListener("keydown", (event) => this._menuKey(event));
    f.carrier.addEventListener("blur", () => this._closeMenu(true));
    f.change.addEventListener("click", () => this._choose());
    f.postcodeLink.addEventListener("click", () => {
      this._add.postcode = true;
      this._syncAdd();
      f.postcode.focus();
    });
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      this._submitAdd();
    });
    return form;
  }

  _syncAdd() {
    const f = this._addEls;
    const add = this._add;
    const typed = add.number.length >= MIN_TRACKING_LENGTH;
    const showDetecting = typed && add.detecting && !add.carrier && !add.choosing;
    const showDetected = typed && add.carrier && !add.choosing;
    const showChoices = typed && !add.carrier && add.choices.length > 1 && !add.choosing;
    const showPicker = typed && !showDetecting && !showDetected && !showChoices;

    f.detecting.hidden = !showDetecting;
    // Play the animation once per newly detected carrier, not on every refresh.
    const shown = showDetected ? `${add.number}|${add.carrier.code}` : null;
    if (shown && shown !== this._shownDetected) {
      f.detectedName.textContent = add.carrier.name;
      f.spark.setAttribute("icon", add.detected ? "mdi:auto-fix" : "mdi:check");
      f.detected.classList.remove("found");
      if (add.detected) {
        void f.detected.offsetWidth; // restart the animation
        f.detected.classList.add("found");
      }
    }
    this._shownDetected = shown;
    f.detected.hidden = !showDetected;

    f.choices.hidden = !showChoices;
    if (showChoices) {
      f.choices.replaceChildren(el("span", "", "Could be:"));
      for (const choice of add.choices) {
        const pick = el("button", "pick", choice.name);
        pick.type = "button";
        pick.addEventListener("click", () => {
          add.carrier = choice;
          add.detected = true;
          this._syncAdd();
        });
        f.choices.append(pick);
      }
      const other = el("button", "link", "other");
      other.type = "button";
      other.addEventListener("click", () => this._choose());
      f.choices.append(other);
    }

    f.pickLine.hidden = !showPicker;
    f.extra.hidden = !typed;
    f.postcodeLink.hidden = add.postcode;
    f.postcode.hidden = !add.postcode;

    f.number.disabled = f.name.disabled = f.carrier.disabled = f.postcode.disabled = add.busy;
    f.go.disabled = add.busy || !typed;
    f.clear.hidden = add.busy || !f.number.value;
    f.go.querySelector("ha-icon").setAttribute("icon", add.busy ? "mdi:loading" : "mdi:plus");

    f.status.hidden = !add.status;
    f.statusIcon.hidden = add.tone !== "done";
    // Set only when the message changes, so a refresh doesn't replay its animation.
    if (f.statusText.textContent !== (add.status || "")) {
      f.statusText.textContent = add.status || "";
      f.status.className = `status${add.tone ? ` ${add.tone}` : ""}`;
    }
  }

  async _loadCarriers() {
    if (this._carriers || !this._hass) return;
    const message = { type: "parcelapp/carriers" };
    if (this._config.entry_id) message.entry_id = this._config.entry_id;
    try {
      const { carriers } = await this._hass.callWS(message);
      this._carriers = new Map(carriers.map((carrier) => [carrier.code, carrier]));
    } catch (err) {
      this._carriers = new Map();
    }
    if (!this._addEls.menu.hidden) this._renderMenu();
  }

  _numberChanged() {
    const add = this._add;
    this._clearAdded();
    add.number = this._addEls.number.value.replace(/\s+/g, "");
    add.status = null;
    if (add.detected) {
      add.carrier = null;
      add.detected = false;
    }
    add.choices = [];
    window.clearTimeout(add.detectTimer);
    add.detecting = false;
    if (add.number.length >= MIN_TRACKING_LENGTH) {
      this._loadCarriers();
      if (this._detects()) {
        add.detecting = true;
        add.detectTimer = window.setTimeout(() => this._detect(add.number), DETECT_DELAY_MS);
      }
    }
    this._syncAdd();
  }

  // Open the carrier search, e.g. from "change" or "other". The current
  // carrier stays until another one is picked.
  _choose() {
    this._add.choosing = true;
    this._syncAdd();
    this._addEls.carrier.value = "";
    this._addEls.carrier.focus();
  }

  // Best matches first: an exact name or code, then names that start with
  // the text, then a word that does, then anywhere in the name or code.
  _matches(query) {
    const add = this._add;
    const text = query.trim().toLowerCase();
    if (!text) {
      // Nothing typed: offer the current and detected carriers, if any.
      const seen = new Map();
      for (const carrier of [add.carrier, ...add.choices]) if (carrier) seen.set(carrier.code, carrier);
      return [...seen.values()];
    }
    const scored = [];
    for (const carrier of (this._carriers || new Map()).values()) {
      const name = carrier.name.toLowerCase();
      const code = carrier.code.toLowerCase();
      let score = null;
      if (name === text || code === text) score = 0;
      else if (name.startsWith(text)) score = 1;
      else if (name.split(/[\s\-/()]+/).some((word) => word.startsWith(text))) score = 2;
      else if (name.includes(text) || code.includes(text)) score = 3;
      if (score !== null) scored.push([score, carrier]);
    }
    scored.sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name));
    return scored.slice(0, MENU_SIZE).map(([, carrier]) => carrier);
  }

  _openMenu() {
    this._loadCarriers();
    this._menuItems = this._matches(this._addEls.carrier.value);
    this._menuActive = 0;
    this._renderMenu();
  }

  _closeMenu(fromBlur) {
    const f = this._addEls;
    f.menu.hidden = true;
    f.carrier.setAttribute("aria-expanded", "false");
    f.carrier.removeAttribute("aria-activedescendant");
    // Leaving the search without picking keeps the carrier there was.
    if (fromBlur && this._add.choosing && this._add.carrier) {
      this._add.choosing = false;
      this._syncAdd();
    }
  }

  _renderMenu() {
    const f = this._addEls;
    const items = this._menuItems || [];
    const query = f.carrier.value.trim();
    const rows = items.map((carrier, index) => {
      const row = el("li");
      row.id = `carrier-option-${index}`;
      row.setAttribute("role", "option");
      row.setAttribute("aria-selected", String(index === this._menuActive));
      if (index === this._menuActive) row.classList.add("active");
      row.append(this._highlight(carrier.name, query), el("span", "code", carrier.code));
      // Keep focus in the search box, or its blur would close the list first.
      row.addEventListener("pointerdown", (event) => event.preventDefault());
      row.addEventListener("click", () => this._pick(carrier));
      return row;
    });
    if (!rows.length) {
      const count = this._carriers ? this._carriers.size : 0;
      let hint = "Loading carriers…";
      if (query) hint = `No carrier matches “${query}”`;
      else if (count) hint = `Type to search ${count} carriers`;
      const row = el("li", "hint", hint);
      row.addEventListener("pointerdown", (event) => event.preventDefault());
      rows.push(row);
    }
    f.menu.replaceChildren(...rows);
    f.menu.hidden = false;
    f.carrier.setAttribute("aria-expanded", "true");
    if (items.length) f.carrier.setAttribute("aria-activedescendant", `carrier-option-${this._menuActive}`);
    else f.carrier.removeAttribute("aria-activedescendant");
    // Keep the highlighted row in view by scrolling the list only, never the
    // dashboard around it.
    const active = f.menu.querySelector(".active");
    if (active) {
      if (active.offsetTop < f.menu.scrollTop) f.menu.scrollTop = active.offsetTop;
      const bottom = active.offsetTop + active.offsetHeight - f.menu.clientHeight;
      if (bottom > f.menu.scrollTop) f.menu.scrollTop = bottom;
    }
  }

  // The name with the typed text in bold.
  _highlight(name, query) {
    const span = el("span");
    const at = query ? name.toLowerCase().indexOf(query.toLowerCase()) : -1;
    if (at < 0) {
      span.textContent = name;
      return span;
    }
    span.append(
      name.slice(0, at),
      el("mark", "", name.slice(at, at + query.length)),
      name.slice(at + query.length),
    );
    return span;
  }

  _menuKey(event) {
    const items = this._menuItems || [];
    const f = this._addEls;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (f.menu.hidden) return this._openMenu();
      if (!items.length) return;
      const step = event.key === "ArrowDown" ? 1 : -1;
      this._menuActive = (this._menuActive + step + items.length) % items.length;
      this._renderMenu();
    } else if (event.key === "Enter") {
      // Enter picks a carrier; it never submits from here.
      event.preventDefault();
      if (!f.menu.hidden && items[this._menuActive]) this._pick(items[this._menuActive]);
    } else if (event.key === "Escape" && !f.menu.hidden) {
      event.preventDefault();
      event.stopPropagation();
      this._closeMenu(true);
    }
  }

  _pick(carrier) {
    const add = this._add;
    add.carrier = carrier;
    add.detected = false;
    add.choosing = false;
    add.status = null;
    this._addEls.carrier.value = "";
    this._closeMenu(false);
    this._syncAdd();
    // On to the name, the next thing to fill in.
    this._addEls.name.focus();
  }

  // Back out of adding: empty every field and fold the form up again.
  _resetAdd() {
    const f = this._addEls;
    window.clearTimeout(this._add.detectTimer);
    this._clearAdded();
    this._add = this._emptyAdd();
    for (const input of [f.number, f.carrier, f.name, f.postcode]) input.value = "";
    this._closeMenu(false);
    this._syncAdd();
    f.number.focus();
  }

  // Whether the card guesses the carrier from the number (the default).
  _detects() {
    return this._config.carrier_selection !== "manual";
  }

  async _detect(number) {
    const add = this._add;
    add.detectFor = number;
    let matches = [];
    try {
      const result = await this._hass.callWS({
        type: "call_service",
        domain: "parcelapp",
        service: "detect_carrier",
        service_data: { tracking_number: number },
        return_response: true,
      });
      matches = (result.response && result.response.matches) || [];
    } catch (err) {
      matches = [];
    }
    await this._loadCarriers();
    // The user kept typing, or already chose a carrier themselves.
    if (add.detectFor !== number || add.number !== number) return;
    add.detecting = false;
    if (add.carrier && !add.detected) {
      this._syncAdd();
      return;
    }

    // Keep carriers Parcel knows, once each, best first.
    const known = this._carriers.size ? this._carriers : null;
    const seen = new Map();
    for (const match of matches) {
      if (match.confidence < SURE_CONFIDENCE || seen.has(match.carrier_code)) continue;
      if (known && !known.has(match.carrier_code)) continue;
      const carrier = known ? known.get(match.carrier_code) : { code: match.carrier_code, name: match.carrier_name };
      seen.set(match.carrier_code, carrier);
    }
    const found = [...seen.values()];
    add.choosing = false;
    if (found.length === 1) {
      add.carrier = found[0];
      add.detected = true;
    } else {
      add.choices = found;
    }
    this._syncAdd();
  }

  // The device behind the account the card adds to. Without an account in
  // the card's settings, that only works when there is just one.
  _addDevice() {
    const devices = Object.values((this._hass && this._hass.devices) || {}).filter((device) =>
      (device.identifiers || []).some(([domain]) => domain === "parcelapp"),
    );
    if (!this._config.entry_id) return devices.length === 1 ? devices[0] : null;
    return devices.find((device) =>
      device.identifiers.some(([domain, id]) => domain === "parcelapp" && id === this._config.entry_id),
    );
  }

  // The "Added" message slides in, stays a few seconds, then fades away.
  _showAdded(message) {
    this._clearAdded();
    this._add.status = message;
    this._add.tone = "done";
    this._syncAdd();
    this._addedTimer = window.setTimeout(() => {
      this._addEls.status.classList.add("leaving");
      this._addedTimer = window.setTimeout(() => {
        this._add.status = null;
        this._syncAdd();
      }, 300);
    }, ADDED_MS);
  }

  _clearAdded() {
    window.clearTimeout(this._addedTimer);
    if (this._addEls) this._addEls.status.classList.remove("leaving");
  }

  async _submitAdd() {
    const add = this._add;
    const f = this._addEls;
    if (add.busy || add.number.length < MIN_TRACKING_LENGTH) return;
    // Enter pressed before detection ran: detect now instead of asking.
    if (!add.carrier && this._detects() && add.detectFor !== add.number) {
      window.clearTimeout(add.detectTimer);
      await this._detect(add.number);
    }
    if (!add.carrier) {
      add.choosing = true;
      add.status = "Pick a carrier first.";
      add.tone = "error";
      this._syncAdd();
      f.carrier.focus();
      return;
    }
    const device = this._addDevice();
    if (!device) {
      add.status = "Choose a Parcel account in the card settings to add parcels.";
      add.tone = "error";
      this._syncAdd();
      return;
    }
    const name = f.name.value.trim() || add.number;
    const data = {
      device_id: device.id,
      tracking_number: add.number,
      parcel_name: name,
      courier: add.carrier.code,
    };
    const postcode = f.postcode.value.trim();
    if (add.postcode && postcode) data.postcode = postcode;

    this._clearAdded();
    add.busy = true;
    add.status = null;
    this._syncAdd();
    try {
      await this._hass.callWS({
        type: "call_service",
        domain: "parcelapp",
        service: "add_parcel",
        service_data: data,
        return_response: true,
      });
      window.clearTimeout(add.detectTimer);
      this._add = this._emptyAdd();
      for (const input of [f.number, f.carrier, f.name, f.postcode]) input.value = "";
      this._showAdded(`Added “${name}” (${add.carrier.name}). It shows up after the next update.`);
      return;
    } catch (err) {
      add.busy = false;
      add.status = (err && err.message) || "Could not add the parcel.";
      add.tone = "error";
    }
    this._syncAdd();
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
