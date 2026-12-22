// Controls bound to an entity. `key` is the entity's key of the integration.
import { debounce, h, icon, moreInfo, num } from "./util.js";

const DOMAIN = "vaillant_ebusd";

export class Controls {
  constructor(panel) {
    this.p = panel;
    this.pending = new Map(); // entity ID → value shown until HA confirms it
    this.senders = new Map();
  }

  id(key) {
    return this.p.system?.entities[key];
  }

  state(key) {
    const st = this.p.hass.states[this.id(key)];
    return st && st.state !== "unavailable" ? st : null;
  }

  value(key) {
    return num(this.state(key)?.state);
  }

  on(key) {
    return this.state(key)?.state === "on";
  }

  // Backend translation of an entity, e.g. path "name" or "state.auto".
  text(key, path) {
    const domain = this.id(key)?.split(".")[0];
    const name = key.replace(/^circuit_\d+_/, "circuit_");
    return this.p.localize?.(`component.${DOMAIN}.entity.${domain}.${name}.${path}`) || null;
  }

  label(key) {
    return this.text(key, "name") ?? this.state(key)?.attributes.friendly_name ?? key;
  }

  format(key, digits) {
    const st = this.state(key);
    const value = num(st?.state);
    if (value !== null) {
      const unit = st.attributes.unit_of_measurement;
      const decimals = digits ?? (Number.isInteger(value) ? 0 : 1);
      return `${this.p.number(value, decimals)}${unit ? ` ${unit}` : ""}`;
    }
    if (!st || st.state === "unknown") return "–";
    return this.p.hass.formatEntityState?.(st) ?? st.state;
  }

  async call(key, service, data) {
    const entity = this.id(key);
    const value = Object.values(data)[0] ?? service;
    this.pending.set(entity, value);
    this.p.update();
    try {
      await this.p.hass.callService(entity.split(".")[0], service, data, { entity_id: entity });
    } catch {
      // Home Assistant's frontend already showed the message.
    } finally {
      if (this.pending.get(entity) === value) this.pending.delete(entity);
      this.p.update();
    }
  }

  // A row with name and value; a tap opens the history.
  kv(key, digits) {
    if (!this.id(key)) return null;
    return h("button", { class: "st-kv", onclick: () => moreInfo(this.p, this.id(key)) },
      h("span", { class: "k" }, this.label(key)), h("span", { class: "v" }, this.format(key, digits)));
  }

  stepper(key, digits = 1) {
    const st = this.state(key);
    if (!st) return null;
    const id = this.id(key);
    const { min, max, step, unit_of_measurement: unit } = st.attributes;
    const shown = this.pending.get(id) ?? num(st.state);
    if (!this.senders.has(id)) this.senders.set(id, debounce((value) => this.call(key, "set_value", { value }), 900));
    const move = (dir) => () => {
      const from = this.pending.get(id) ?? num(this.state(key)?.state) ?? min;
      const value = Number(Math.min(max, Math.max(min, from + dir * step)).toFixed(2));
      this.pending.set(id, value);
      this.senders.get(id)(value);
      this.p.update();
    };
    const label = this.label(key);
    return h("div", { class: "stepper" },
      h("span", { class: "lbl" }, label),
      h("button", { class: "icon-btn", title: `${label} −`, disabled: shown !== null && shown <= min, onclick: move(-1) }, icon("minus")),
      h("span", { class: `val ${this.pending.has(id) ? "pending" : ""}` }, shown === null ? "–" : `${this.p.number(shown, digits)}${unit ? ` ${unit}` : ""}`),
      h("button", { class: "icon-btn", title: `${label} +`, disabled: shown !== null && shown >= max, onclick: move(1) }, icon("plus")));
  }

  segment(key, order) {
    const st = this.state(key);
    if (!st) return null;
    const pending = this.pending.get(this.id(key));
    const current = pending ?? st.state;
    const options = order ?? st.attributes.options ?? [];
    return h("div", { class: `segment ${options.length > 4 ? "many" : ""} ${pending ? "pending" : ""}` },
      options.map((option) => h("button", {
        class: option === current ? "active" : "", "aria-pressed": String(option === current),
        onclick: () => option !== current && this.call(key, "select_option", { option }),
      }, this.text(key, `state.${option}`) ?? option)));
  }

  date(key) {
    const st = this.state(key);
    if (!st) return null;
    return h("label", { class: "field" }, this.label(key), h("input", {
      class: "text", type: "date", value: /^\d{4}-/.test(st.state) ? st.state : "",
      onchange: (e) => {
        const date = e.target.value;
        e.target.blur();
        if (date) this.call(key, "set_value", { date });
      },
    }));
  }
}
