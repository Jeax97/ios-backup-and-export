"use strict";

// ---------------------------------------------------------------- i18n
const LANG = (navigator.language || "en").toLowerCase().startsWith("it") ? "it" : "en";
const LOCALE = LANG === "it" ? "it-IT" : (navigator.language || "en-GB");
const STR = {
  en: {
    title: "Open the backup", lead: "Chats are decrypted on this computer. Nothing is sent over the network.",
    password: "Backup password", remember: "Remember in the system keyring", open: "Open",
    backupOf: "Backup of {0}", encrypted: "encrypted", checking: "Checking the password… (this can take a few seconds)",
    decrypting: "Decrypting chats ({0}/{1})…", wrongPassword: "Wrong password.", locked: "Open this backup in the Explore tab first.",
    noWhatsapp: "No WhatsApp chats in this backup", pickChat: "Pick a chat", search: "Search chats or messages",
    all: "All", people: "People", groups: "Groups", archived: "Archived",
    accountN: "account {0}", nChats: "{0} chats", stats: "{0} chats, {1} messages", span: " · from {0} to {1}",
    loadingChats: "Loading chats…", you: "You", chatsLabel: "Chats", noChatName: "No chat with that name", noChats: "No chats",
    nArchived: "{0} archived chats", messagesLabel: "Messages", searching: "Searching…", noMessages: "No messages found",
    newest200: "Showing the 200 most recent", today: "Today", yesterday: "Yesterday",
    group: "Group", channel: "Channel", broadcast: "Broadcast list", nMessages: "{0} messages", loading: "Loading…",
    loadingOlder: "Loading earlier messages…", noResults: "No results", searchChat: "Search this chat",
    photoMissing: "📷 Photo not in the backup", gifMissing: "GIF not in the backup", videoMissing: "🎥 Video not in the backup",
    audioMissing: "🎤 Audio not in the backup", audioBroken: "🎤 Audio can't be played", notInBackup: "Not in the backup",
    document: "Document", openDoc: "Open", location: "Location", openMap: "open the map", contact: "Contact",
    groupEvent: "Group event", ephOnYou: "You turned on disappearing messages: {0}", ephOnThem: "{0} turned on disappearing messages: {1}",
    ephOn: "Disappearing messages turned on: {0}", ephOffYou: "You turned off disappearing messages", ephOffThem: "{0} turned off disappearing messages",
    ephOff: "Disappearing messages turned off", h24: "24 hours", d7: "7 days", d90: "90 days", nDays: "{0} days",
    unknownType: "Message type not recognised yet", eventType: "event type {0}",
    callOut: "Outgoing call", callIn: "Incoming call", viewOnce: "① View once", deleted: "🚫 This message was deleted",
    poll: "Poll", unsupported: "Unsupported message (type {0})", sticker: "Sticker", photo: "Photo",
    pPhoto: "📷 Photo", pVideo: "🎥 Video", pAudio: "🎤 Audio", pContact: "👤 Contact", pLocation: "📍 Location",
    pDocument: "📄 Document", pGif: "GIF", pSticker: "Sticker", pDeleted: "🚫 Deleted message", pPoll: "📊 Poll",
    pCall: "📞 Call", pEphemeral: "⏱️ Disappearing messages", pAlbum: "📷 Album",
    info: "About", device: "Device", backup: "Backup", account: "Account", chats: "Chats", period: "Period",
    privacy: "Everything happens on this computer. Chat databases are decrypted into a private folder in memory and deleted when you close the app; photos, videos and audio are decrypted on the fly and never written to disk.",
    close: "Close", back: "Back", toBottom: "Go to the latest message", errorPrefix: "Error",
  },
  it: {
    title: "Apri il backup", lead: "Le chat vengono decifrate su questo computer. Niente viene inviato in rete.",
    password: "Password del backup", remember: "Ricorda nel portachiavi di sistema", open: "Apri",
    backupOf: "Backup del {0}", encrypted: "cifrato", checking: "Verifico la password… (può richiedere qualche secondo)",
    decrypting: "Decifro le chat ({0}/{1})…", wrongPassword: "Password sbagliata.", locked: "Apri prima questo backup nella scheda Explore.",
    noWhatsapp: "Nessuna chat WhatsApp in questo backup", pickChat: "Seleziona una chat", search: "Cerca chat o messaggi",
    all: "Tutte", people: "Persone", groups: "Gruppi", archived: "Archiviate",
    accountN: "account {0}", nChats: "{0} chat", stats: "{0} chat, {1} messaggi", span: " · dal {0} al {1}",
    loadingChats: "Carico le chat…", you: "Tu", chatsLabel: "Chat", noChatName: "Nessuna chat con questo nome", noChats: "Nessuna chat",
    nArchived: "{0} chat archiviate", messagesLabel: "Messaggi", searching: "Cerco…", noMessages: "Nessun messaggio trovato",
    newest200: "Mostro i 200 più recenti", today: "Oggi", yesterday: "Ieri",
    group: "Gruppo", channel: "Canale", broadcast: "Lista broadcast", nMessages: "{0} messaggi", loading: "Carico…",
    loadingOlder: "Carico messaggi precedenti…", noResults: "Nessun risultato", searchChat: "Cerca in questa chat",
    photoMissing: "📷 Foto non presente nel backup", gifMissing: "GIF non presente nel backup", videoMissing: "🎥 Video non presente nel backup",
    audioMissing: "🎤 Audio non presente nel backup", audioBroken: "🎤 Audio non riproducibile", notInBackup: "Non presente nel backup",
    document: "Documento", openDoc: "Apri", location: "Posizione", openMap: "apri la mappa", contact: "Contatto",
    groupEvent: "Evento del gruppo", ephOnYou: "Hai attivato i messaggi effimeri: {0}", ephOnThem: "{0} ha attivato i messaggi effimeri: {1}",
    ephOn: "Messaggi effimeri attivati: {0}", ephOffYou: "Hai disattivato i messaggi effimeri", ephOffThem: "{0} ha disattivato i messaggi effimeri",
    ephOff: "Messaggi effimeri disattivati", h24: "24 ore", d7: "7 giorni", d90: "90 giorni", nDays: "{0} giorni",
    unknownType: "Tipo di messaggio non ancora riconosciuto", eventType: "evento tipo {0}",
    callOut: "Chiamata in uscita", callIn: "Chiamata in arrivo", viewOnce: "① Visualizza una volta", deleted: "🚫 Messaggio eliminato",
    poll: "Sondaggio", unsupported: "Messaggio non supportato (tipo {0})", sticker: "Sticker", photo: "Foto",
    pPhoto: "📷 Foto", pVideo: "🎥 Video", pAudio: "🎤 Audio", pContact: "👤 Contatto", pLocation: "📍 Posizione",
    pDocument: "📄 Documento", pGif: "GIF", pSticker: "Sticker", pDeleted: "🚫 Messaggio eliminato", pPoll: "📊 Sondaggio",
    pCall: "📞 Chiamata", pEphemeral: "⏱️ Messaggi effimeri", pAlbum: "📷 Album",
    info: "Informazioni", device: "Dispositivo", backup: "Backup", account: "Account", chats: "Chat", period: "Periodo",
    privacy: "Tutto avviene su questo computer. I database delle chat vengono decifrati in una cartella privata in memoria e cancellati quando chiudi l'app; foto, video e audio vengono decifrati al momento e mai scritti su disco.",
    close: "Chiudi", back: "Indietro", toBottom: "Vai all'ultimo messaggio", errorPrefix: "Errore",
  },
};
const t = (k, ...a) => (STR[LANG][k] ?? STR.en[k] ?? k).replace(/\{(\d)\}/g, (_, i) => a[i]);
const fmtNum = n => Number(n || 0).toLocaleString(LOCALE);
const fmtDate = ts => new Date(ts * 1000).toLocaleDateString(LOCALE);
const PREVIEW = { image: "pPhoto", video: "pVideo", audio: "pAudio", contact: "pContact", location: "pLocation",
  document: "pDocument", gif: "pGif", sticker: "pSticker", deleted: "pDeleted", poll: "pPoll", call: "pCall",
  ephemeral: "pEphemeral", album: "pAlbum" };
