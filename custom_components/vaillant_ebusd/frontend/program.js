// Weekly programs: a chart per program and an editor in the sheet.
import { h, icon } from "./util.js";

export const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const MAX_WINDOWS = 3;

const minutes = (time) => {
  const [hh, mm] = time.split(":").map(Number);
  return hh * 60 + mm;
};
const share = (m) => `${(m / 1440) * 100}%`;

export function weekChart(t, program) {
  const now = new Date();
  const today = (now.getDay() + 6) % 7;
  return h("div", { class: "week" },
    DAYS.map((day, i) => h("div", { class: "wrow" },
      h("span", { class: `wday ${i === today ? "today" : ""}` }, t.days[i]),
      h("div", { class: "wbar" },
        (program[day] ?? []).map(([from, to]) => h("span", {
          class: "seg", title: `${from}–${to}`,
          style: { left: share(minutes(from)), width: share(minutes(to) - minutes(from)) },
        })),
        i === today ? h("span", { class: "now", style: { left: share(now.getHours() * 60 + now.getMinutes()) } }) : null))),
    h("div", { class: "wscale" }, ["0", "6", "12", "18", "24"].map((x) => h("span", {}, x))));
}

// A card with the chart; `key` as in the "programs" of vaillant_ebusd/get.
export function programCard(panel, key, title, hint) {
  const t = panel.t;
  const program = panel.system.programs[key];
  if (!program) return null;
  const complete = DAYS.every((day) => program[day]);
  return h("div", { class: "card" },
    h("div", { class: "headrow" }, h("h3", {}, title),
      complete && panel.admin
        ? h("button", { class: "chip act", onclick: () => panel.openSheet(editor(panel, key, title)) }, icon("pencil-outline"), t.edit)
        : null),
    complete ? weekChart(t, program) : h("p", { class: "hint" }, t.program_reading),
    h("p", { class: "hint" }, hint));
}

function editor(panel, key, title) {
  const t = panel.t;
  const program = panel.system.programs[key];
  const same = (a, b) => JSON.stringify(program[a]) === JSON.stringify(program[b]);
  const first = DAYS[(new Date().getDay() + 6) % 7];
  // Start with today and every day that has the same windows.
  const days = new Set(DAYS.filter((day) => same(day, first)));
  let windows = structuredClone(program[first]);
  let busy = false;

  const change = (i, side) => (e) => {
    // Browsers cannot enter 24:00; midnight as an end means the end of day.
    const value = e.target.value.slice(0, 5);
    if (!value) return;
    windows[i][side] = side === 1 && value === "00:00" ? "24:00" : value;
  };
  const time = (i, side) => h("input", {
    class: "text", type: "time", step: 600, required: true, disabled: busy,
    value: windows[i][side] === "24:00" ? "00:00" : windows[i][side], onchange: change(i, side),
  });

  const save = async () => {
    busy = true;
    panel.renderSheet();
    try {
      await panel.hass.callWS({
        type: "vaillant_ebusd/set_program", entry_id: panel.system.entry_id, program: key,
        days: DAYS.filter((day) => days.has(day)),
        windows: [...windows].sort((a, b) => a[0].localeCompare(b[0])),
      });
      panel.toast(t.saved);
      panel.closeSheet();
    } catch (err) {
      panel.toast(err?.message ?? String(err));
    }
    busy = false;
    await panel.load();
    panel.renderSheet();
  };

  return {
    title,
    body: () => [
      h("div", {}, h("h3", {}, t.edit_days),
        h("div", { class: "days" }, DAYS.map((day, i) => h("button", {
          class: `daychip ${days.has(day) ? "on" : ""}`, disabled: busy, "aria-pressed": String(days.has(day)),
          onclick: () => {
            // The first day chosen shows its own windows.
            if (!days.size) windows = structuredClone(program[day]);
            if (!days.delete(day)) days.add(day);
            panel.renderSheet();
          },
        }, t.days[i])))),
      h("div", {}, h("h3", {}, t.edit_windows),
        windows.length ? null : h("p", { class: "hint" }, t.no_window),
        windows.map((_, i) => h("div", { class: "prow", style: { marginBottom: "8px" } }, time(i, 0), "–", time(i, 1),
          h("button", { class: "icon-btn", title: t.remove, disabled: busy, onclick: () => { windows.splice(i, 1); panel.renderSheet(); } }, icon("delete-outline")))),
        windows.length < MAX_WINDOWS
          ? h("button", { class: "chip act", disabled: busy, onclick: () => {
              const last = windows.at(-1)?.[1] ?? "06:00";
              windows.push(last < "22:00" ? [last, "22:00"] : last < "24:00" ? [last, "24:00"] : ["06:00", "08:00"]);
              panel.renderSheet();
            } }, icon("plus"), t.add_window)
          : null),
      h("p", { class: "hint" }, t.edit_hint),
      h("div", { class: "actions" },
        h("button", { class: "chip act primary", disabled: busy || !days.size, onclick: save }, icon("content-save-outline"), busy ? t.saving : t.save),
        h("button", { class: "chip act", disabled: busy, onclick: () => panel.closeSheet() }, t.cancel)),
    ],
  };
}
