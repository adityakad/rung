import { Board, LEAGUES } from "./board.js";

const $ = (q, el = document) => el.querySelector(q), wait = (ms) => new Promise((r) => setTimeout(r, ms));
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"], ON = ["on the Street", "on the Verandah", "on the Rooftop", "in the Treetop", "up with the Kites"], TO = ["the Street", "the Verandah", "the Rooftop", "the Treetop", "the Kites"];
const nth = (n) => `${n}${["th", "st", "nd", "rd"][(n % 100 >> 3 ^ 1 && n % 10) < 4 && (n % 100 >> 3 ^ 1) ? n % 10 : 0] || "th"}`, num = (n) => n.toLocaleString("en-IN");
const ICONS = ["M8 34c0-7 1-13 2-18l8 2c1 5 4 8 9 9l9 2c4 1 6 4 6 8v3H8zM8 35h34M20 22l4-2M24 26l4-3", "M25 13c-5-4-11-4-17-2v27c6-2 12-2 17 2 5-4 11-4 17-2V11c-6-2-12-2-17 2zM25 13v27", "M12 9h26l-4 32H16zM14 22c6-4 10 4 22 0"];
const store = { get: (k, or) => { try { return JSON.parse(localStorage.getItem(k)) ?? or; } catch { return or; } }, set: (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private window */ } } };
let names = store.get("rung-habits", ["Walk", "Read", "Drink water"]), world = store.get("rung-world", null), state = null, busy = false;
const board = new Board($("#board"));

async function api(path, body) {
  const r = await fetch(`/api/worlds${path}`, body === undefined ? {} : { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) }), out = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(typeof out.detail === "string" ? out.detail : "Something went wrong. Try again."), { code: r.status });
  return out;
}
const mine = (path, body) => api(`/${world}${path}`, body);

function pop(text, at) { const b = at.getBoundingClientRect(), s = el("span", "", text); s.style.left = `${Math.min(innerWidth - 80, Math.max(80, b.x + b.width / 2))}px`; s.style.top = `${Math.max(80, b.y + b.height * 0.3)}px`; $("#pops").append(s); setTimeout(() => s.remove(), 1500); }
async function shout(text, ms) { const b = $("#banner"); b.textContent = text; b.classList.add("show"); await wait(ms); b.classList.remove("show"); }

const WHAT = { full1: () => "All three in a day", full2: () => "All three, two days", full_run: () => "All three, two days running", monday: () => "Something on Monday", wednesday: () => "All three on Wednesday", weekend: () => "Saturday and Sunday", run4: () => "Four days running", ten: () => "10 stamps", fifteen: () => "15 stamps" };
const task = (c) => WHAT[c]?.() ?? `${names["abc".indexOf(c[0])]}, ${c[1]} times`;

/* ---------- drawing the page from what the server says ---------- */
const habits = names.map((name, h) => {
  const card = el("div", "habit"), input = el("input"), press = el("button", "press"), dots = el("div", "dots"); input.value = name; input.maxLength = 16; input.id = `habit-${h}`; input.setAttribute("aria-label", `Name of habit ${h + 1}`); press.type = "button";
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"), path = document.createElementNS("http://www.w3.org/2000/svg", "path"); svg.setAttribute("viewBox", "0 0 50 50"); path.setAttribute("d", ICONS[h]); svg.append(path); press.append(svg);
  for (let i = 0; i < 7; i++) dots.append(el("i"));
  input.addEventListener("change", () => { names[h] = input.value.trim() || ["Walk", "Read", "Drink water"][h]; input.value = names[h]; store.set("rung-habits", names); show(); });
  press.addEventListener("click", () => act(async () => { press.classList.add("is-in", "thud"); setTimeout(() => press.classList.remove("thud"), 400); const r = await mine("/stamp", { habit: h }); won(r.won, press); show(r.state); board.step(r.state.squares, 700); }));
  card.append(input, press, dots); $("#habits").append(card); return { input, press, dots };
});
async function won(list, at) { for (const w of list) { if (w.kind === "line" || w.kind === "card") at = $("#bingo"); pop({ stamp: `+${w.points}`, full: `All three! +${w.points}`, line: `Bingo! +${w.points}`, card: `Full card! +${w.points}`, gift: `+${w.points}` }[w.kind], at); await wait(380); } }