const previewText = c => c.previewText && ["text", "link", "system", "other"].includes(c.previewType)
  ? c.previewText : PREVIEW[c.previewType] ? t(PREVIEW[c.previewType]) : (c.previewText || "");
const ERRORS = { "wrong-password": "wrongPassword", locked: "locked" };

function applyStatic() {
  document.documentElement.lang = LANG;
  document.querySelectorAll("[data-t]").forEach(el => { el.textContent = t(el.dataset.t); });
  document.querySelectorAll("[data-t-ph]").forEach(el => { el.placeholder = t(el.dataset.tPh); });
  document.querySelectorAll("[data-t-title]").forEach(el => { el.title = t(el.dataset.tTitle); el.setAttribute("aria-label", t(el.dataset.tTitle)); });
}

const $ = (s, el = document) => el.querySelector(s);
const S = {
  backups: [], backup: null, accounts: [], account: null,
  chats: [], filter: "all", chat: null, group: false,
  msgs: [], moreOlder: false, moreNewer: false, loading: false,
};

// ---------------------------------------------------------------- helpers
async function api(path, params = {}, opts = {}) {
  const u = new URL(path, location.origin);
  for (const [k, v] of Object.entries(params)) if (v != null) u.searchParams.set(k, v);
  const r = await fetch(u, opts);
  const data = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok || data.error) throw new Error(ERRORS[data.error] ? t(ERRORS[data.error]) : data.error || `HTTP ${r.status}`);
  return data;
}
const qs = (extra = {}) => new URLSearchParams({ b: S.backup, a: S.account, ...extra }).toString();
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const h = (tag, attrs = {}, html = "") => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v; else if (k === "style") el.style.cssText = v; else el.setAttribute(k, v);
  }
  if (html) el.innerHTML = html;
  return el;
};

