// The panel's tabs. Every view returns nodes built from entity states.
import { h, icon, moreInfo } from "./util.js";

const LOW_PRESSURE = 1.0; // bar
const HYGIENE = 50; // °C
const MODES = ["auto", "day", "night", "off"];

const LIVE_BOILER = ["status", "flow_temperature", "return_temperature", "flow_setpoint", "modulation", "flame", "pump", "water_pressure", "burner_block_time"];
const COUNTERS = ["burner_starts_heating", "burner_starts_hot_water", "pump_hours", "failed_ignitions_first", "failed_ignitions_second", "temperature_limiter_trips", "ignition_lockouts"];

const card = (title, ...children) => h("div", { class: "card" }, title ? h("h3", {}, title) : null, ...children);
const hint = (text, cls = "") => h("p", { class: `hint ${cls}` }, text);

export class Views {
  constructor(panel) {
    this.p = panel;
    this.c = panel.controls;
    this.form = {}; // calibration inputs survive redraws
  }

  get t() {
    return this.p.t;
  }

  circuitName(n) {
    return this.p.system.circuits.length > 1 ? this.t.circuit(n) : this.t.circuit_one;
  }

  temp(key) {
    const value = this.c.value(key);
    return value === null ? "–" : `${this.p.number(value)}°`;
  }

  section(title, ...cards) {
    return h("section", { class: "floor" }, title ? h("h2", {}, title) : null, h("div", { class: "cards" }, ...cards));
  }

  // ── Overview ────────────────────────────────────────────────────────────
  overview() {
    const { t, c } = this;
    const tile = (tab, ico, name, cls, big, target, badges) =>
      h("button", { class: `tile ${cls}`, onclick: () => this.p.setTab(tab) },
        h("div", { class: "top" }, icon(ico), h("span", { class: "name" }, name), icon("chevron-right")),
        h("div", { class: "temps" }, h("span", { class: "big" }, big), h("span", { class: "target" }, target)),
        h("div", { class: "badges" }, badges.filter(Boolean).map(([i, text]) => h("span", { class: "badge" }, icon(i), text))));
    const flame = c.on("flame");
    const modulation = c.value("modulation");
    const status = c.state("status")?.state;
    const errors = c.on("boiler_error");
    return [
      this.chips(),
      h("div", { class: "grid" },
        tile("service", "fire", t.boiler, errors ? "alert" : flame ? "heating" : "", this.temp("flow_temperature"), t.flow, [
          ["information-outline", c.format("status")],
          ["arrow-u-left-bottom", `${t.ret} ${this.temp("return_temperature")}`],
          flame && modulation !== null ? ["fire", `${this.p.number(modulation, 0)} %`] : null,
          c.state("water_pressure") ? ["gauge", c.format("water_pressure")] : null,
        ]),
        this.p.system.circuits.map((n) => {
          const key = (name) => `circuit_${n}_${name}`;
          const night = c.state(key("mode"))?.state === "night";
          return tile("heating", "radiator", this.circuitName(n), c.on(key("pump")) ? "heating" : "", this.temp(key("flow_temperature")), t.flow, [
            ["cog-outline", c.format(key("mode"))],
            ["home-thermometer-outline", `${t.room_target} ${this.temp(key(night ? "night_temperature" : "day_temperature"))}`],
          ]);
        }),
        tile("hot_water", "water-boiler", t.hot_water, status?.startsWith("hot_water") ? "heating" : "", this.temp("tank_temperature"),
          `${t.target} ${this.temp("hot_water_setpoint")}`, [
            ["cog-outline", c.format("hot_water_mode")],
            c.on("hot_water_boost") ? ["water-boiler-auto", t.boost_on] : null,
          ]),
        this.p.system.ventilation && c.state("ventilation_mode")
          ? tile("ventilation", "fan", t.ventilation, "", c.format("ventilation_mode"), "", [
              c.state("max_room_humidity") ? ["water-percent", `max. ${c.format("max_room_humidity")}`] : null])
          : null),
    ];
  }

  chips() {
    const { t, c } = this;
    if (!this.c.on("bus_connection")) return h("div", { class: "summary" }, h("span", { class: "chip bad" }, icon("lan-disconnect"), t.offline));
    const pressure = c.value("water_pressure");
    const codes = c.state("boiler_error")?.attributes.codes ?? [];
    return h("div", { class: "summary" },
      c.on("boiler_error")
        ? h("button", { class: "chip bad", onclick: () => moreInfo(this.p, c.id("boiler_error")) }, icon("alert-circle-outline"), `${t.error} ${codes.join(", ")}`)
        : c.state("boiler_error")?.state === "off" ? h("span", { class: "chip ok" }, icon("check-circle-outline"), t.no_error) : null,
      pressure !== null && pressure < LOW_PRESSURE ? h("span", { class: "chip warn" }, icon("gauge-low"), t.low_pressure) : null,
      c.on("maintenance_due") ? h("span", { class: "chip warn" }, icon("wrench-clock"), t.maintenance) : null,
      c.on("flame") ? h("span", { class: "chip heat" }, icon("fire"), c.format("status")) : null);
  }

