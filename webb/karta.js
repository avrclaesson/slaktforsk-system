/* Kartan: läser karta.json (byggd av scripts/bygg.py) och assets/karta-geo.json, ritar SVG med d3-zoom. */
(async function () {
  const [K, G] = await Promise.all(["karta.json", "assets/karta-geo.json"].map(u => fetch(u).then(r => r.json())));
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const PL = Object.fromEntries(K.platser.map(p => [p.id, p])), PE = K.personer;
  const farg = g => `var(--${["stam", "farfar", "farmor", "morfar", "mormor"].includes(g) ? g : "stam"})`;
  const antal = (n, en, fler) => `${n} ${n === 1 ? en : fler}`;

  // Mercator i en 1000 enheter bred värld
  const px = lon => (lon + 180) / 360 * 1000;
  const py = lat => 500 - Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360)) * 1000 / (2 * Math.PI);
  const bana = (r, slut) => "M" + r.map(([a, b]) => px(a).toFixed(3) + "," + py(b).toFixed(3)).join("L") + slut;
  const ytor = l => l.map(p => p.map(r => bana(r, "Z")).join("")).join("");
  for (const p of K.platser) { p.x = px(p.lon); p.y = py(p.lat); }

  const svg = d3.select("#karta");
  const varld = svg.append("g").attr("class", "k-varld");
  const lager = (klass, d) => varld.append("path").attr("class", klass).attr("d", d);
  lager("k-land", ytor(G.varld));
  lager("k-land", ytor(G.land));
  lager("k-sjo", ytor(G.sjoar));
  lager("k-alv", G.alvar.map(l => bana(l, "")).join(""));
  lager("k-grans", G.granser.map(l => bana(l, "")).join(""));
  const linjer = svg.append("g"), landnamn = svg.append("g"), resa = svg.append("g"), prickar = svg.append("g"), namn = svg.append("g");
  const LAND = [["Sverige", 62.6, 15.2], ["Finland", 63.3, 26.6], ["Norge", 61.2, 9], ["Ryssland", 64.5, 35], ["USA", 40, -100]];

  // ---------------------------------------------------------------- urval
  const av = new Set();
  let lage = "alla", ar = 0, t = d3.zoomIdentity, W = 0, H = 0, vald = null, fokusTillbaka = null, spelar = false, scen = null, kap = null;
  const ihop = !matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Vilka händelser syns nu? Ett visst år: var och en som levde då, på sin senast kända plats. */
  function synliga() {
    // i ett kapitel visas bara den gren som kapitlet handlar om
    const bara = kap === null ? null : K.kapitel[kap].gren;
    const h = K.handelser.filter(h => !av.has(PE[h.p].gren) && (!bara || PE[h.p].gren === bara));
    if (lage === "alla") return h;
    const per = d3.group(h, x => x.p), ut = [];
    for (const [p, l] of per) {
      const q = PE[p];
      if (q.f == null || q.f > ar || q.d < ar) continue;
      const fore = l.filter(x => x.ar && x.ar <= ar && x.typ !== "Begravd").sort((a, b) => b.ar - a.ar)[0];
      ut.push(fore || l.find(x => x.plats === q.hem));
    }
    return ut;
  }

  /* Slå ihop platser som ligger ovanpå varandra i nuvarande zoom. */
  function grupper(h) {
    const per = [...d3.group(h, x => x.plats)].map(([id, l]) => ({ plats: PL[id], h: l, n: new Set(l.map(x => x.p)).size }));
    per.sort((a, b) => b.n - a.n || a.plats.id.localeCompare(b.plats.id));
    const ut = [];
    for (const p of per) {
      const x = t.applyX(p.plats.x), y = t.applyY(p.plats.y);
      const g = ut.find(g => Math.hypot(g.x - x, g.y - y) < 20);
      if (g) { g.platser.push(p.plats); g.h.push(...p.h); }
      else ut.push({ x, y, id: p.plats.id, platser: [p.plats], h: [...p.h] });
    }
    for (const g of ut) {
      g.p = new Set(g.h.map(x => x.p));
      g.r = Math.min(26, 5 + 2.6 * Math.sqrt(g.p.size));
      g.namn = g.platser[0].namn + (g.platser.length > 1 ? ` +${g.platser.length - 1}` : "");
      g.oskarp = g.platser.every(p => p.precision === "socken" || p.precision === "osäker");
    }
    return ut;
  }

  // ---------------------------------------------------------------- rita
  const tarta = d3.pie().sort(null).value(d => d[1]), bage = d3.arc();
  const ordning = K.grenar.map(g => g.id);

  function rita() {
    const h = synliga(), gr = grupper(h);
    varld.attr("transform", t);

    // platser
    prickar.selectAll("g.k-prick").data(gr, g => g.id).join(
      e => {
        const n = e.append("g").attr("tabindex", 0).attr("role", "button");
        n.append("circle").attr("class", "k-traff");
        n.append("g").attr("class", "k-tarta");
        n.append("circle").attr("class", "k-ring");
        n.append("text");
        return n.on("click", (ev, g) => visa(g, ev.currentTarget))
          .on("keydown", (ev, g) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); visa(g, ev.currentTarget); } });
      })
      .attr("class", g => `k-prick${g.oskarp ? " oskarp" : ""}${vald && g.platser.some(p => vald.has(p.id)) ? " vald" : ""}`)
      .attr("transform", g => `translate(${g.x},${g.y})`)
      .attr("aria-label", g => `${g.platser.map(p => p.namn).join(", ")}: ${antal(g.p.size, "person", "personer")}`)
      .each(function (g) {
        const n = d3.select(this);
        const per = d3.rollups([...g.p], v => v.length, p => PE[p].gren).sort((a, b) => ordning.indexOf(a[0]) - ordning.indexOf(b[0]));
        n.select(".k-traff").attr("r", Math.max(18, g.r));
        n.select(".k-ring").attr("r", g.r);
        n.select(".k-tarta").selectAll("path").data(tarta(per)).join("path")
          .attr("d", d => bage({ ...d, innerRadius: 0, outerRadius: g.r })).style("fill", d => farg(d.data[0]));
        n.select("text").text(g.p.size > 2 ? g.p.size : "");
      });

    // flyttar mellan generationer
    const var_ = {};
    gr.forEach(g => g.platser.forEach(p => { var_[p.id] = g; }));
    const fl = $("k-flyttar").checked ? K.flyttar.filter(f => !av.has(f.gren) && !av.has(PE[f.p].gren) && (kap === null || f.gren === K.kapitel[kap].gren) && var_[f.fran] && var_[f.till]
      && var_[f.fran] !== var_[f.till] && (lage === "alla" || (f.ar <= ar && f.ar > ar - 40))) : [];
    const lin = d3.rollups(fl, v => ({ n: v.length, sakert: v.some(f => f.konf === "bekräftad"), f: v[0] }),
      f => [var_[f.fran].id, var_[f.till].id, f.gren].join("|"));
    linjer.selectAll("path").data(lin, d => d[0]).join("path").attr("class", "k-linje")
      .attr("d", d => {
        const a = var_[d[1].f.fran], b = var_[d[1].f.till], dx = b.x - a.x, dy = b.y - a.y;
        const l = Math.hypot(dx, dy), s = Math.min(l * .18, 60) / l;
        return `M${a.x},${a.y}Q${(a.x + b.x) / 2 + dy * s},${(a.y + b.y) / 2 - dx * s} ${b.x},${b.y}`;
      })
      .style("stroke", d => farg(d[1].f.gren)).attr("stroke-width", d => Math.min(5, 1.4 + d[1].n * .5))
      .attr("stroke-dasharray", d => d[1].sakert ? null : "5 5");

    // ortnamn där de får plats
    const lador = gr.map(g => [g.x - g.r, g.y - g.r, g.x + g.r, g.y + g.r]);
    const krockar = a => lador.some(b => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]);
    const visas = [];
    for (const g of [...gr].sort((a, b) => b.p.size - a.p.size)) {
      const w = g.namn.length * 7 + 4;
      for (const vanster of [false, true]) {
        const x = vanster ? g.x - g.r - 4 - w : g.x + g.r + 4, l = [x, g.y - 8, x + w, g.y + 8];
        if (x < 0 || x + w > W || krockar(l)) continue;
        lador.push(l);
        visas.push({ id: g.id, namn: g.namn, x: vanster ? x + w : x, y: g.y, a: vanster ? "end" : "start" });
        break;
      }
    }
    namn.selectAll("text").data(visas, d => d.id).join("text").attr("class", "k-namnskylt")
      .attr("x", d => d.x).attr("y", d => d.y).attr("dy", ".35em").attr("text-anchor", d => d.a).text(d => d.namn);
    landnamn.selectAll("text").data(LAND).join("text").attr("class", "k-landnamn")
      .attr("x", d => t.applyX(px(d[2]))).attr("y", d => t.applyY(py(d[1]))).text(d => d[0]);

    ritaResa();
    const pers = new Set(h.map(x => x.p)).size, pl = new Set(h.map(x => x.plats)).size;
    $("k-status").textContent = !pers ? "Inga platser i det här urvalet."
      : (lage === "alla" ? "" : `År ${ar}: `) + `${antal(pers, "person", "personer")} på ${antal(pl, "plats", "platser")}.`;
    return h;
  }

  function lista(h) {
    const per = d3.rollups(h, v => new Set(v.map(x => x.p)).size, x => x.plats)
      .sort((a, b) => b[1] - a[1] || PL[a[0]].namn.localeCompare(PL[b[0]].namn, "sv"));
    $("k-lista").innerHTML = per.map(([id, n]) =>
      `<li><button type="button" data-plats="${esc(id)}">${esc(PL[id].namn)} <span>${n}</span></button></li>`).join("");
  }
  const uppdatera = () => { const h = rita(); if (!spelar) lista(h); if (vald) panel([...vald], false); };

  // ---------------------------------------------------------------- panelen
  function panel(ids, fokus) {
    const h = synliga().filter(x => ids.includes(x.plats));
    vald = new Set(ids);
    const plats = ids.map(id => {
      const per = d3.groups(h.filter(x => x.plats === id), x => x.p)
        .sort((a, b) => (PE[a[0]].f ?? 9999) - (PE[b[0]].f ?? 9999));
      if (!per.length) return "";
      return (ids.length > 1 ? `<h3>${esc(PL[id].namn)}</h3>` : "") + `<ul class="k-folk">${per.map(([p, l]) => {
        const q = PE[p];
        return `<li><a href="${esc(q.sida)}"><span class="gren ${esc(q.gren)}"></span>${q.namn_html}</a>
          <span class="dov">${esc([q.rel, q.ar].filter(Boolean).join(" · "))}</span>
          <ul>${l.sort((a, b) => (a.ar ?? 0) - (b.ar ?? 0)).map(x =>
            `<li>${esc(x.typ)}${x.datum ? " " + esc(x.datum) : ""}${x.ort !== PL[id].namn ? `, ${esc(x.ort)}` : ""}${
              x.konf && x.konf !== "bekräftad" ? ` <span class="dov">(${esc(x.konf)})</span>` : ""}</li>`).join("")}</ul></li>`;
      }).join("")}</ul>`;
    }).join("");
    $("info-innehall").innerHTML = `<h2 id="info-rubrik" tabindex="-1">${esc(ids.length > 1 ? `${ids.length} platser` : PL[ids[0]].namn)}</h2>
      ${ids.length > 1 ? `<p><button type="button" class="k-knapp" id="k-narmare">Zooma in här</button></p>` : ""}
      ${ids.length === 1 && PL[ids[0]].precision === "socken" ? `<p class="dov">Socken: punkten visar ungefär var den ligger.</p>` : ""}
      ${ids.length === 1 && PL[ids[0]].anm ? `<p class="dov">${esc(PL[ids[0]].anm)}</p>` : ""}
      ${plats || `<p class="dov">Ingen här i det här urvalet.</p>`}`;
    $("k-narmare")?.addEventListener("click", () => { stang(); passa(ids.map(i => PL[i]), 1e6); });
    $("k-text").hidden = true;
    $("info").hidden = false;
    if (fokus) $("info-rubrik").focus({ preventScroll: true });
  }
  function visa(g, el) { paus(); fokusTillbaka = el; panel(g.platser.map(p => p.id), true); $("info").scrollTop = 0; rita(); }
  function stang() { $("info").hidden = true; $("k-text").hidden = !scen; vald = null; rita(); fokusTillbaka?.focus?.({ preventScroll: true }); }
  $("info").querySelector(".stang").addEventListener("click", stang);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && !$("info").hidden) stang(); });
  $("k-lista").addEventListener("click", e => {
    const b = e.target.closest("button");
    if (!b) return;
    paus();
    visaText(null);
    passa([PL[b.dataset.plats]], Math.max(30, Math.min(t.k, 200)), 600, true);
    fokusTillbaka = b;
    panel([b.dataset.plats], true);
    svg.node().scrollIntoView({ block: "center", behavior: ihop ? "smooth" : "auto" });
  });

  // ---------------------------------------------------------------- zoom
  const zoom = d3.zoom().scaleExtent([.3, 4000]).on("zoom", e => { t = e.transform; rita(); })
    .on("start", e => { if (e.sourceEvent) paus(); });
  svg.call(zoom).on("dblclick.zoom", null);
  const mjukt = ms => ihop ? svg.transition().duration(ms) : svg;
  function passa(pl, max, ms = 600, hogt = false, botten = 0) {
    const [x0, x1] = d3.extent(pl, p => p.x), [y0, y1] = d3.extent(pl, p => p.y);
    const kant = Math.min(60, W / 7), topp = 70, fri = H - Math.max(kant, botten) - topp; // knapparna ligger överst
    const k = Math.min(max, (W - 2 * kant) / Math.max(x1 - x0, 1e-4), fri / Math.max(y1 - y0, 1e-4), 3000);
    // på smal skärm täcker panelen kartans nederdel, så en öppnad plats läggs högt upp
    const mitt = hogt && W < 640 ? H * .25 : topp + fri / 2;
    const m = d3.zoomIdentity.translate(W / 2, mitt).scale(k).translate(-(x0 + x1) / 2, -(y0 + y1) / 2);
    (ms ? mjukt(ms) : svg).call(zoom.transform, m);
  }
  const norden = K.platser.filter(p => p.lon > 3 && p.lon < 33 && p.lat > 54), alltPl = K.platser;
  $("k-in").onclick = () => mjukt(250).call(zoom.scaleBy, 1.8);
  $("k-ut").onclick = () => mjukt(250).call(zoom.scaleBy, 1 / 1.8);
  $("k-hem").onclick = () => passa(alltPl, 60);
  if (norden.length && norden.length < alltPl.length) {
    const b = document.createElement("button");
    b.type = "button"; b.textContent = "Norden"; b.onclick = () => passa(norden, 60);
    $("k-hem").before(b);
  }
  let forsta = true;
  new ResizeObserver(() => {
    const r = svg.node().getBoundingClientRect();
    if (!r.width) return;
    const mitt = W ? t.invert([W / 2, H / 2]) : null;
    W = r.width; H = r.height;
    if (forsta) { forsta = false; passa(norden.length ? norden : alltPl, 60, 0); uppdatera(); }
    else svg.call(zoom.transform, d3.zoomIdentity.translate(W / 2, H / 2).scale(t.k).translate(-mitt[0], -mitt[1]));
  }).observe(svg.node());

  // ---------------------------------------------------------------- filter och tid
  $("k-grenar").innerHTML = K.grenar.map(g => `<label class="k-chip"><input type="checkbox" value="${esc(g.id)}" checked>
    <span><i class="gren ${esc(g.id)}"></i>${esc(g.kort)}</span></label>`).join("");
  $("k-grenar").addEventListener("change", e => { av[e.target.checked ? "delete" : "add"](e.target.value); uppdatera(); });
  $("k-flyttar").addEventListener("change", rita);

  const fodda = Object.values(PE).map(p => p.f).filter(Boolean), arI = new Date().getFullYear();
  const reglage = $("k-ar");
  reglage.min = Math.floor(d3.min([...fodda, ...K.film.map(f => f.ar).filter(Boolean)]) / 10) * 10;
  reglage.max = arI;
  reglage.value = reglage.min;
  function sattLage(l) {
    lage = l;
    document.querySelector(`input[name=lage][value=${l}]`).checked = true;
    $("k-ar-text").textContent = l === "alla" ? "" : ar;
    $("k-ingress").textContent = l === "alla" ? "Var släkten har fötts, bott och begravts."
      : "Alla som levde det året, på sin senast kända plats. Saknas födelseår är det uppskattat från barn och föräldrar.";
  }
  function sattAr(a) { ar = Math.max(+reglage.min, Math.min(arI, a)); reglage.value = ar; sattLage("tid"); uppdatera(); }
  document.querySelectorAll("input[name=lage]").forEach(i => i.addEventListener("change", () => {
    paus(); kap = null; visaText(null);
    if (i.value === "alla") { sattLage("alla"); uppdatera(); } else sattAr(+reglage.value === +reglage.min ? 1900 : +reglage.value);
  }));
  reglage.addEventListener("input", () => {
    paus();
    kap = null;
    sattAr(+reglage.value);
    visaText(K.film.findLast(f => f.typ === "handelse" && f.ar === ar) || null);
    if (scen) pos = K.film.indexOf(scen);
    else if (!K.kapitel.length) pos = K.film.findLastIndex(f => f.ar < ar);
  });

  // ---------------------------------------------------------------- filmen
  /* K.film är en lista scener: färgförklaring, agenda, kapitel, händelser, slutkort och final (se filmscener i bygg.py). Filmen går från scen
     till scen. Mellan två händelser i samma kapitel rullar åren; mellan kapitlen hoppar den. */
  const AR_PER_S = 14;
  // händelser med "kort: true" bildar den korta versionen
  let kortfilm = K.kapitel.length > 0 && K.film.some(f => f.kort);
  let pos = -1; // senast visade scen
  let visaBild = true;
  const med = f => !kortfilm || (f.typ === "handelse" ? f.kort : f.typ !== "farger"); // agendan visar också färgerna
  const synlig = f => !med(f) ? false : f.typ === "handelse" ? !f.personer.length || f.personer.some(p => !av.has(PE[p].gren)) : f.kap === null || !av.has(f.gren);
  const punkt = g => `<i class="gren ${esc(g)}"></i>`;
  const lank = p => `<a href="${esc(p.sida)}">${punkt(p.gren)}${p.namn_html}</a>`;
  const slakt = p => p.gen == null ? "" : p.gen < 5 ? p.rel : `${p.gen} generationer bakåt`;
  const kapitelrader = () => `<ol class="k-agenda">${K.kapitel.map((k, i) => `<li><button type="button" data-i="${k.scen}">
    <b>${i + 1}</b><span>${punkt(k.gren)}${esc(k.titel)}<small>${esc([k.sida, k.fran === k.till ? k.fran : `${k.fran}–${k.till}`].filter(Boolean).join(", "))}</small></span></button></li>`).join("")}</ol>`;
  const farger = () => `<ul class="k-farger">${K.grenar.filter(g => !av.has(g.id)).map(g => `<li>${punkt(g.id)}${esc(g.kort)}</li>`).join("")}</ul>
    <p class="dov">En cirkel med flera färger har personer från flera grenar.</p>`;
  const ledrad = l => `<ol class="k-led">${l.map((p, i) => {
    const hopp = i ? l[i - 1].gen - p.gen - 1 : 0;
    return (hopp > 0 ? `<li class="k-hopp">${antal(hopp, "led", "led")} emellan</li>` : "") + `<li>${lank(p)}</li>`;
  }).join("")}</ol>`;
  const tradrader = r => `<div class="k-mote">${r.map(rad => `<div>${rad.map(p => `<span class="${esc(p.gren)}">${lank({ ...p, namn_html: esc(p.kort) })}</span>`).join("")}</div>`).join("")}</div>`;

  const bildHtml = b => `<figure class="k-bild"><img src="${esc(b.fil)}" alt=""><figcaption>${esc(b.titel)}<small>${esc(b.rad)}</small></figcaption></figure>`;

  function scenHtml(f) {
    const k = f.kap !== null ? K.kapitel[f.kap] : null;
    const rubrik = k ? `Kapitel ${f.kap + 1} av ${K.kapitel.length}` : "";
    return (k ? `<p class="k-kaprad">${punkt(k.gren)}${esc(rubrik)} · ${esc(f.typ === "kapitel" ? k.sida : k.titel)}</p>` : "")
      + (f.typ === "handelse" ? `<p class="k-tar">${esc(f.datum)}</p>` : "") + `<h3>${esc(f.titel)}</h3>${f.text ? `<p>${esc(f.text)}</p>` : ""}${f.bild && visaBild ? bildHtml(f.bild) : ""}`
      + (f.typ === "farger" ? farger() : "") + (f.typ === "agenda" ? kapitelrader() : "") + (f.led ? ledrad(f.led) : "") + (f.trad ? tradrader(f.trad) : "")
      + (f.typ === "handelse" ? `<p class="k-tfot">${f.konf !== "bekräftad" ? `<span class="mark ${f.konf === "osäker" ? "osaker" : "att-verifiera"}">${esc(f.konf)}</span>` : ""}
      ${f.personer.map(p => `<span>${lank(PE[p])} <small>${esc(slakt(PE[p]))}</small></span>`).join("")}</p>` : "");
  }
  function visaText(f) {
    scen = f;
    const n = f ? nasta(K.film.indexOf(f)) : -1; // hämta nästa bild i förväg
    if (n > 0 && K.film[n].bild) new Image().src = K.film[n].bild.fil;
    $("k-text").hidden = !f;
    if (f) { $("k-text").innerHTML = scenHtml(f); $("k-text").scrollTop = 0; }
    $("k-kapitel").querySelectorAll("button").forEach((b, i) => {
      if (kap === i) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
    });
    ritaResa();
  }
  function ritaResa() {
    const h = scen?.typ === "handelse";
    const pl = h ? scen.platser.map(id => PL[id]).map(p => [t.applyX(p.x), t.applyY(p.y)]) : [];
    const steg = d3.pairs(pl).map(([a, b]) => {
      const dx = b[0] - a[0], dy = b[1] - a[1];
      return `M${a}Q${(a[0] + b[0]) / 2 + dy * .2},${(a[1] + b[1]) / 2 - dx * .2} ${b}`;
    });
    const f = h ? farg(scen.gren) : null, nyckel = h ? K.film.indexOf(scen) : "";
    resa.selectAll("path").data(steg, (d, i) => `${nyckel}-${i}`).join("path").attr("class", "k-resa").attr("pathLength", 1)
      .style("stroke", f).attr("d", d => d);
    resa.selectAll("circle").data(pl, (d, i) => `${nyckel}-${i}`).join("circle").attr("class", "k-puls")
      .style("stroke", f).attr("cx", d => d[0]).attr("cy", d => d[1]).attr("r", 24);
  }
  function kameraTill(f) {
    const smal = W < 640, pl = f.platser.length ? f.platser.map(i => PL[i]) : f.typ === "slut" ? [] : norden.length ? norden : alltPl;
    if (!pl.length) return;
    const botten = smal || pl.length > 1 ? Math.min($("k-text").offsetHeight + 24, H * .6) : 0;
    passa(pl, f.platser.length ? W / (smal ? 16 : 26) : 60, 1400, false, botten);
  }
  function tillScen(i) {
    const f = K.film[i];
    pos = i;
    kap = f.kap;
    if (f.ar) sattAr(f.ar); else { sattLage("alla"); uppdatera(); }
    visaText(f);
    kameraTill(f);
  }
  const nasta = (i, steg = 1) => { for (i += steg; K.film[i]; i += steg) if (synlig(K.film[i])) return i; return -1; };

  let exakt = 0, sist = 0, stopp = 0, fart = 1, ram = 0, takt = AR_PER_S;
  const matt = document.createElement("div");
  function lastid(f) { // lagom tid att läsa, i millisekunder
    if (kortfilm && f.typ === "slut") return 4500 + f.text.length * 38; // släktlinjen räcker det att se
    visaBild = false; // bilden ska varken laddas eller räknas som text här
    matt.innerHTML = scenHtml(f);
    visaBild = true;
    return (f.bild ? (kortfilm ? 1200 : 2000) : 0) + Math.min(13000, 3200 + matt.textContent.replace(/\s+/g, " ").length * 38);
  }
  const rulltid = ar => Math.min(kortfilm ? 1.2 : 3, ar / AR_PER_S);
  function filmlangd(kort) { // minuter
    const nu = kortfilm;
    kortfilm = kort;
    let ms = 0, fore = null;
    for (const f of K.film.filter(synlig)) {
      if (f.typ === "handelse" && fore?.kap === f.kap && f.ar > fore.ar) ms += rulltid(f.ar - fore.ar) * 1000;
      ms += lastid(f);
      fore = f;
    }
    kortfilm = nu;
    return Math.round(ms / 60000);
  }
  function bild(nu) {
    if (!spelar) return;
    ram = requestAnimationFrame(bild);
    const dt = Math.min(100, nu - sist) * fart;
    sist = nu;
    if (stopp > 0) { stopp -= dt; if (stopp > 0) return; }
    const i = nasta(pos), f = K.film[i];
    if (!f) { klar(); return; }
    const rulla = f.typ === "handelse" && lage === "tid" && f.kap === kap && f.ar > ar;
    if (rulla) {
      if (scen) { visaText(null); exakt = ar; takt = (f.ar - ar) / rulltid(f.ar - ar); }
      exakt += dt / 1000 * takt;
      if (exakt < f.ar) { if (Math.floor(exakt) !== ar) sattAr(Math.floor(exakt)); return; }
    }
    tillScen(i);
    stopp = lastid(f);
  }
  function spela() {
    if (!$("info").hidden) stang();
    const om = nasta(pos) < 0 || (pos < 0 && lage === "alla");
    spelar = true;
    $("k-spela").textContent = "Pausa";
    $("k-status").setAttribute("aria-live", "off");
    if (om) pos = -1;
    exakt = ar;
    // står filmen på en scen när den startas igen läses den klart först
    stopp = !om && scen ? 1500 : 0;
    document.querySelector(".k-yta").scrollIntoView({ block: "start", behavior: ihop ? "smooth" : "auto" });
    sist = performance.now();
    ram = requestAnimationFrame(bild);
  }
  function paus() {
    if (!spelar) return;
    spelar = false;
    cancelAnimationFrame(ram);
    svg.interrupt();
    $("k-spela").textContent = "Fortsätt";
    $("k-status").setAttribute("aria-live", "polite");
    uppdatera();
  }
  function klar() {
    paus();
    pos = -1;
    kap = null;
    $("k-spela").textContent = "Spela igen";
    sattLage("alla");
    if (scen?.typ !== "final") visaText(null);
    uppdatera();
    passa(norden.length ? norden : alltPl, 60, 1600);
  }
  $("k-spela").onclick = () => spelar ? paus() : spela();
  $("k-fart").onclick = () => {
    fart = fart === 1 ? 2 : fart === 2 ? .5 : 1;
    $("k-fart").textContent = { 1: "1×", 2: "2×", .5: "½×" }[fart];
    $("k-fart").setAttribute("aria-label", "Hastighet: " + { 1: "normal", 2: "dubbel", .5: "halv" }[fart]);
  };
  function hoppa(steg) {
    const i = steg < 0 && !scen && pos >= 0 && synlig(K.film[pos]) ? pos : nasta(pos, steg);
    paus();
    if (i >= 0 && K.film[i]) tillScen(i);
  }
  $("k-bak").onclick = () => hoppa(-1);
  $("k-fram").onclick = () => hoppa(1);
  if (kortfilm) {
    $("k-version").hidden = false;
    $("k-version").querySelectorAll("label").forEach(l => {
      const i = l.querySelector("input"), kort = i.value === "kort";
      i.checked = kort;
      l.querySelector("span").textContent = `${kort ? "Kort" : "Hela"}, ${filmlangd(kort)} min`;
      i.addEventListener("change", () => { kortfilm = kort; });
    });
  }
  function valjScen(e) {
    const b = e.target.closest("button[data-i]");
    if (!b) return;
    paus();
    if (!$("info").hidden) stang();
    tillScen(+b.dataset.i);
    if ($("k-spela").textContent !== "Pausa") $("k-spela").textContent = "Fortsätt";
    document.querySelector(".k-yta").scrollIntoView({ block: "start", behavior: ihop ? "smooth" : "auto" });
  }
  for (const id of ["k-hlista", "k-text", "k-kapitel"]) $(id).addEventListener("click", valjScen);
  if (K.film.length) {
    $("k-handelser").hidden = false;
    const rad = (f, i) => f.typ !== "handelse" ? "" :
      `<li><button type="button" data-i="${i}"><b>${esc(f.datum)}</b> <span>${punkt(f.gren)}${esc(f.titel)}</span></button></li>`;
    const alla = n => `<ol class="k-hlista">${K.film.map((f, i) => f.kap === n ? rad(f, i) : "").join("")}</ol>`;
    $("k-hlista").innerHTML = !K.kapitel.length ? alla(null) : K.kapitel.map((k, n) =>
      `<details${n ? "" : " open"}><summary>${punkt(k.gren)}${n + 1}. ${esc(k.titel)}<small>${esc(k.sida)}</small></summary>
      <p><button type="button" class="k-knapp" data-i="${k.scen}">Börja filmen här</button></p>${alla(n)}</details>`).join("");
    $("k-kapitel").hidden = !K.kapitel.length;
    $("k-kapitel").innerHTML = K.kapitel.map((k, n) => `<li><button type="button" data-i="${k.scen}" class="${esc(k.gren)}"
      aria-label="Kapitel ${n + 1}: ${esc(k.titel)}"><b>${n + 1}</b><span>${esc(k.titel)}</span></button></li>`).join("");
  } else $("k-bak").hidden = $("k-fram").hidden = true;
})();