function hue(str) {
  let x = 0;
  for (const c of String(str)) x = (x * 31 + c.codePointAt(0)) >>> 0;
  return x % 360;
}
const avColor = s => `hsl(${hue(s)} 38% 52%)`;
const senderColor = s => `hsl(${hue(s)} 60% ${matchMedia("(prefers-color-scheme: dark)").matches ? 68 : 36}%)`;

function initials(name) {
  const w = String(name || "?").replace(/^[~+\s]+/, "").split(/\s+/).filter(Boolean);
  if (!w.length) return "?";
  if (/^\d/.test(w[0])) return "#";
  return ((w[0][0] || "") + (w.length > 1 ? w[w.length - 1][0] : "")).toUpperCase();
}
const GROUP_SVG = '<svg viewBox="0 0 24 24"><path d="M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zm7.5 0a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM2 19c0-3.3 3.1-5.5 7-5.5s7 2.2 7 5.5v1H2v-1zm15.2 1v-1c0-1.7-.7-3.2-1.9-4.3 3.4.1 6.7 1.6 6.7 4.6v.7h-4.8z"/></svg>';

function avatar(chat, cls = "avatar") {
  const el = h("div", { class: cls, style: `--av:${avColor(chat.jid || chat.name)}` });
  const fallback = () => { el.innerHTML = chat.kind === "group" ? GROUP_SVG : esc(initials(chat.name)); };
  fallback();
  if (chat.jid) {
    const img = new Image();
    img.alt = "";
    img.onload = () => { el.textContent = ""; el.append(img); };
    img.src = `/avatar/${encodeURIComponent(chat.jid)}?${qs()}`;
  }
  return el;
}

const fmtTime = ts => new Date(ts * 1000).toLocaleTimeString(LOCALE, { hour: "2-digit", minute: "2-digit" });
function fmtDay(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const days = Math.round((new Date(now.toDateString()) - new Date(d.toDateString())) / 864e5);
  if (days === 0) return t("today");
  if (days === 1) return t("yesterday");
  const o = { weekday: "long", day: "numeric", month: "long" };
  if (d.getFullYear() !== now.getFullYear()) o.year = "numeric";
  const s = d.toLocaleDateString(LOCALE, o);
  return s[0].toUpperCase() + s.slice(1);
}
function fmtListDate(ts) {
  if (!ts) return "";
  const d = new Date(ts * 1000), now = new Date();
  const days = Math.round((new Date(now.toDateString()) - new Date(d.toDateString())) / 864e5);
  if (days === 0) return fmtTime(ts);
  if (days === 1) return t("yesterday");
  if (days < 7) return d.toLocaleDateString(LOCALE, { weekday: "short" });
  return d.toLocaleDateString(LOCALE, { day: "2-digit", month: "2-digit", year: "2-digit" });
}
const fmtSize = n => !n ? "" : n < 1024 ? `${n} B` : n < 1 << 20 ? `${(n / 1024).toFixed(0)} KB` : `${(n / 1048576).toFixed(1)} MB`;
const fmtDur = s => !s ? "" : `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
const dayKey = ts => ts ? new Date(ts * 1000).toDateString() : "";

// WhatsApp-style formatting on top of escaped text
function richText(raw, highlight) {
  let s = esc(raw);
  s = s.replace(/```([\s\S]+?)```/g, "<code>$1</code>")
    .replace(/(^|[\s(])\*(\S(?:[^*\n]*\S)?)\*(?=[\s).,!?:;]|$)/g, "$1<b>$2</b>")
    .replace(/(^|[\s(])_(\S(?:[^_\n]*\S)?)_(?=[\s).,!?:;]|$)/g, "$1<i>$2</i>")
    .replace(/(^|[\s(])~(\S(?:[^~\n]*\S)?)~(?=[\s).,!?:;]|$)/g, "$1<s>$2</s>")
    .replace(/\bhttps?:\/\/[^\s<]+[^\s<.,:;"')\]!?]/g, u => `<a href="${u}" target="_blank" rel="noopener noreferrer">${u}</a>`);
  if (highlight) {
    const re = new RegExp(`(${highlight.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi");
    s = s.split(/(<[^>]+>)/).map(p => p.startsWith("<") ? p : p.replace(re, "<mark>$1</mark>")).join("");
  }
  return s;
}

// ---------------------------------------------------------------- unlock
async function boot() {
  const st = await api("/api/state");
  S.backups = st.backups;
  const ready = S.backups.find(b => b.unlocked);
  if (ready) return enterApp(ready.id);
  showUnlock();
  const busy = S.backups.find(b => b.progress);
  if (busy) waitBackground(busy.id);
}