  // ── Heating ─────────────────────────────────────────────────────────────
  heating() {
    const { t, c } = this;
    return this.p.system.circuits.map((n) => {
      const key = (name) => `circuit_${n}_${name}`;
      const low = c.state(key("flow_minimum"));
      const high = c.state(key("flow_maximum"));
      return this.section(this.circuitName(n),
        card(t.mode, c.segment(key("mode"), MODES),
          c.state(key("special_mode")) ? h("h3", {}, t.special) : null, c.segment(key("special_mode"))),
        card(t.temperatures, c.stepper(key("day_temperature")), c.stepper(key("night_temperature"))),
        card(t.curve, c.stepper(key("heat_curve"), 2), this.curve(n), hint(t.curve_hint), c.stepper(key("summer_limit"), 0),
          low && high ? hint(t.limits(c.format(key("flow_minimum"), 0), c.format(key("flow_maximum"), 0))) : null),
        this.p.program(`circuit_${n}`, t.program, t.program_heating),
        card(t.holiday, c.date(key("holiday_start")), c.date(key("holiday_end")), c.stepper(key("holiday_temperature")), hint(t.holiday_hint)),
        card(t.live, h("div", {}, ["flow_temperature", "flow_setpoint", "room_temperature", "room_setpoint", "pump"].map((k) => c.kv(key(k))))));
    });
  }

  // Vaillant's curve, approximated: flow = room + slope · 2.55 · (room − outdoor)^0.78
  curve(n) {
    const { c } = this;
    const slope = c.pending.get(c.id(`circuit_${n}_heat_curve`)) ?? c.value(`circuit_${n}_heat_curve`);
    const room = c.pending.get(c.id(`circuit_${n}_day_temperature`)) ?? c.value(`circuit_${n}_day_temperature`);
    if (slope === null || room === null) return null;
    const high = c.value(`circuit_${n}_flow_maximum`) ?? 90;
    const flow = (out) => Math.min(high, room + slope * 2.55 * Math.max(0, room - out) ** 0.78);
    const outs = Array.from({ length: 41 }, (_, i) => 20 - i);
    const [w, ht, left, bottom] = [320, 130, 28, 18];
    const top = Math.ceil((flow(-20) + 3) / 10) * 10;
    const x = (out) => left + ((20 - out) / 40) * (w - left - 14);
    const y = (temp) => 8 + ((top - temp) / (top - 20)) * (ht - bottom - 8);
    const el = document.createElement("div");
    const out = c.value("outdoor_temperature_average") ?? c.value("outdoor_temperature");
    const here = out === null ? null : Math.min(20, Math.max(-20, out));
    const ticks = [20, Math.round((20 + top) / 2), top];
    // Numbers only, no text from outside.
    el.innerHTML = `<svg class="curve" viewBox="0 0 ${w} ${ht}" role="img">
      ${ticks.map((v) => `<line class="axis" x1="${left}" x2="${w - 8}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 5}" y="${y(v) + 3}" text-anchor="end">${v}°</text>`).join("")}
      ${[20, 10, 0, -10, -20].map((v) => `<text x="${x(v)}" y="${ht - 4}" text-anchor="middle">${v}°</text>`).join("")}
      <path class="line" d="M${outs.map((o) => `${x(o).toFixed(1)},${y(flow(o)).toFixed(1)}`).join("L")}"/>
      ${here === null ? "" : `<circle class="here" cx="${x(here)}" cy="${y(flow(here))}" r="5"/>`}
    </svg>`;
    return h("div", {}, el, hint(this.t.curve_axis));
  }

  // ── Hot water ───────────────────────────────────────────────────────────
  hot_water() {
    const { t, c } = this;
    const setpoint = c.pending.get(c.id("hot_water_setpoint")) ?? c.value("hot_water_setpoint");
    const boost = c.on("hot_water_boost");
    return this.section(null,
      card(t.mode, c.segment("hot_water_mode", MODES),
        c.state("hot_water_boost")
          ? h("button", { class: `chip act ${boost ? "active" : ""}`, "aria-pressed": String(boost), disabled: c.pending.has(c.id("hot_water_boost")),
              onclick: () => c.call("hot_water_boost", boost ? "turn_off" : "turn_on", {}) },
            icon("water-boiler-auto"), boost ? t.boost_on : t.boost)
          : null),
      card(t.live, h("div", {}, c.kv("tank_temperature"), c.kv("tank_charging")),
        c.stepper("hot_water_setpoint", 0),
        setpoint !== null && setpoint < HYGIENE ? hint(t.hygiene, "warnline") : null),
      this.p.program("hot_water", t.program, t.program_hot_water),
      this.p.program("circulation", t.program_circulation, t.program_circulation_hint));
  }

