/* Släktträdet: läser data.json (byggd av scripts/bygg.py) och ritar med family-chart. */
(async function () {
  const svar = await fetch("data.json");
  const D = await svar.json();
  const BY = Object.fromEntries(D.personer.map(p => [p.id, p]));
  const panel = document.getElementById("info");
  const panelInnehall = document.getElementById("info-innehall");
  const val = document.getElementById("centrera");
  let senasteKort = null;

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
    return `<div class="card-inner kort ${klass(p.gren)} ${p.platshallare ? "platshallare" : ""}">
      <span class="k-konf ${klass(p.konfidens)}" title="${esc(p.konfidens)}"></span>
      <div class="k-rel">${esc(p.relation)}</div>
      <div class="k-namn">${p.namn_html}</div>
      ${info ? `<div class="k-info">${esc(info)}</div>` : ""}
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
})();