function show(next = state) {
  state = next; if (!state) return; const { you, weekday } = state, top = you.league === 4, low = you.league === 0;
  $("#when").textContent = state.over ? "The season's over" : `${DAYS[weekday]}, week ${state.week} of ${state.weeks}`;
  $("#where").textContent = state.over ? `You finished ${ON[you.league]} with ${num(you.total)} points.` : `You're ${nth(you.rank)} of ${you.size} ${ON[you.league]}.`;
  $("#fate").textContent = state.over ? you.league === 4 ? "You made it to the top of the board." : "Think you can get higher? Go again." : you.rank <= 5 ? (top ? "You're at the top of the board. Stay there." : you.points ? `Stay in the top 5 till Sunday and you climb to ${TO[you.league + 1]}.` : `Earn some points to climb to ${TO[you.league + 1]}.`) : you.rank > you.size - 5 ? (low ? "You can't fall any lower. Only up from here." : "You're standing by the snake. Bottom 5 get eaten on Sunday.") : `Top 5 climb on Sunday. Bottom 5 ${low ? "stay put down here" : "get eaten"}.`;
  habits.forEach(({ press, dots, input }, h) => {
    const inked = !state.over && you.masks[weekday] >> h & 1; press.classList.toggle("is-in", !!inked); press.disabled = !!inked || state.over; press.setAttribute("aria-label", inked ? `${names[h]}, stamped today` : `Stamp ${names[h]} for today`); if (document.activeElement !== input) input.value = names[h];
    [...dots.children].forEach((d, i) => { d.className = you.masks[i] >> h & 1 ? "on" : i < weekday ? "missed" : ""; if (i === weekday && !state.over) d.classList.add("today"); });
  });
  $("#gift-title").textContent = you.streak ? `${you.streak}-day streak` : "Streak gifts";
  $("#gifts").replaceChildren(...you.gifts.map((g) => {
    const li = el("li"), b = el("button", `is-${g.is}`); b.type = "button"; b.disabled = g.is !== "ready" || state.over; b.append(el("b", "", g.is === "open" ? "✓" : g.points), el("span", "", `Day ${g.n}`)); b.setAttribute("aria-label", `Day ${g.n}, ${g.points} points, ${{ open: "opened", ready: "ready to open", ahead: "not reached yet" }[g.is]}`);
    b.addEventListener("click", () => act(async () => { const r = await mine("/gift", { day: g.day }); pop(`+${r.won[0].points}`, b); show(r.state); board.step(r.state.squares, 700); })); li.append(b); return li;
  }));
  const inLine = new Set(you.lines.flatMap((i) => [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]][i]));
  $("#bingo").replaceChildren(...you.card.map((c, i) => { const li = el("li", you.done[i] ? (inLine.has(i) ? "is-done in-line" : "is-done") : "", task(c)); if (you.done[i]) li.append(el("span", "sr", " done")); return li; }));
  $("#group").replaceChildren(...state.group.map((p) => { const li = el("li", `${p.you ? "me" : p.rank <= 5 && !top ? "up" : p.rank > state.group.length - 5 && !low ? "down" : ""}${p.rank === 6 || p.rank === state.group.length - 4 ? " cut" : ""}`); li.append(el("span", "", p.rank), el("span", "", p.name), el("span", "", p.points)); return li; }));
  const me = $("#group .me"); if (me) $("#group").scrollTop = me.offsetTop - $("#group").offsetTop - 110;
  for (const b of document.querySelectorAll("#clock button")) { b.disabled = busy; b.hidden = state.over && b.id !== "next"; }
  $("#next").textContent = state.over ? "Start a new season" : weekday === 6 ? "End the week" : "Next day";
  $("#board").setAttribute("aria-label", `A snakes and ladders board with 3,000 players. You're on square ${state.squares[0] + 1} of 150.`);
}