function showUnlock() {
  $("#app").hidden = true;
  $("#unlock").hidden = false;
  const list = $("#backup-list");
  list.innerHTML = "";
  S.backups.forEach((b, i) => {
    const row = h("label", { class: "backup" });
    row.innerHTML = `<input type="radio" name="bk" value="${esc(b.id)}" ${i === 0 ? "checked" : ""}>
      <div><b>${esc(b.device)}</b><span class="muted small">${esc(t("backupOf", b.date ? new Date(b.date).toLocaleString(LOCALE, { dateStyle: "short", timeStyle: "short" }) : "?"))} · iOS ${esc(b.ios)}${b.encrypted ? " · " + t("encrypted") : ""}</span></div>`;
    list.append(row);
  });
  list.hidden = S.backups.length < 2 && false;
  const sel = () => S.backups.find(b => b.id === $("input[name=bk]:checked").value);
  const syncPw = () => { $("#pw-field").hidden = $(".check").hidden = !sel().encrypted; };
  list.onchange = syncPw;
  syncPw();
  $("#pw").focus();
}

function progressText(p) {
  return p && p[0] === "decrypt" ? t("decrypting", p[1], p[2]) : t("checking");
}

function setProgress(msg) {
  const p = $("#unlock-progress");
  p.hidden = !msg;
  p.lastElementChild.textContent = msg || "";
}

async function waitBackground(bid) {
  $("#unlock-btn").disabled = true;
  for (;;) {
    const st = await api("/api/state");
    const b = st.backups.find(x => x.id === bid);
    if (b.unlocked) return enterApp(bid);
    if (!b.progress) { setProgress(""); $("#unlock-btn").disabled = false; return; }
    setProgress(progressText(b.progress));
    await new Promise(r => setTimeout(r, 600));
  }
}

$("#unlock-form").addEventListener("submit", async e => {
  e.preventDefault();
  const bid = $("input[name=bk]:checked").value;
  $("#unlock-error").hidden = true;
  $("#unlock-btn").disabled = true;
  setProgress(t("checking"));
  let polling = true;
  (async () => {
    while (polling) {
      await new Promise(r => setTimeout(r, 700));
      if (!polling) break;
      try {
        const st = await api("/api/state");
        const b = st.backups.find(x => x.id === bid);
        if (polling && b?.progress) setProgress(progressText(b.progress));
      } catch { /* ignore */ }
    }
  })();
  try {
    await api("/api/unlock", {}, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ backup: bid, password: $("#pw").value, remember: $("#remember").checked }),
    });
    polling = false;
    $("#pw").value = "";
    await enterApp(bid);
  } catch (err) {
    polling = false;
    setProgress("");
    $("#unlock-error").textContent = err.message;
    $("#unlock-error").hidden = false;
    $("#pw").select();
  } finally {
    $("#unlock-btn").disabled = false;
  }
});

// ---------------------------------------------------------------- app
async function enterApp(bid) {
  S.backup = bid;
  S.accounts = await api("/api/accounts", { b: bid });
  $("#unlock").hidden = true;
  $("#app").hidden = false;
  if (!S.accounts.length) {
    $("#empty h2").textContent = t("noWhatsapp");
    return;
  }
  const sel = $("#account");
  sel.innerHTML = "";
  S.accounts.forEach((a, i) => {
    const sameApp = S.accounts.filter(x => x.app === a.app).length > 1;
    const label = `${a.app}${sameApp ? " · " + t("accountN", S.accounts.filter(x => x.app === a.app).indexOf(a) + 1) : ""} (${t("nChats", a.chats)})`;
    sel.append(h("option", { value: a.key }, esc(label)));
  });
  sel.onchange = () => loadAccount(sel.value);
  const want = new URLSearchParams(location.hash.slice(1));
  const acct = S.accounts.find(x => x.key === want.get("a")) || S.accounts[0];
  sel.value = acct.key;
  await loadAccount(acct.key);
  const c = S.chats.find(x => String(x.id) === want.get("c"));
  if (c) openChat(c);
}

async function loadAccount(key) {
  S.account = key;
  S.chat = null;
  history.replaceState(null, "", `#a=${encodeURIComponent(key)}`);
  $("#conv").hidden = true;
  $("#empty").hidden = false;
  const a = S.accounts.find(x => x.key === key);
  const span = a.first && a.last ? t("span", fmtDate(a.first), fmtDate(a.last)) : "";
  $("#empty-stats").textContent = t("stats", fmtNum(a.chats), fmtNum(a.messages)) + span;
  $("#chat-list").innerHTML = `<div class="loader">${t("loadingChats")}</div>`;
  S.chats = await api("/api/chats", { b: S.backup, a: key });
  renderChats();
}

function chatRow(c) {
  const row = h("button", { class: "chat" + (S.chat?.id === c.id ? " active" : ""), role: "listitem", "data-id": c.id });
  row.append(avatar(c));
  const body = h("div", { class: "body" });
  body.innerHTML = `<div class="row"><span class="name">${esc(c.name)}</span><span class="when">${fmtListDate(c.last)}</span></div>
    <div class="row"><span class="preview">${c.lastMe ? t("you") + ": " : ""}${esc(previewText(c))}</span><span class="count">${fmtNum(c.count)}</span></div>`;
  row.append(body);
  row.onclick = () => openChat(c);
  return row;
}

