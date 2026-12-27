"""Records-style admin console and a separate customer chat page. Run once."""
from pathlib import Path

CONSOLE = r'''<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delivery Records</title>
<style>
*{box-sizing:border-box}[hidden]{display:none!important}
body{margin:0;font:14px/1.5 "Segoe UI",Arial,sans-serif;color:#222;background:#fff}
header{display:flex;justify-content:space-between;align-items:center;padding:10px 20px;border-bottom:1px solid #ccc;background:#f7f7f7}
header b{font-size:16px}
button,input,select{font:inherit;padding:5px 10px;border:1px solid #aaa;border-radius:3px;background:#fff;color:#222}
button{cursor:pointer;background:#f3f3f3}button:hover{background:#e8e8e8}button:disabled{opacity:.5;cursor:default}
a{color:#0b57a4}
#error{color:#a40000;padding:0 20px}
#login{max-width:320px;margin:80px auto}#login input,#login button{width:100%;margin-top:8px}
#summary{display:flex;flex-wrap:wrap;gap:28px;padding:10px 20px;border-bottom:1px solid #ddd}#summary b{margin-left:6px}
nav{display:flex;gap:22px;padding:0 20px;border-bottom:1px solid #ccc}
nav button{border:0;background:none;border-radius:0;padding:10px 0;border-bottom:3px solid transparent}
nav button.on{border-color:#0b57a4;font-weight:600}
.layout{display:flex;align-items:flex-start;gap:20px;padding:14px 20px}
.records{flex:1;min-width:0;overflow-x:auto}
.tools{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;align-items:center}
table{border-collapse:collapse;width:100%}
th,td{border:1px solid #ddd;padding:6px 9px;text-align:left;vertical-align:top}
th{background:#f3f3f3;font-weight:600;white-space:nowrap}tbody tr:nth-child(even){background:#fafafa}tr.on{background:#e8f1fb!important}
#record{width:440px;flex:none;border:1px solid #ccc;padding:14px;position:sticky;top:10px}
#record h3{margin:0 0 10px;font-size:15px;display:flex;justify-content:space-between;align-items:center}
#facts th{width:130px}#history{max-height:300px;overflow:auto;margin-top:6px}#history td:first-child{white-space:nowrap}
h4{margin:14px 0 0;font-size:14px}
form.reply{display:flex;gap:8px;margin-top:10px}form.reply input{flex:1;min-width:0}
@media(max-width:1000px){.layout{flex-direction:column}#record{width:100%;position:static}.records{width:100%}}
</style>

<header><b>Delivery Records</b><button id="out" hidden>Sign out</button></header>
<form id="login"><b>Sign in</b><input id="token" type="password" placeholder="Password" required><button>Sign in</button></form>
<p id="error"></p>

<div id="app" hidden>
<div id="summary"><span>Customers contacted<b id="m1"></b></span><span>Resolved<b id="m2"></b></span>
<span>Rescued<b id="m3"></b></span><span>Median time to resolve<b id="m4"></b></span><span>Needs attention<b id="m5"></b></span></div>
<nav><button id="tabF" class="on">Failed deliveries</button><button id="tabC">Contact records</button></nav>
<div class="layout">
<div class="records">
  <div id="failed">
    <div class="tools"><input id="awb" placeholder="AWB number"><button id="start">Start chat</button>
      <span style="flex:1"></span><button id="prev">Previous</button><span id="pageno"></span><button id="next">Next</button></div>
    <table><thead><tr><th>AWB</th><th>Brand</th><th>City</th><th>Reason</th><th>Amount</th><th>Status</th><th>Action</th></tr></thead><tbody id="ndrs"></tbody></table>
  </div>
  <div id="contacted" hidden>
    <div class="tools"><input id="search" placeholder="Search AWB, brand or city">
      <select id="filter"><option value="">All statuses</option></select><button id="csv">Download CSV</button></div>
    <table><thead><tr><th>Started</th><th>AWB</th><th>Brand</th><th>Reason</th><th>Status</th><th>Outcome</th><th>Action</th></tr></thead><tbody id="chats"></tbody></table>
  </div>
</div>
<div id="record" hidden>
  <h3><span id="title"></span><button id="close">Close</button></h3>
  <table id="facts"></table>
  <h4>History</h4>
  <div id="history"><table><tbody id="events"></tbody></table></div>
  <p><button id="take">Take over</button> &nbsp; <a id="link" target="_blank">Open customer's chat page (demo)</a></p>
  <form class="reply" id="reply" hidden><input id="person" placeholder="Message to the customer"><button>Send</button></form>
</div>
</div>
</div>

<script>
const $ = id => document.getElementById(id);
const STATUS = {open:"Waiting for reply", confirm:"Waiting for confirmation", closed:"Closed", handoff:"Needs attention", human:"With ops team", opted_out:"Opted out"};
const OUTCOME = {reattempt:"New delivery slot", address:"Address updated", "payment-mode":"Changed to prepaid", rto:"Return to seller"};
const WHO = {agent:"Sent", customer:"Customer", system:"System"};
const words = s => (s || "").toLowerCase().replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
const when = at => at ? new Date(at).toLocaleString([], {day:"2-digit", month:"short", hour:"2-digit", minute:"2-digit"}) : "";
let token = "", page = 1, ndrs = [], chats = [], current = null;
try { token = sessionStorage.getItem("token") || ""; } catch (e) {}

async function api(path, body) {
  const r = await fetch("/api/console/" + path, {method: body ? "POST" : "GET",
    headers: {"X-Console-Token": token, "Content-Type": "application/json"}, body: body && JSON.stringify(body)});
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(r.status === 401 ? "Wrong password" : data.detail || "Request failed (" + r.status + ")");
  return data;
}
async function run(task, button) {
  $("error").textContent = ""; if (button) button.disabled = true;
  try { await task(); } catch (e) { $("error").textContent = e.message; }
  if (button) button.disabled = false;
}
function row(cells, id, label, action) {
  const tr = document.createElement("tr");
  cells.forEach(c => { const td = document.createElement("td"); td.textContent = c ?? ""; tr.append(td); });
  if (label) {
    const b = document.createElement("button"); b.textContent = label; b.onclick = () => run(action, b);
    const td = document.createElement("td"); td.append(b); tr.append(td);
  }
  if (id && id === current) tr.className = "on";
  return tr;
}
function draw() {
  $("pageno").textContent = "Page " + page;
  $("ndrs").replaceChildren(...ndrs.map(n => {
    const c = chats.find(x => x.awb === n.awb);
    return row([n.awb, n.brand, n.address.city, words(n.reason_code), "Rs " + n.cod_amount, c ? STATUS[c.state] : "Not contacted"],
      c?.id, c ? "View" : "Start chat", () => c ? show(c.id) : start(n.awb));
  }));
  const q = $("search").value.toLowerCase();
  const rows = chats.filter(c => (!$("filter").value || c.state === $("filter").value)
    && `${c.awb} ${c.brand} ${c.city}`.toLowerCase().includes(q));
  $("chats").replaceChildren(...rows.map(c =>
    row([when(c.started), c.awb, c.brand, words(c.reason), STATUS[c.state], OUTCOME[c.outcome] || "-"], c.id, "View", () => show(c.id))));
}
async function refresh() {
  const data = await api("chats"), m = data.metrics;
  chats = data.chats;
  $("m1").textContent = m.contacted; $("m2").textContent = m.resolved; $("m3").textContent = m.rescued_percent + "%";
  $("m4").textContent = m.median_minutes_to_resolve === null ? "-" : m.median_minutes_to_resolve + " min";
  $("m5").textContent = chats.filter(c => c.state === "handoff").length;
  draw(); if (current) await showRecord();
}
async function loadNdrs() { ndrs = (await api("ndrs?page=" + page)).data; draw(); }
async function start(awb) { const chat = await api("chats", {awb}); current = chat.conversation_id; await refresh(); }
async function show(id) { current = id; draw(); await showRecord(); }
async function showRecord() {
  const c = chats.find(x => x.id === current); if (!c) return;
  const data = await api("chats/" + current);
  $("record").hidden = false; $("title").textContent = "Shipment " + c.awb;
  $("facts").replaceChildren(...[["Brand", c.brand], ["City", c.city], ["Amount", "Rs " + c.amount], ["Failure reason", words(c.reason)],
    ["Status", STATUS[data.state]], ["Outcome", OUTCOME[c.outcome] || "-"]].map(([name, value]) => {
      const tr = row([value]), th = document.createElement("th"); th.textContent = name; tr.prepend(th); return tr; }));
  $("events").replaceChildren(...data.events.map(e => row([when(e.at), WHO[e.who], e.text])));
  $("link").href = "/chat/" + current;
  $("take").hidden = data.state === "human" || data.state === "opted_out";
  $("reply").hidden = data.state !== "human";
}
function tab(failed) {
  $("failed").hidden = !failed; $("contacted").hidden = failed;
  $("tabF").classList.toggle("on", failed); $("tabC").classList.toggle("on", !failed);
}
function download() {
  const cell = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const lines = [["Started", "AWB", "Brand", "City", "Amount", "Reason", "Status", "Outcome"],
    ...chats.map(c => [c.started, c.awb, c.brand, c.city, c.amount, words(c.reason), STATUS[c.state], OUTCOME[c.outcome] || ""])];
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([lines.map(l => l.map(cell).join(",")).join("\n")], {type: "text/csv"}));
  a.download = "contact-records.csv"; a.click();
}
for (const [value, label] of Object.entries(STATUS)) $("filter").add(new Option(label, value));
async function enter() {
  await refresh();
  try { sessionStorage.setItem("token", token); } catch (e) {}
  $("login").hidden = true; $("app").hidden = false; $("out").hidden = false;
  await loadNdrs();
}
$("login").onsubmit = e => { e.preventDefault(); token = $("token").value; run(enter, e.submitter); };
$("out").onclick = () => { try { sessionStorage.clear(); } catch (e) {} location.reload(); };
$("tabF").onclick = () => tab(true); $("tabC").onclick = () => tab(false);
$("prev").onclick = () => run(async () => { if (page > 1) { page--; await loadNdrs(); } });
$("next").onclick = () => run(async () => { page++; await loadNdrs(); });
$("start").onclick = () => run(async () => {
  const awb = $("awb").value.trim(); if (!awb) throw new Error("Enter an AWB number"); await start(awb); }, $("start"));
$("close").onclick = () => { current = null; $("record").hidden = true; draw(); };
$("take").onclick = () => run(async () => { await api(`chats/${current}/takeover`, {}); await refresh(); }, $("take"));
$("reply").onsubmit = e => { e.preventDefault(); run(async () => {
  const text = $("person").value.trim(); if (!text) return;
  await api(`chats/${current}/agent`, {text}); $("person").value = ""; await showRecord(); }, e.submitter); };
$("search").oninput = draw; $("filter").onchange = draw; $("csv").onclick = download;
setInterval(() => { if (!$("app").hidden) run(refresh); }, 10000);
if (token) run(enter);
</script>
'''