  // ── Ventilation ─────────────────────────────────────────────────────────
  ventilation() {
    const { t, c } = this;
    return this.section(null,
      card(t.mode, c.segment("ventilation_mode", MODES), c.stepper("max_room_humidity", 0), hint(t.ventilation_hint)),
      this.p.program("ventilation", t.program, t.program_ventilation));
  }

  // ── Energy ──────────────────────────────────────────────────────────────
  energy() {
    const { t, c } = this;
    const calibrated = this.p.system.calibration.calibrated;
    const keys = ["gas_energy", "heat_energy", "heat_output"].flatMap((k) => [`${k}_heating`, `${k}_hot_water`]);
    return this.section(null,
      calibrated ? card(t.tabs.energy, h("div", {}, keys.map((k) => c.kv(k, 1))), hint(t.cal_heat)) : null,
      this.calibration(),
      card(t.since_start, h("div", {}, ["burner_hours_heating", "burner_hours_hot_water", "burner_starts_heating", "burner_starts_hot_water"].map((k) => c.kv(k)))));
  }

  calibration() {
    const { t, form } = this;
    const cal = this.p.system.calibration;
    form.kwh ??= "";
    form.efficiency ??= this.p.number(cal.efficiency * 100, 0);
    const when = (r) => `${new Date(r.time).toLocaleDateString(this.p.hass.locale?.language)} · ${this.p.number(r.meter, 1)} m³`;
    const row = (label, value) => h("div", { class: "st-kv" }, h("span", { class: "k" }, label), h("span", { class: "v" }, value));
    const field = (name, label, placeholder) => h("label", { class: "field" }, label, h("input", {
      class: "text", type: "text", inputmode: "decimal", placeholder, value: form[name] ?? "", oninput: (e) => { form[name] = e.target.value; },
    }));
    const step = cal.calibrated ? t.cal_done : cal.start ? t.cal_second : t.cal_first;
    return card(t.calibration,
      hint(t.cal_intro),
      cal.start ? h("div", {}, row(t.cal_start, when(cal.start)), cal.last ? row(t.cal_last, when(cal.last)) : null,
        cal.burner_power ? row(t.cal_power, `${this.p.number(cal.burner_power, 1)} kW`) : null) : null,
      cal.ready ? h("div", {}, h("b", {}, step)) : hint(t.cal_wait),
      cal.ready && this.p.admin ? [
        field("meter", t.meter, "12345,6"),
        field("kwh", t.kwh_per_m3, "11,2"),
        field("efficiency", t.efficiency, "95"),
        h("div", { class: "actions" },
          h("button", { class: "chip act primary", onclick: () => this.saveReading() }, icon("content-save-outline"), t.cal_save),
          cal.start ? h("button", { class: "chip act", onclick: () => this.ws({ type: "vaillant_ebusd/restart_calibration" }) }, icon("restart"), t.cal_restart) : null),
      ] : null);
  }

  // "12.345,6", "12345,6" and "12345.6" are the same reading.
  parse(text) {
    let s = String(text ?? "").replace(/[\s']/g, "");
    if (s.includes(",")) s = s.lastIndexOf(",") > s.lastIndexOf(".") ? s.replaceAll(".", "").replace(",", ".") : s.replaceAll(",", "");
    return /^\d+(\.\d+)?$/.test(s) ? Number(s) : null;
  }

  async saveReading() {
    const [meter, kwh, efficiency] = [this.form.meter, this.form.kwh, this.form.efficiency].map((v) => this.parse(v));
    if (meter === null || kwh === null || efficiency === null) {
      this.p.toast(this.t.invalid_number);
      return;
    }
    if (await this.ws({ type: "vaillant_ebusd/add_reading", meter, kwh_per_m3: kwh, efficiency: efficiency / 100 })) {
      this.form.meter = "";
      this.p.toast(this.t.cal_saved);
      this.p.update();
    }
  }

  async ws(msg) {
    try {
      this.p.system.calibration = await this.p.hass.callWS({ ...msg, entry_id: this.p.system.entry_id });
      await this.p.load();
      return true;
    } catch (err) {
      this.p.toast(err?.message ?? String(err));
      return false;
    }
  }

  // ── Service ─────────────────────────────────────────────────────────────
  service() {
    const { t, c } = this;
    const list = (keys) => h("div", {}, keys.map((k) => c.kv(k)));
    return [
      this.chips(),
      this.section(null,
        card(t.boiler, list(LIVE_BOILER)),
        card(t.counters, list(COUNTERS)),
        card(t.diag, list(["boiler_error", "bus_connection", "hours_till_service", "maintenance_due", "heating_load_limit", "hot_water_load_limit", "fan_speed", "outdoor_temperature", "outdoor_temperature_average"]))),
    ];
  }
}