let searchTimer = null, searchSeq = 0;
function renderChats() {
  const q = $("#filter").value.trim().toLowerCase();
  const list = $("#chat-list");
  list.innerHTML = "";
  const f = S.filter;
  const shown = S.chats.filter(c =>
    (f === "all" ? !c.archived || q : f === "archived" ? c.archived : c.kind === f) &&
    (!q || c.name.toLowerCase().includes(q) || c.jid.includes(q)));
  if (q) list.append(h("div", { class: "section-label" }, t("chatsLabel")));
  const frag = document.createDocumentFragment();
  shown.forEach(c => frag.append(chatRow(c)));
  list.append(frag);
  if (!shown.length) list.append(h("div", { class: "loader" }, q ? t("noChatName") : t("noChats")));
  if (f === "all" && !q && S.chats.some(c => c.archived)) {
    const n = S.chats.filter(c => c.archived).length;
    const b = h("button", { class: "chat" }, `<div class="body"><span class="muted">📦 ${t("nArchived", n)}</span></div>`);
    b.onclick = () => setFilter("archived");
    list.prepend(b);
  }
  clearTimeout(searchTimer);
  if (q.length >= 2) {
    const seq = ++searchSeq;
    const holder = h("div");
    holder.innerHTML = `<div class="section-label">${t("messagesLabel")}</div><div class="loader">${t("searching")}</div>`;
    list.append(holder);
    searchTimer = setTimeout(async () => {
      const hits = await api("/api/search", { b: S.backup, a: S.account, q: $("#filter").value.trim() }).catch(() => []);
      if (seq !== searchSeq) return;
      holder.lastElementChild.remove();
      if (!hits.length) holder.append(h("div", { class: "loader" }, t("noMessages")));
      hits.forEach(m => holder.append(hitRow(m, $("#filter").value.trim(), true)));
      if (hits.length === 200) holder.append(h("div", { class: "loader" }, t("newest200")));
    }, 280);
  }
}

function hitRow(m, q, showChat) {
  const c = S.chats.find(x => x.id === m.chat) || { id: m.chat, name: "?", jid: "", kind: "person" };
  const row = h("button", { class: "chat hit" });
  if (showChat) row.append(avatar(c));
  const who = m.me ? t("you") : m.sender || (showChat ? "" : c.name);
  const text = m.text || m.media?.title || "";
  const body = h("div", { class: "body" });
  body.innerHTML = `<div class="row"><span class="name">${esc(showChat ? c.name : who || c.name)}</span><span class="when">${m.t ? fmtDate(m.t) : ""}</span></div>
    <div class="row"><span class="preview">${showChat && who ? esc(who) + ": " : ""}${richText(text.slice(0, 300), q)}</span></div>`;
  row.append(body);
  row.onclick = () => openChat(c, m.id);
  return row;
}

function setFilter(f) {
  S.filter = f;
  document.querySelectorAll(".tab").forEach(tab => tab.classList.toggle("active", tab.dataset.f === f));
  renderChats();
}
document.querySelectorAll(".tab").forEach(tab => tab.onclick = () => setFilter(tab.dataset.f));
$("#filter").addEventListener("input", renderChats);

// ---------------------------------------------------------------- conversation
async function openChat(c, around) {
  S.chat = c;
  S.pin = false;
  history.replaceState(null, "", `#a=${encodeURIComponent(S.account)}&c=${c.id}`);
  document.querySelectorAll(".chat.active").forEach(x => x.classList.remove("active"));
  document.querySelector(`.chat[data-id="${c.id}"]`)?.classList.add("active");
  $("#app").classList.add("in-chat");
  $("#empty").hidden = true;
  $("#conv").hidden = false;
  $("#conv-search").hidden = true;
  $("#conv-name").textContent = c.name;
  const kindLabel = { group: t("group"), channel: t("channel"), broadcast: t("broadcast"), person: c.jid.endsWith("@s.whatsapp.net") ? "+" + c.jid.split("@")[0] : "" }[c.kind];
  $("#conv-sub").textContent = [kindLabel, t("nMessages", fmtNum(c.count))].filter(Boolean).join(" · ");
  $("#conv-avatar").replaceWith(Object.assign(avatar(c), { id: "conv-avatar" }));
  const box = $("#messages");
  box.innerHTML = `<div class="loader">${t("loading")}</div>`;
  S.msgs = [];
  const r = await api("/api/messages", { b: S.backup, a: S.account, chat: c.id, around, n: around ? 120 : 80 });
  if (S.chat !== c) return;
  S.group = r.group;
  S.msgs = r.messages;
  S.moreOlder = r.moreOlder;
  S.moreNewer = !!r.moreNewer;
  box.innerHTML = "";
  box.append(renderBatch(S.msgs, null));
  if (around) {
    const el = box.querySelector(`[data-mid="${around}"]`);
    if (el) {
      el.scrollIntoView({ block: "center" });
      el.classList.add("flash");
    }
  } else {
    box.scrollTop = box.scrollHeight;
    S.pin = true;     // stay at the bottom while photos above load and grow
  }
  updateToBottom();
}

