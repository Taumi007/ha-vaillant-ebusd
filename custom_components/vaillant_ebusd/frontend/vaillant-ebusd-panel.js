// Vaillant panel: overview and all settings of the heating system.
import { Controls } from "./controls.js";
import { texts } from "./i18n.js";
import { programCard } from "./program.js";
import { STYLE } from "./style.js";
import { debounce, fireEvent, h, icon, moreInfo } from "./util.js";
import { Views } from "./views.js";

const TABS = {
  overview: "view-grid-outline", heating: "radiator", hot_water: "water-boiler",
  ventilation: "fan", energy: "meter-gas-outline", service: "wrench-outline",
};
const RELOAD = 20000;

class VaillantEbusdPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.tab = "overview";
    this.system = null;
    this.sheet = null;
    this.controls = new Controls(this);
    this.views = new Views(this);
    this.program = (...args) => programCard(this, ...args);
    this.tick = debounce(() => this.update(), 200);
  }

  connectedCallback() {
    this._fit = () => {
      const vh = window.visualViewport?.height ?? window.innerHeight;
      this.style.height = `${Math.max(240, Math.floor(vh - Math.max(0, this.getBoundingClientRect().top)))}px`;
    };
    this._fit();
    requestAnimationFrame(this._fit);
    window.addEventListener("resize", this._fit);
    window.visualViewport?.addEventListener("resize", this._fit);
    this._visible = () => document.visibilityState === "visible" && this._hass && this.load();
    document.addEventListener("visibilitychange", this._visible);
    // Programs and new entities are not part of the entity states.
    this._timer = setInterval(this._visible, RELOAD);
    if (this._hass && this.shell) this.load();
  }

  disconnectedCallback() {
    window.removeEventListener("resize", this._fit);
    window.visualViewport?.removeEventListener("resize", this._fit);
    document.removeEventListener("visibilitychange", this._visible);
    clearInterval(this._timer);
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    this.t = texts(hass);
    this.toggleAttribute("sidebar-hidden", hass?.dockedSidebar === "always_hidden");
    if (first) this.start();
    else if (this.changed()) this.tick();
  }

  get hass() {
    return this._hass;
  }

  set narrow(v) {
    this.toggleAttribute("narrow", !!v);
  }

  set panel(_) {}

  set route(_) {}

  get admin() {
    return !!this._hass?.user?.is_admin;
  }

  // Only redraw when a state the panel shows has changed.
  changed() {
    if (!this.system) return false;
    const now = Object.values(this.system.entities).map((id) => this._hass.states[id]);
    const before = this._seen;
    this._seen = now;
    return !before || before.length !== now.length || now.some((st, i) => st !== before[i]);
  }

  number(value, digits = 1) {
    const locale = this._hass.locale?.language ?? this._hass.language;
    return new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  }

  async start() {
    this.renderShell();
    try {
      this.localize = await this._hass.loadBackendTranslation?.("entity", "vaillant_ebusd");
    } catch {
      this.localize = null; // names fall back to the friendly names
    }
    await this.load();
  }

  async load() {
    try {
      const { systems } = await this._hass.callWS({ type: "vaillant_ebusd/get" });
      this.systems = systems;
      this.system = systems.find((s) => s.entry_id === this.system?.entry_id) ?? systems[0] ?? null;
    } catch (err) {
      if (!this.system) this.main.replaceChildren(h("p", { class: "empty" }, `${this.t.load_failed}: ${err?.message ?? err}`));
      return;
    }
    this.update();
  }

  toast(message) {
    fireEvent(this, "hass-notification", { message });
  }

  renderShell() {
    const t = this.t;
    this.tabButtons = Object.fromEntries(Object.entries(TABS).map(([key, ico]) => [key,
      h("button", { class: `tab ${key === this.tab ? "active" : ""}`, title: t.tabs[key], onclick: () => this.setTab(key) },
        icon(ico, "ico tico"), h("span", { class: "tl" }, t.tabs[key]))]));
    this.main = h("main", {}, h("p", { class: "empty" }, t.loading));
    this.outdoor = h("button", { class: "outdoor", hidden: true, onclick: () => moreInfo(this, this.controls.id("outdoor_temperature")) });
    this.scrim = h("div", { class: "scrim", onclick: () => this.closeSheet() });
    this.sheetTitle = h("div", { class: "grow" });
    this.sheetBody = h("div", { class: "sbody" });
    this.sheetEl = h("aside", { class: "sheet" },
      h("div", { class: "shead" }, this.sheetTitle,
        h("button", { class: "icon-btn", title: t.close, onclick: () => this.closeSheet() }, icon("close"))),
      this.sheetBody);
    this.shadowRoot.replaceChildren(
      h("style", {}, STYLE),
      h("header", {},
        h("button", { class: "icon-btn menu-btn", title: t.menu, onclick: () => fireEvent(this, "hass-toggle-menu") }, icon("menu")),
        h("div", { class: "brand" }, icon("water-boiler"), h("span", {}, "Vaillant")),
        h("nav", { class: "tabs" }, Object.values(this.tabButtons)),
        h("span", { class: "grow" }), this.outdoor),
      this.main, this.scrim, this.sheetEl);
    this.shell = true;
  }

  setTab(tab) {
    this.tab = tab;
    for (const [key, el] of Object.entries(this.tabButtons)) el.classList.toggle("active", key === tab);
    this.shadowRoot.activeElement?.blur();
    this.update(true);
  }

  update(top = false) {
    if (!this.shell) return;
    if (!this.system) {
      this.main.replaceChildren(h("p", { class: "empty" }, this.t.no_system));
      return;
    }
    this.tabButtons.ventilation.hidden = !this.system.ventilation;
    const outdoor = this.controls.value("outdoor_temperature");
    this.outdoor.hidden = outdoor === null;
    if (outdoor !== null) this.outdoor.replaceChildren(icon("thermometer"), `${this.number(outdoor)}°`);
    // Do not take a field away from someone who is typing.
    if (this.main.contains(this.shadowRoot.activeElement) && this.shadowRoot.activeElement.tagName === "INPUT") return;
    const old = this.main.querySelector(".view");
    const view = h("div", { class: "view" }, this.systemPicker(), this.views[this.tab]());
    const scroll = top ? 0 : old?.scrollTop ?? 0;
    this.main.replaceChildren(view);
    view.scrollTop = scroll;
  }

  systemPicker() {
    if (this.systems.length < 2) return null;
    return h("div", { class: "summary" }, this.systems.map((s) => h("button", {
      class: `chip act ${s === this.system ? "active" : ""}`, onclick: () => { this.system = s; this.update(true); },
    }, s.title)));
  }

  // Show an editor ({title, body}); it redraws itself with renderSheet().
  openSheet(sheet) {
    this.sheet = sheet;
    this.renderSheet();
    this.sheetEl.classList.add("open");
    this.scrim.classList.add("open");
    this.sheetBody.scrollTop = 0;
  }

  closeSheet() {
    this.sheet = null;
    this.sheetEl.classList.remove("open");
    this.scrim.classList.remove("open");
  }

  renderSheet() {
    if (!this.sheet) return;
    this.sheetTitle.textContent = this.sheet.title;
    this.sheetBody.replaceChildren(...this.sheet.body());
  }
}

if (!customElements.get("vaillant-ebusd-panel")) customElements.define("vaillant-ebusd-panel", VaillantEbusdPanel);