ROUTES = r'''"""The customer's chat page. The long random chat id in the link is the only key."""
from pathlib import Path
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from .. import services
from . import eval_routes

router = APIRouter()

@router.get("/chat/{conversation_id}")
def chat_page(conversation_id: str):
    return FileResponse(Path(__file__).with_name("chat.html"))

@router.get("/api/chat/{conversation_id}")
def messages(conversation_id: str):
    saved = services.store.load(conversation_id)
    if not saved:
        raise HTTPException(404, "chat not found")
    return {"brand": saved[1]["ndr"]["brand"],
            "messages": [{"who": who, "text": text}                      # no internal notes
                         for _, who, text in services.store.events(conversation_id) if who != "system"]}

@router.post("/api/chat/{conversation_id}/messages")
def reply(conversation_id: str, body: eval_routes.Message):
    return eval_routes.message(conversation_id, body)
'''

CHAT = r'''<!doctype html>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delivery chat</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:15px/1.45 system-ui,"Segoe UI",sans-serif;background:#d6d3cd;display:flex;justify-content:center;height:100vh;height:100dvh}
.phone{width:100%;max-width:440px;display:flex;flex-direction:column;background:#efeae2}
header{background:#0f766e;color:#fff;padding:14px 16px}header b{display:block;font-size:17px}header small{opacity:.8}
#log{flex:1;overflow:auto;padding:14px;display:flex;flex-direction:column;gap:7px}
.m{max-width:82%;padding:8px 12px;border-radius:12px;white-space:pre-wrap;box-shadow:0 1px 1px #0002}
.agent{background:#fff;align-self:flex-start}.customer{background:#d9fdd3;align-self:flex-end}
.chips{display:flex;gap:6px;overflow-x:auto;padding:6px 10px}
.chips button{font:13px system-ui;white-space:nowrap;border:1px solid #cbd5d1;background:#fff;border-radius:99px;padding:5px 11px}
form{display:flex;gap:8px;padding:10px;background:#f0f2f5}
input{flex:1;min-width:0;font:inherit;border:0;border-radius:99px;padding:11px 16px}
form button{font:inherit;border:0;border-radius:99px;background:#0f766e;color:#fff;padding:0 18px}
button:disabled{opacity:.5}
</style>
<div class="phone">
<header><b id="brand">Delivery chat</b><small>About your delivery</small></header>
<div id="log"></div>
<div class="chips" id="chips"></div>
<form id="form"><input id="text" placeholder="Type a message" autocomplete="off"><button>Send</button></form>
</div>
<script>
const $ = id => document.getElementById(id);
const url = "/api/chat/" + location.pathname.split("/").pop();
let count = -1, busy = false;
async function load() {
  const r = await fetch(url);
  if (!r.ok) { $("brand").textContent = "This chat is no longer available"; return; }
  const data = await r.json();
  if (data.messages.length === count) return;
  count = data.messages.length; $("brand").textContent = data.brand;
  $("log").replaceChildren(...data.messages.map(m => {
    const d = document.createElement("div"); d.className = "m " + m.who; d.textContent = m.text; return d; }));
  $("log").scrollTop = $("log").scrollHeight;
}
async function send(text) {
  if (busy || !text.trim()) return false;
  busy = true; $("form").querySelector("button").disabled = true;
  let ok = false;
  try {
    ok = (await fetch(url + "/messages", {method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({text})})).ok;
    await load();
  } catch (e) {}
  busy = false; $("form").querySelector("button").disabled = false;
  if (!ok) alert("Message not sent. Please try again.");
  return ok;
}
$("form").onsubmit = async e => { e.preventDefault(); if (await send($("text").value)) $("text").value = ""; };
["tomorrow evening", "kal shaam ko bhej do", "cancel the order", "yes", "no", "STOP"].forEach(text => {
  const b = document.createElement("button"); b.textContent = text; b.onclick = () => send(text); $("chips").append(b); });
load(); setInterval(load, 4000);
</script>
'''