// media finishing loading changes heights; keep the view where the reader expects it
$("#messages").addEventListener("load", () => {
  if (S.pin) { const box = $("#messages"); box.scrollTop = box.scrollHeight; }
}, true);
$("#messages").addEventListener("loadedmetadata", () => {
  if (S.pin) { const box = $("#messages"); box.scrollTop = box.scrollHeight; }
}, true);

function isFirst(m, prev) {
  if (!prev) return true;
  if (prev.type === "system" || m.type === "system") return true;
  if (prev.me !== m.me || (prev.senderJid || "") !== (m.senderJid || "")) return true;
  if (dayKey(prev.t) !== dayKey(m.t)) return true;
  return (m.t || 0) - (prev.t || 0) > 600;
}

function renderBatch(list, prev) {
  const frag = document.createDocumentFragment();
  for (const m of list) {
    if (m.type === "album") continue;   // just a header WhatsApp puts before grouped photos
    if (!prev || dayKey(prev.t) !== dayKey(m.t)) {
      if (m.t) frag.append(h("div", { class: "day", "data-day": dayKey(m.t) }, `<span>${fmtDay(m.t)}</span>`));
    }
    frag.append(renderMsg(m, isFirst(m, prev)));
    prev = m;
  }
  return frag;
}

function mediaUrl(m, thumb) {
  return `/media/${m.id}?${qs(thumb ? { thumb: 1 } : {})}`;
}

function missing(label, m) {
  const d = h("div", { class: "media missing" });
  if (m.media?.thumb) {
    const img = new Image();
    img.src = mediaUrl(m, true);
    img.onload = () => { d.className = "media thumbonly"; d.textContent = ""; d.append(img); d.title = label; };
    img.onerror = () => {};
  }
  d.textContent = label;
  return d;
}

function renderMedia(m, bubble) {
  const md = m.media || {};
  const kind = m.type;
  if (kind === "image" || (kind === "link" && false)) {
    if (!md.has) return missing(t("photoMissing"), m);
    const a = h("div", { class: "media" });
    const img = new Image();
    img.loading = "lazy";
    img.alt = md.title || t("photo");
    img.src = mediaUrl(m);
    img.onerror = () => a.replaceWith(missing(t("photoMissing"), m));
    img.onclick = () => lightbox("img", mediaUrl(m), md.title);
    a.append(img);
    return a;
  }
  if (kind === "video" || kind === "gif") {
    if (!md.has) return missing(kind === "gif" ? t("gifMissing") : t("videoMissing"), m);
    const a = h("div", { class: "media" });
    const v = h("video", { controls: "", preload: "none", playsinline: "", src: mediaUrl(m),
      poster: md.thumb ? mediaUrl(m, true) : null });
    if (kind === "gif") { v.loop = true; v.muted = true; v.removeAttribute("controls"); v.onclick = () => v.paused ? v.play() : v.pause(); v.preload = "auto"; v.autoplay = true; }
    v.onerror = () => a.replaceWith(missing(t("videoMissing"), m));
    a.append(v);
    return a;
  }
  if (kind === "audio") {
    if (!md.has) return h("div", { class: "muted" }, t("audioMissing"));
    const wrap = h("div");
    const au = h("audio", { controls: "", preload: "none", src: mediaUrl(m) });
    au.onerror = () => wrap.replaceChildren(h("div", { class: "muted" }, t("audioBroken")));
    wrap.append(au);
    if (md.dur) wrap.append(h("div", { class: "muted small" }, `🎤 ${fmtDur(md.dur)}`));
    return wrap;
  }
  if (kind === "sticker") {
    bubble.classList.add("bare");
    const a = h("div", { class: "media sticker" });
    if (!md.has) return h("div", { class: "muted" }, t("sticker"));
    const img = new Image();
    img.loading = "lazy";
    img.alt = "Sticker";
    img.src = mediaUrl(m);
    img.onerror = () => a.replaceWith(h("div", { class: "muted" }, t("sticker")));
    a.append(img);
    return a;
  }
  if (kind === "document") {
    const name = md.title || md.name || t("document");
    const ext = (md.name || name).split(".").pop().slice(0, 4);
    const el = h(md.has ? "a" : "div", { class: "doc", href: md.has ? mediaUrl(m) : null, target: md.has ? "_blank" : null, rel: "noopener" });
    el.innerHTML = `<span class="ext">${esc(ext)}</span><span style="min-width:0"><div class="dn">${esc(name)}</div>
      <div class="muted small">${md.has ? fmtSize(md.size) || t("openDoc") : t("notInBackup")}</div></span>`;
    return el;
  }
  if (kind === "location") {
    const lat = md.lat, lon = md.lon;
    const el = h("a", { class: "loc", href: `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=16/${lat}/${lon}`, target: "_blank", rel: "noopener noreferrer" });
    el.innerHTML = `📍 <b>${esc(md.title || t("location"))}</b><div class="muted small">${(+lat).toFixed(5)}, ${(+lon).toFixed(5)} · ${t("openMap")}</div>`;
    return el;
  }
  if (kind === "contact") {
    const name = md.vname || (md.vcard || "").match(/FN:(.*)/)?.[1] || t("contact");
    const tel = (md.vcard || "").match(/TEL[^:]*:(.*)/)?.[1] || "";
    const el = h("div", { class: "vcard" });
    el.append(avatar({ name, jid: "", kind: "person" }));
    el.append(h("div", {}, `<b>${esc(name)}</b><div class="muted small">${esc(tel)}</div>`));
    return el;
  }
  return null;
}

