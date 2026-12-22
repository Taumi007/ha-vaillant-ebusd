// Styles: only Home Assistant theme variables, in the look of ClimateMesh.
export const STYLE = `
:host {
  --cm-bg: var(--primary-background-color);
  --cm-card: var(--card-background-color, var(--ha-card-background, #fff));
  --cm-text: var(--primary-text-color);
  --cm-sub: var(--secondary-text-color);
  --cm-div: var(--divider-color);
  --cm-accent: var(--primary-color);
  --cm-raised: color-mix(in srgb, var(--cm-card) 88%, var(--cm-text) 12%);
  --cm-hover: color-mix(in srgb, var(--cm-card) 82%, var(--cm-text) 18%);
  --cm-sel: color-mix(in srgb, var(--cm-card) 75%, var(--cm-accent) 25%);
  --cm-heat: var(--state-climate-heat-color, #ff8100);
  --cm-cool: var(--state-climate-cool-color, #2b9af9);
  --cm-ok: var(--success-color, #43a047);
  --cm-warn: var(--warning-color, #ffa600);
  --cm-bad: var(--error-color, #db4437);
  display: flex; flex-direction: column; height: 100vh; height: 100dvh; overflow: hidden;
  background: var(--cm-bg); color: var(--cm-text);
  font-family: var(--paper-font-body1_-_font-family, Roboto, system-ui, sans-serif); font-size: 14px;
  -webkit-tap-highlight-color: transparent;
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
button { font: inherit; color: inherit; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; }
button:focus-visible, input:focus-visible { outline: 2px solid var(--cm-accent); outline-offset: 1px; }
.ico { flex: none; --mdc-icon-size: 20px; display: inline-flex; }
.muted { color: var(--cm-sub); }
.small { font-size: 12px; }
.grow { flex: 1; min-width: 0; }
.empty { padding: 32px; color: var(--cm-sub); line-height: 1.5; }

header { flex: none; display: flex; align-items: center; gap: 8px; height: var(--header-height, 56px); padding: 0 8px; padding-left: max(8px, env(safe-area-inset-left));
  background: var(--app-header-background-color, var(--cm-card)); color: var(--app-header-text-color, var(--cm-text)); border-bottom: 1px solid var(--cm-div); }
.icon-btn { display: inline-flex; align-items: center; justify-content: center; width: 44px; height: 44px; border-radius: 50%; border: 0; background: transparent; flex: none; }
.icon-btn:hover { background: var(--cm-hover); }
.menu-btn { display: none; }
:host([narrow]) .menu-btn, :host([sidebar-hidden]) .menu-btn { display: inline-flex; }
.brand { display: flex; align-items: center; gap: 8px; font-size: 20px; padding-left: 8px; white-space: nowrap; }
.tabs { display: flex; align-self: stretch; margin-left: 8px; overflow-x: auto; scrollbar-width: none; }
.tabs::-webkit-scrollbar { display: none; }
.tab { flex: none; background: none; border: 0; border-bottom: 2px solid transparent; padding: 0 12px; min-width: 56px; opacity: .7; font-weight: 500; }
.tab.active { opacity: 1; border-bottom-color: currentColor; }
.tab .tico { display: none; --mdc-icon-size: 22px; }
.outdoor { display: inline-flex; align-items: center; gap: 4px; border: 0; background: none; min-height: 44px; padding: 0 12px; font-variant-numeric: tabular-nums; white-space: nowrap; }
@media (max-width: 760px) { .tab .tl { display: none; } .tab .tico { display: inline-flex; } .tab { min-width: 44px; padding: 0 9px; } }
:host([narrow]) .brand { display: none; }
:host([narrow]) header { gap: 2px; }
:host([narrow]) .tabs { margin-left: 0; flex: 1; justify-content: space-between; }
:host([narrow]) .tab { min-width: 0; flex: 1 1 0; padding: 0; }
:host([narrow]) header > .grow { display: none; }
:host([narrow]) .outdoor { padding: 0 4px; }

main { flex: 1; min-height: 0; position: relative; }
.view { position: absolute; inset: 0; overflow-y: auto; overscroll-behavior: contain; -webkit-overflow-scrolling: touch;
  padding: 16px max(16px, env(safe-area-inset-right)) calc(24px + env(safe-area-inset-bottom)) max(16px, env(safe-area-inset-left)); }
.summary { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }
.chip { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-height: 32px; padding: 0 12px; border-radius: 22px; border: 1px solid var(--cm-div); background: var(--cm-card); font-size: 13px; font-weight: 500; }
.chip.act { min-height: 44px; color: var(--cm-accent); }
.chip.heat { color: var(--cm-heat); }
.chip.cool { color: var(--cm-cool); }
.chip.ok .ico { color: var(--cm-ok); }
.chip.warn { color: var(--cm-warn); }
.chip.bad { color: var(--cm-bad); border-color: var(--cm-bad); }
.chip.active, .chip.primary { background: var(--cm-sel); color: var(--cm-accent); border-color: var(--cm-accent); }
.floor { margin-top: 16px; }
.floor > h2 { margin: 0 0 8px 4px; font-size: 13px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 12px; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr)); gap: 12px; align-items: start; }
.tile, .card { position: relative; border: 1px solid var(--cm-div); border-radius: var(--ha-card-border-radius, 12px); background: var(--cm-card); }
.tile { display: flex; flex-direction: column; gap: 8px; text-align: left; padding: 12px 14px 12px 16px; min-height: 120px; overflow: hidden; }
.tile::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--edge, transparent); }
.tile:hover { border-color: var(--cm-sub); }
.tile.heating { --edge: var(--cm-heat); }
.tile.alert { --edge: var(--cm-bad); }
.tile .top { display: flex; align-items: center; gap: 8px; color: var(--cm-sub); }
.tile.heating .top .ico { color: var(--cm-heat); }
.tile .name { flex: 1; font-weight: 600; font-size: 15px; color: var(--cm-text); }
.tile .temps { display: flex; align-items: baseline; gap: 8px; }
.big { font-size: 28px; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.1; }
.tile .target { color: var(--cm-sub); font-variant-numeric: tabular-nums; }
.badges { display: flex; flex-wrap: wrap; gap: 6px 12px; color: var(--cm-sub); font-size: 12px; }
.badge { display: inline-flex; align-items: center; gap: 3px; --mdc-icon-size: 16px; }
.card { display: flex; flex-direction: column; gap: 10px; padding: 14px 16px; }
.card.wide { grid-column: 1 / -1; }
.card h3 { margin: 0; font-size: 12px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
.card .headrow { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.hint { margin: 0; font-size: 12px; line-height: 1.45; color: var(--cm-sub); }
.hint.warnline { color: var(--cm-warn); }
.st-kv { display: flex; justify-content: space-between; gap: 12px; width: 100%; padding: 6px 0; min-height: 36px; align-items: center; text-align: left; border: 0; border-bottom: 1px solid var(--cm-div); background: none; }
.st-kv:last-child { border-bottom: none; }
.st-kv .k { color: var(--cm-sub); }
.st-kv .v { font-weight: 500; text-align: right; font-variant-numeric: tabular-nums; }
.stepper { display: flex; align-items: center; gap: 8px; }
.stepper .lbl { flex: 1; min-width: 0; color: var(--cm-sub); }
.stepper .val { min-width: 78px; text-align: center; font-size: 20px; font-weight: 600; font-variant-numeric: tabular-nums; }
.stepper .val.pending { opacity: .6; }
.stepper .icon-btn { border: 1px solid var(--cm-div); background: var(--cm-raised); }
.segment { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; border: 1px solid var(--cm-div); border-radius: 12px; overflow: hidden; }
.segment.many { display: flex; flex-wrap: wrap; gap: 1px; background: var(--cm-div); }
.segment.many button { flex: 1 1 130px; }
.segment button { min-height: 44px; padding: 4px 6px; border: 0; background: var(--cm-card); font-size: 13px; font-weight: 500; line-height: 1.2; }
.segment button.active { background: var(--cm-sel); color: var(--cm-accent); }
.segment.pending { opacity: .6; }
.field { display: flex; align-items: center; justify-content: space-between; gap: 12px; color: var(--cm-sub); }
input.text { min-height: 44px; width: 150px; padding: 0 10px; border: 1px solid var(--cm-div); border-radius: 10px; background: var(--cm-bg); color: var(--cm-text); font: inherit; font-size: 16px; }
.week { display: flex; flex-direction: column; gap: 4px; }
.wrow { display: flex; align-items: center; gap: 8px; }
.wday { width: 28px; font-size: 11px; color: var(--cm-sub); }
.wday.today { color: var(--cm-text); font-weight: 700; }
.wbar { position: relative; flex: 1; height: 14px; border-radius: 4px; overflow: hidden; background: var(--cm-raised); }
.wbar .seg { position: absolute; top: 0; bottom: 0; background: var(--cm-heat); opacity: .85; }
.wbar .now { position: absolute; top: 0; bottom: 0; width: 2px; margin-left: -1px; background: var(--cm-text); }
.wscale { display: flex; justify-content: space-between; margin-left: 36px; font-size: 10px; color: var(--cm-sub); }
.curve { width: 100%; height: auto; display: block; }
.curve text { font-size: 10px; fill: var(--cm-sub); }
.curve .axis { stroke: var(--cm-div); stroke-width: 1; }
.curve .line { fill: none; stroke: var(--cm-heat); stroke-width: 2.5; stroke-linejoin: round; }
.curve .here { fill: var(--cm-heat); stroke: var(--cm-card); stroke-width: 2; }
.days { display: flex; gap: 4px; }
.daychip { flex: 1; min-width: 0; min-height: 44px; padding: 0; border-radius: 10px; border: 1px solid var(--cm-div); background: var(--cm-card); color: var(--cm-sub); font-size: 13px; font-weight: 500; }
.daychip.on { background: var(--cm-sel); color: var(--cm-accent); border-color: var(--cm-accent); }
.prow { display: flex; align-items: center; gap: 8px; }
.prow input.text { flex: 1; min-width: 0; width: auto; }
.actions { display: flex; flex-wrap: wrap; gap: 8px; }

.scrim { position: absolute; inset: 0; background: rgba(0,0,0,.4); opacity: 0; pointer-events: none; transition: opacity .2s; z-index: 5; }
.scrim.open { opacity: 1; pointer-events: auto; }
.sheet { position: absolute; z-index: 6; top: 0; right: 0; bottom: 0; width: min(420px, 100%); display: flex; flex-direction: column; background: var(--cm-card);
  border-left: 1px solid var(--cm-div); transform: translateX(105%); visibility: hidden; transition: transform .22s ease, visibility .22s; }
.sheet.open { transform: none; visibility: visible; }
.shead { display: flex; align-items: center; gap: 8px; padding: 8px 8px 8px 16px; border-bottom: 1px solid var(--cm-div); font-size: 16px; font-weight: 600; }
.sbody { flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 16px; padding: 16px 16px calc(24px + env(safe-area-inset-bottom)); }
.sbody h3 { margin: 0 0 8px; font-size: 12px; font-weight: 500; color: var(--cm-sub); text-transform: uppercase; letter-spacing: .6px; }
@media (max-width: 760px) {
  .sheet { top: auto; left: 0; width: 100%; max-height: 88%; border-left: 0; border-radius: 16px 16px 0 0; transform: translateY(105%); }
}
@media (prefers-reduced-motion: reduce) { .sheet, .scrim { transition: none; } }
`;