def swap(path, old, new):
    text = changed.get(path) or Path(path).read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise SystemExit(f"Nothing changed. Expected line not found in {path}: {old}")
    changed[path] = text.replace(old, new)

if Path("app/api/chat.html").exists():
    raise SystemExit("Already added.")
changed = {}                                       # check everything before writing anything
swap("app/main.py", "import console_routes,", "import chat_routes, console_routes,")
swap("app/main.py", "app.include_router(console_routes.page)",
     "app.include_router(chat_routes.router)\napp.include_router(console_routes.page)")
swap("app/api/console_routes.py", '"reason": data["ndr"]["reason_code"], "state"',
     '"reason": data["ndr"]["reason_code"], "city": data["ndr"]["address"].get("city"),\n'
     '            "amount": data["ndr"]["cod_amount"], "started": events[0][0] if events else None, "state"')
changed.update({"app/api/console.html": CONSOLE, "app/api/chat_routes.py": ROUTES, "app/api/chat.html": CHAT})
for path, text in changed.items():
    Path(path).write_text(text, encoding="utf-8")
    print("written", path)
readme = Path("README.md")                          # keep the demo steps in line with the new screen
text = readme.read_text(encoding="utf-8")
start, end = text.find("## Try it"), text.find("Re-attempts run from")
if 0 <= start < end:
    steps = ("## Try it\n1. Sign in at `/console` and press **Start chat** next to a failed delivery.\n"
             "2. Press **Open customer's chat page** and reply as the customer: `tomorrow evening`, then `yes`. "
             "Customers do not log in, their link opens the chat.\n"
             "3. Back in the console, see the status and history, or press **Take over**.\n\n")
    readme.write_text(text[:start] + steps + text[end:], encoding="utf-8")