const EPHEMERAL = { 86400: "h24", 604800: "d7", 7776000: "d90" };

function renderMsg(m, first) {
  if (m.type === "system") {
    return h("div", { class: "sys", "data-mid": m.id }, `<span>${esc(m.text || t("groupEvent"))}</span>`);
  }
  if (m.type === "ephemeral") {
    const dur = m.seconds ? (EPHEMERAL[m.seconds] ? t(EPHEMERAL[m.seconds]) : t("nDays", Math.round(m.seconds / 86400))) : "";
    const txt = m.seconds
      ? (m.me ? t("ephOnYou", dur) : m.sender ? t("ephOnThem", m.sender, dur) : t("ephOn", dur))
      : (m.me ? t("ephOffYou") : m.sender ? t("ephOffThem", m.sender) : t("ephOff"));
    return h("div", { class: "sys", "data-mid": m.id }, `<span>⏱️ ${esc(txt)}</span>`);
  }
  if (m.type === "other" && !m.text && !m.media?.has) {
    return h("div", { class: "sys faint", "data-mid": m.id, title: t("unknownType") },
      `<span>${m.t ? fmtTime(m.t) + " · " : ""}${t("eventType", m.rawType)}</span>`);
  }
  const row = h("div", { class: `msg${m.me ? " me" : ""}${first ? " first" : ""}`, "data-mid": m.id });
  const b = h("div", { class: "bubble" });
  if (first && S.group && !m.me && m.sender) {
    b.append(h("div", { class: "sender", style: `--sc:${senderColor(m.senderJid || m.sender)}` }, esc(m.sender)));
  }
  if (m.type === "call") {
    b.classList.add("call");
    b.append(h("span", {}, `<span class="call-ic">📞</span> ${m.me ? t("callOut") : t("callIn")}`));
    b.append(h("span", { class: "meta" }, m.t ? fmtTime(m.t) : ""));
    row.append(b);
    return row;
  }
  const media = renderMedia(m, b);
  if (media) b.append(media);
  if (m.viewOnce) b.append(h("div", { class: "badge" }, t("viewOnce")));
  if (m.round && media) { media.classList.add("round"); b.classList.add("bare"); }
  let text = m.text;
  if (["image", "video", "gif", "document"].includes(m.type)) text = m.text || (m.type !== "document" ? m.media?.title : "") || "";
  if (m.type === "deleted") {
    b.append(h("span", { class: "deleted" }, t("deleted")));
  } else if (m.type === "poll") {
    b.append(h("div", {}, `📊 <b>${t("poll")}</b>${text ? "<br>" + richText(text) : ""}`));
    text = "";
  } else if (m.type === "other" && !text && !media) {
    b.append(h("span", { class: "deleted" }, t("unsupported", m.rawType)));
  }
  if (text && m.type !== "poll") b.append(h("span", { class: "text" }, richText(text)));
  b.append(h("span", { class: "meta" }, `${m.starred ? '<span class="star">★</span>' : ""}${m.t ? fmtTime(m.t) : ""}`));
  row.append(b);
  return row;
}

// infinite scroll in both directions
async function loadOlder() {
  if (S.loading || !S.moreOlder || !S.msgs.length) return;
  S.loading = true;
  const c = S.chat, box = $("#messages");
  const loader = h("div", { class: "loader" }, t("loadingOlder"));
  box.prepend(loader);
  try {
    const r = await api("/api/messages", { b: S.backup, a: S.account, chat: c.id, before: S.msgs[0].id, n: 120 });
    if (S.chat !== c) return;
    loader.remove();
    const oldH = box.scrollHeight, oldTop = box.scrollTop;
    const oldFirst = S.msgs[0];
    const firstDay = box.querySelector(".day");
    const firstMsgEl = box.querySelector(`[data-mid="${oldFirst.id}"]`);
    if (r.messages.length) {
      const last = r.messages[r.messages.length - 1];
      if (firstDay && dayKey(last.t) === dayKey(oldFirst.t)) firstDay.remove();
      if (firstMsgEl && !isFirst(oldFirst, last)) {
        firstMsgEl.classList.remove("first");
        firstMsgEl.querySelector(".sender")?.remove();
      }
      box.prepend(renderBatch(r.messages, null));
    }
    S.msgs = r.messages.concat(S.msgs);
    S.moreOlder = r.moreOlder;
    box.scrollTop = oldTop + (box.scrollHeight - oldH);
  } finally {
    loader.remove();
    S.loading = false;
  }
}

