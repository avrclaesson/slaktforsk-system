/* Släktträdet: läser data.json (byggd av scripts/bygg.py) och ritar med family-chart. */
(async function () {
  const svar = await fetch("data.json");
  const D = await svar.json();
  const BY = Object.fromEntries(D.personer.map(p => [p.id, p]));
  const panel = document.getElementById("info");
  const panelInnehall = document.getElementById("info-innehall");
  const val = document.getElementById("centrera");
  let senasteKort = null;
  const kallval = document.getElementById("kallval");
  const kallruta = document.getElementById("kallruta");
  const harKalla = p => !kallval.value || (p.kallor || []).includes(kallval.value);

  const vagruta = document.getElementById("vagruta");
  let vagmal = null; // anan vars vägar är markerade i trädet
  const paVag = p => !vagmal || vagmal.vagar.some(v => v.includes(p.id));
  const nedtonad = p => !harKalla(p) || !paVag(p);

  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // namn_html är redan säker HTML från bygg.py, med tilltalsnamnet i fetstil.
  const klass = s => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/\s+/g, "-");

  const data = D.personer.map(p => ({
    id: p.id,
    data: { gender: p.kon, p },
    rels: { parents: p.foraldrar, spouses: p.partner, children: p.barn },
  }));

  function kortHtml(d) {
    const p = d.data.data.p;
    const info = [p.ar, p.ort].filter(Boolean).join(" · ");
    return `<div class="card-inner kort ${klass(p.gren)} ${p.platshallare ? "platshallare" : ""} ${p.stamfader ? "stamfader" : ""} ${nedtonad(p) ? "utanfor" : ""} ${vagmal === p ? "vagmal" : ""}" data-pid="${esc(p.id)}">
      <span class="k-konf ${klass(p.konfidens)}" title="${esc(p.konfidens)}"></span>
      <div class="k-rel">${esc(p.relation)}</div>
      <div class="k-namn">${p.namn_html}</div>
      ${info ? `<div class="k-info">${esc(info)}</div>` : ""}
      ${p.stamfader ? `<div class="k-stam">★ ${esc(p.stamfader)}</div>` : ""}
      ${p.vagar.length ? `<span class="mark vagar">${p.vagar.length} vägar</span>` : ""}
    </div>`;
  }

  function visaInfo(id, fokus = true) {
    const p = BY[id];
    if (!p) return;
    const namnLank = x => BY[x] && !BY[x].platshallare
      ? `<a href="#" data-person="${esc(x)}">${BY[x].namn_html}</a>` : esc(BY[x] ? BY[x].namn : x);
    const vigsel = (p.vigsel || []).map(v => [v.datum, v.med ? "med " + (BY[v.med] ? BY[v.med].namn : v.med) : ""]
      .filter(Boolean).join(" ")).join("; ");
    const rader = [["Tilltal", p.tilltal], ["Född som", p.fodd_namn], ["Född", p.fodd], ["Vigsel", vigsel],
                   ["Död", p.dod], ["Begravd", p.begravd], ["Ort", p.ort], ["Status", p.konfidens]]
      .filter(([, v]) => v)
      .map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join("");
    const liv = (p.liv || []).map(h =>
      `<li><span class="liv-ar">${esc(h.ar || "–")}</span> <span class="liv-typ">${esc(h.typ)}:</span> ${esc(h.text)}` +
      `${h.konfidens && h.konfidens !== "bekräftad" ? ` <span class="dov">(${esc(h.konfidens)})</span>` : ""}</li>`).join("");
    const fam = [["Föräldrar", p.foraldrar], ["Partner", p.partner], ["Barn", p.barn]]
      .filter(([, v]) => v && v.length)
      .map(([k, v]) => `<dt>${k}</dt><dd>${v.map(namnLank).join(", ")}</dd>`).join("");
    const fr = (p.fragor || []).map(f => `<li><a href="fragor.html#${esc(f.id)}">${esc(f.fraga)}</a></li>`).join("");
    panelInnehall.innerHTML = `
      <div class="etikett"><span class="gren ${klass(p.gren)}"></span>${esc(p.relation)}</div>
      <h2 id="info-rubrik" tabindex="-1">${p.namn_html}</h2>
      ${p.stamfader ? `<p><span class="mark stamfader">★ ${esc(p.stamfader)}</span></p>` : ""}
      ${p.vagar.length ? `<p class="etikett">Ana på ${p.vagar.length} vägar</p>
        <ol class="vagar">${p.vagar.map(v => `<li>${v.map(namnLank).join(" → ")}</li>`).join("")}</ol>
        <p><button type="button" class="knapp" id="visa-vagar">Visa vägarna i trädet</button></p>` : ""}
      ${rader ? `<dl>${rader}</dl>` : ""}
      ${p.sammanfattning ? `<p>${esc(p.sammanfattning)}</p>` : ""}
      ${liv ? `<p class="etikett">Livshistoria</p><ul class="liv">${liv}</ul>` : ""}
      ${fam ? `<p class="etikett">Familj</p><dl>${fam}</dl>` : ""}
      ${fr ? `<p class="etikett">Öppna frågor</p><ul>${fr}</ul>` : ""}
      ${p.sida ? `<p><a href="${esc(p.sida)}">Hela profilen, med källor →</a></p>` : ""}`;
    panelInnehall.querySelectorAll("a[data-person]").forEach(a => a.addEventListener("click", e => {
      e.preventDefault();
      const x = a.dataset.person;
      val.value = x;
      chart.updateMainId(x);
      chart.updateTree({});
      visaInfo(x);
    }));
    const knapp = document.getElementById("visa-vagar");
    if (knapp) knapp.onclick = () => visaVagar(p);
    panel.hidden = false;
    if (fokus) document.getElementById("info-rubrik").focus();
  }

  function stang() {
    panel.hidden = true;
    if (senasteKort) senasteKort.focus?.();
  }
  panel.querySelector(".stang").addEventListener("click", stang);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !panel.hidden) stang(); });

  const chart = f3.createChart("#FamilyChart", data)
    .setTransitionTime(600)
    .setCardXSpacing(270)
    .setCardYSpacing(110)
    .setOrientationHorizontal()
    .setSingleParentEmptyCard(false);

  const kort = chart.setCardHtml()
    .setCardInnerHtmlCreator(kortHtml)
    .setMiniTree(true)
    .setOnHoverPathToMain()
    .setOnCardClick(function (e, d) {
      senasteKort = e.currentTarget;
      kort.onCardClickDefault(e, d);
      val.value = d.data.id;
      visaInfo(d.data.id);
    });

  chart.updateMainId(D.start);
  chart.updateTree({ initial: true });

  // Vägarna till en ana som kommer in från flera håll: trädet centreras där linjerna möts och övriga kort tonas ned.
  function tona() {
    document.querySelectorAll("#FamilyChart .kort[data-pid]").forEach(e => {
      const p = BY[e.dataset.pid];
      e.classList.toggle("utanfor", nedtonad(p));
      e.classList.toggle("vagmal", vagmal === p);
    });
  }
  function visaVagar(p) {
    vagmal = p;
    const mote = p.vagar[0].at(-1);
    panel.hidden = true;
    val.value = mote;
    chart.updateMainId(mote);
    chart.updateTree({}); // hela trädet, så att båda vägarna syns även på små skärmar
    tona();
    vagruta.innerHTML = `<p><strong>${p.vagar.length} vägar till ${p.namn_html}</strong><br>
      Linjerna möts hos ${BY[mote].namn_html}. Övriga kort är nedtonade.</p>
      <ol class="vagar">${p.vagar.map(v => `<li>${v.map(x => esc(BY[x].namn)).join(" → ")}</li>`).join("")}</ol>
      <p><button type="button" class="knapp">Visa alla kort igen</button></p>`;
    vagruta.querySelector("button").onclick = () => {
      vagmal = null;
      vagruta.hidden = true;
      tona();
      val.focus();
    };
    vagruta.hidden = false;
    vagruta.scrollIntoView({ block: "start" });
  }

  // Stamfäder först i listan, så att man kan hoppa direkt till dem.
  const stam = D.personer.filter(p => p.stamfader).sort((a, b) => a.sortering - b.sortering);
  if (stam.length) {
    const g = document.createElement("optgroup");
    g.label = "Stamfäder";
    for (const p of stam) g.append(new Option(`★ ${p.stamfader.split(": ").slice(1).join(": ")} – ${p.namn}`, p.id));
    val.append(g);
  }
  const flera = D.personer.filter(p => p.delar).sort((a, b) => a.sortering - b.sortering);
  if (flera.length) {
    const g = document.createElement("optgroup");
    g.label = "Anor från flera håll";
    for (const p of flera) g.append(new Option(`${p.namn} – ${p.vagar.length} vägar`, p.id));
    val.append(g);
  }
  for (const p of [...D.personer].sort((a, b) => a.sortering - b.sortering)) {
    const o = document.createElement("option");
    o.value = p.id;
    o.textContent = `${p.namn} – ${p.relation}`;
    val.append(o);
  }
  val.value = D.start;
  val.addEventListener("change", () => {
    chart.updateMainId(val.value);
    chart.updateTree({});
    visaInfo(val.value, false);
  });

  // Källfilter: kort som inte bygger på den valda källan tonas ner. Trädet hålls helt, så att man ser var källan hör hemma.
  for (const k of D.kallor || []) {
    const o = document.createElement("option");
    o.value = k.id;
    o.textContent = `${k.kort} (${k.antal})`;
    kallval.append(o);
  }
  function visaKalla() {
    tona();
    const k = (D.kallor || []).find(x => x.id === kallval.value);
    kallruta.hidden = !k;
    if (!k) { kallruta.innerHTML = ""; return; }
    const folk = D.personer.filter(p => p.kallor.includes(k.id)).sort((a, b) => a.sortering - b.sortering);
    kallruta.innerHTML = `<p><strong>${esc(k.titel)}</strong> <span class="dov">${esc(k.typ)}</span><br>
      ${k.antal === 1 ? "1 person" : k.antal + " personer"} · ${k.url ? `<a href="${esc(k.url)}" rel="noopener">Öppna källan</a> · ` : ""}<a href="kallor.html#${esc(k.id)}">Detaljer</a></p>
      <details><summary>Visa personerna</summary><ul class="k-lista">${folk.map(p =>
        `<li><button type="button" data-person="${esc(p.id)}">${p.namn_html}${p.ar ? `<span>${esc(p.ar)}</span>` : ""}</button></li>`).join("")}</ul></details>`;
  }
  kallruta.addEventListener("click", e => {
    const x = e.target.closest("button[data-person]")?.dataset.person;
    if (!x) return;
    val.value = x;
    chart.updateMainId(x);
    chart.updateTree({});
    visaInfo(x);
    document.querySelector(".trad-yta").scrollIntoView({ block: "nearest" });
  });
  // Hoppa till den yngsta personen från källan, så att dess gren syns; tillbaka till start när filtret rensas.
  function valjKalla() {
    const folk = D.personer.filter(p => kallval.value && p.kallor.includes(kallval.value));
    const mal = folk.length ? folk.reduce((a, b) => (b.sortering % 1000 < a.sortering % 1000 ? b : a)).id : D.start;
    panel.hidden = true;
    val.value = mal;
    chart.updateMainId(mal);
    // På smala skärmar blir hela trädet oläsligt litet: zooma in på personen i stället.
    chart.updateTree(folk.length && innerWidth < 640 ? { tree_position: "main_to_middle", scale: .7 } : {});
    visaKalla();
  }
  kallval.addEventListener("change", valjKalla);
  const franLank = () => {
    const id = decodeURIComponent((location.hash.match(/^#kalla=(.+)$/) || [])[1] || "");
    if (id && [...kallval.options].some(o => o.value === id)) { kallval.value = id; valjKalla(); }
  };
  window.addEventListener("hashchange", franLank);
  franLank();
})();