/* ---------- letting time pass ---------- */
async function pass({ frames, ended, state: next }) {
  for (const f of frames) await board.step(f, 420);
  if (ended) {
    await board.step(ended.squares, 700); shout("Sunday night", 1100); await wait(500);
    const was = ended.squares; await board.week(ended.went, (p) => Math.floor(was[p] / 30), next.squares);
    show(next); await shout(ended.moved > 0 ? `You climbed to ${TO[ended.league + 1]}!` : ended.moved < 0 ? `Eaten! Back down to ${TO[ended.league - 1]}.` : `${nth(ended.rank)}. You stay ${ON[ended.league]}.`, 2200);
  } else { show(next); await board.step(next.squares); }
}
async function act(work) {
  if (busy || !state) return; busy = true; for (const b of document.querySelectorAll("#clock button")) b.disabled = true;
  try { await work(); } catch (e) { if (e.code === 404) { await fresh(); pop("Your old world was tidied away. Here's a new one.", $("#where")); } else { pop(e.code ? e.message : "Can't reach the server. Try again.", $("#where")); if (e.code === 409) show((await mine("")).state); } } finally { busy = false; show(); }
}
const see = () => { const b = $("#board").getBoundingClientRect(); if (innerWidth <= 800 && (b.top < -b.height * 0.35 || b.top > innerHeight * 0.4)) $(".board").scrollIntoView({ behavior: "smooth", block: "center" }); };
$("#next").addEventListener("click", () => act(async () => { if (state.over) return fresh(); see(); await pass(await mine("/night", { day: state.day })); }));
for (const [id, keep] of [["#keep", true], ["#skip", false]]) $(id).addEventListener("click", () => act(async () => {
  see(); const b = $("#banner"), slow = setTimeout(() => { b.textContent = keep ? "Being very good" : "Putting your feet up"; b.classList.add("show"); }, 350); let r;
  try { r = await mine("/week", { day: state.day, keep }); } finally { clearTimeout(slow); b.classList.remove("show"); }
  await pass(r);
}));
$("#again").addEventListener("click", () => act(async () => { await fresh(); scrollTo({ top: 0, behavior: "smooth" }); }));

/* ---------- cheating ---------- */
const CHEATS = [
  ["storm", "Click like mad", "Open one 15-point gift 200 times, 20 clicks at once.", "Click 200 times", (r) => [`One gift is worth ${r.should} points.`, r.old.paid, r.new.paid, `paid ${r.old.times} times`, `paid ${r.new.times === 1 ? "once" : `${r.new.times} times`}`, "points"]],
  ["loop", "Go round again", "Keep opening the gifts from a single 7-day streak, 70 times over.", "Claim 70 times", (r) => [`A full streak is worth ${r.should} points.`, r.old.paid, r.new.paid, `${r.old.times} of ${r.tries} worked`, `${r.new.times} of ${r.tries} worked`, "points"]],
  ["twice", "End the week twice", "Run Sunday night two times, as a scheduler might after a hiccup.", "End it twice", (r) => ["Nobody should move the second time.", r.old.dropped, r.new.dropped, "wrongly dropped", "wrongly dropped", "people"]],
];
for (const [key, title, about, label, read] of CHEATS) {
  const box = el("article", "trick"), go = el("button", "try", label), out = el("div", "result"); go.type = "button"; out.setAttribute("role", "status"); out.append(el("p", "waiting", "Nobody's tried this yet."));
  go.addEventListener("click", async () => {
    if (!state || go.disabled) return; go.disabled = true; out.replaceChildren(el("p", "waiting", "Cheating as fast as it can"));
    try {
      const r = await mine(`/cheat/${key}`, {}), [should, old, now, a, b, unit] = read(r), most = Math.max(old, now, 1);
      const row = (name, n, note, good) => { const d = el("div", `row${good ? " good" : ""}`), t = el("div"), bar = el("span", "bar"), i = el("i"); t.append(el("span", "", `${name}: ${note}`), el("b", "", `${num(n)} ${unit}`)); bar.append(i); d.append(t, bar); setTimeout(() => { i.style.width = `${n ? Math.max(1.5, n / most * 100) : 0}%`; }, 40); return d; };
      out.replaceChildren(el("p", "", should), row("Old version", old, a), row("Rung", now, b, true));
      $("#books").textContent = r.new.audit.ok ? `Books checked: after all that, the ${num(r.new.audit.entries)} entries in the copy's ledger still add up to everyone's points.` : "The books don't balance. That's a bug.";
    } catch (e) { out.replaceChildren(el("p", "", e.code ? e.message : "Can't reach the server. Try again.")); } finally { go.disabled = false; }
  });
  box.append(el("h3", "", title), el("p", "", about), go, out); $("#cheats").append(box);
}

async function fresh() { const made = await api("", {}); world = made.id; store.set("rung-world", world); show(made.state); board.set(made.state.squares); }
(async () => {
  try { if (world) { const s = (await mine("")).state; show(s); board.set(s.squares); } else await fresh(); }
  catch (e) { try { await fresh(); } catch { $("#where").textContent = "The server's not answering. Reload in a minute."; } }
})();