async function loadNewer() {
  if (S.loading || !S.moreNewer || !S.msgs.length) return;
  S.loading = true;
  const c = S.chat, box = $("#messages");
  try {
    const r = await api("/api/messages", { b: S.backup, a: S.account, chat: c.id, after: S.msgs[S.msgs.length - 1].id, n: 120 });
    if (S.chat !== c) return;
    box.append(renderBatch(r.messages, S.msgs[S.msgs.length - 1]));
    S.msgs = S.msgs.concat(r.messages);
    S.moreNewer = r.moreNewer;
  } finally {
    S.loading = false;
  }
}

function updateToBottom() {
  const box = $("#messages");
  $("#to-bottom").hidden = !S.moreNewer && box.scrollHeight - box.scrollTop - box.clientHeight < 400;
}

$("#messages").addEventListener("wheel", () => { S.pin = false; }, { passive: true });
$("#messages").addEventListener("touchmove", () => { S.pin = false; }, { passive: true });
$("#messages").addEventListener("keydown", () => { S.pin = false; });
$("#messages").addEventListener("scroll", () => {
  const box = $("#messages");
  if (box.scrollTop < 600) loadOlder();
  if (box.scrollHeight - box.scrollTop - box.clientHeight < 600) loadNewer();
  updateToBottom();
}, { passive: true });

$("#to-bottom").onclick = () => {
  if (S.moreNewer) return openChat(S.chat);
  const box = $("#messages");
  box.scrollTo({ top: box.scrollHeight, behavior: "smooth" });
};

$("#back").onclick = () => $("#app").classList.remove("in-chat");

// search inside the open chat
$("#conv-search-btn").onclick = () => {
  const p = $("#conv-search");
  p.hidden = !p.hidden;
  if (!p.hidden) { $("#conv-q").value = ""; $("#conv-results").innerHTML = ""; $("#conv-q").focus(); }
};
let convTimer = null;
$("#conv-q").addEventListener("input", () => {
  clearTimeout(convTimer);
  const q = $("#conv-q").value.trim();
  const out = $("#conv-results");
  if (q.length < 2) { out.innerHTML = ""; return; }
  convTimer = setTimeout(async () => {
    const hits = await api("/api/search", { b: S.backup, a: S.account, q, chat: S.chat.id }).catch(() => []);
    out.innerHTML = "";
    if (!hits.length) out.append(h("div", { class: "loader" }, t("noResults")));
    hits.forEach(m => {
      const row = hitRow(m, q, false);
      row.onclick = () => openChat(S.chat, m.id);
      out.append(row);
    });
  }, 250);
});

// ---------------------------------------------------------------- lightbox & info
function lightbox(kind, src, caption) {
  const lb = $("#lightbox");
  const body = $(".lb-body", lb);
  body.innerHTML = "";
  const el = kind === "img" ? Object.assign(new Image(), { src }) : h("video", { src, controls: "", autoplay: "" });
  body.append(el);
  $(".lb-caption", lb).innerHTML = caption ? richText(caption) : "";
  lb.hidden = false;
}
$("#lightbox").onclick = e => { if (e.target.tagName !== "VIDEO") $("#lightbox").hidden = true; };
document.addEventListener("keydown", e => {
  if (e.key === "Escape") {
    if (!$("#lightbox").hidden) $("#lightbox").hidden = true;
    else if (!$("#conv-search").hidden) $("#conv-search").hidden = true;
  }
});

$("#lock-info").onclick = () => {
  const b = S.backups.find(x => x.id === S.backup);
  const a = S.accounts.find(x => x.key === S.account);
  const when = b?.date ? new Date(b.date).toLocaleString(LOCALE, { dateStyle: "medium", timeStyle: "short" }) : "";
  $("#info-body").innerHTML = `<dl>
    <dt>${t("device")}</dt><dd>${esc(b?.device)}</dd>
    <dt>${t("backup")}</dt><dd>${esc(when)} · iOS ${esc(b?.ios)}</dd>
    <dt>${t("account")}</dt><dd>${esc(a?.app)} (${esc(a?.key)})</dd>
    <dt>${t("chats")}</dt><dd>${fmtNum(a?.chats)}</dd>
    <dt>${t("messagesLabel")}</dt><dd>${fmtNum(a?.messages)}</dd>
    <dt>${t("period")}</dt><dd>${a?.first ? fmtDate(a.first) : "–"} – ${a?.last ? fmtDate(a.last) : "–"}</dd>
  </dl><p class="muted small">${esc(t("privacy"))}</p>`;
  $("#info-dialog").showModal();
};

applyStatic();
boot().catch(err => {
  document.body.innerHTML = `<p style="padding:24px">${t("errorPrefix")}: ${esc(err.message)}</p>`;
});
