/* PromoAudit Quest no navegador: mesmo percurso, mesmos critérios e mesmo certificado do programa (jogo.py, certificado.py).
   O percurso fica neste navegador, com selo. O selo mostra alteração por fora; não impede quem controla o navegador. */
(function (raiz) {
  "use strict";
  const XP = { desafio: 100, trilha: 50, academia: 100, ovo: 50, descoberta: 0, erro: 0 }, B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  const FORMA = { desafio: /^(0[1-9]|1[0-8])$/, erro: /^(0[1-9]|1[0-8])$/, trilha: /^0[0-4]$/, academia: /^[1-5]$/, ovo: /^OVO-(0[1-9]|1[0-2])$/, descoberta: /^[^]{1,1000}$/ };
  const jcs = o => o === null || typeof o !== "object" ? JSON.stringify(o) : Array.isArray(o) ? "[" + o.map(jcs).join(",") + "]" : "{" + Object.keys(o).sort().map(k => JSON.stringify(k) + ":" + jcs(o[k])).join(",") + "}";
  function b58(b) { let n = 0n, r = ""; for (const x of b) n = n * 256n + BigInt(x); while (n) { r = B58[Number(n % 58n)] + r; n /= 58n; } for (const x of b) { if (x) break; r = "1" + r; } return r; }
  function de58(t) { let n = 0n; for (const c of t) { const i = B58.indexOf(c); if (i < 0) throw new Error("b58"); n = n * 58n + BigInt(i); } const r = []; while (n) { r.unshift(Number(n & 255n)); n >>= 8n; } for (const c of t) { if (c !== "1") break; r.unshift(0); } return Uint8Array.from(r); }
  const bytes = t => new TextEncoder().encode(t), hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");

  /* regras do jogo */
  function cumpre(c, ev) {
    if (Array.isArray(c)) return c.every(x => cumpre(x, ev));
    if (c.tipo === "corrigiu") { const er = new Set(ev.filter(e => e.tipo === "erro").map(e => e.id)); return ev.some(e => e.tipo === "desafio" && er.has(e.id)); }
    const s = new Set(ev.filter(e => e.tipo === c.tipo && (!c.conclusao || c.conclusao.includes(e.conclusao))).map(e => e.id));
    return c.ids ? c.ids.every(i => s.has(i)) : s.size >= c.minimo;
  }
  function resumo(Q, ev) {
    const pontos = ev.reduce((s, e) => s + (XP[e.tipo] || 0), 0), n = Q.niveis.filter(x => pontos >= x.de).at(-1), p = Q.niveis.find(x => x.de > pontos), tem = {};
    for (const c of ["medalhas", "figurinhas", "trofeus", "ocultas"]) tem[c] = Q[c].filter(x => cumpre(x.criterio, ev));
    const feitos = {}; for (const t of Object.keys(XP)) feitos[t] = new Set(ev.filter(e => e.tipo === t).map(e => e.id));
    return { pontos, nivel: n, proximo: p, ...tem, feitos };
  }

  /* guarda local com selo: a chave não sai do navegador (não extraível) */
  function banco(modo, f) { return new Promise((ok, no) => { let r; try { r = indexedDB.open("promoaudit", 1); } catch (e) { no(e); return; } r.onupgradeneeded = () => r.result.createObjectStore("k"); r.onerror = () => no(r.error); r.onsuccess = () => { const t = r.result.transaction("k", modo), q = f(t.objectStore("k")); t.oncomplete = () => { r.result.close(); ok(q.result); }; t.onerror = () => { r.result.close(); no(t.error); }; }; }); }
  async function chave(nome, criar) { let k = await banco("readonly", s => s.get(nome)); if (!k) { k = await criar(); await banco("readwrite", s => s.put(k, nome)); } return k; }
  const selo = () => chave("selo", () => crypto.subtle.generateKey({ name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]));
  const par = () => chave("par", () => crypto.subtle.generateKey("Ed25519", false, ["sign", "verify"]));
  const E = { eventos: [], mexido: false, semSelo: false };
  async function carregar() {
    let d = null; E.eventos = []; E.mexido = E.semSelo = false;
    try { d = JSON.parse(localStorage.getItem("pa-percurso") || "null"); } catch { E.mexido = true; }
    if (!d) return E;
    try { const k = await selo(); if (d.selo && await crypto.subtle.verify("HMAC", k, Uint8Array.from(d.selo.match(/../g) || [], x => parseInt(x, 16)), bytes(jcs(d.eventos)))) E.eventos = d.eventos; else E.mexido = true; } catch { E.semSelo = true; E.mexido = true; }
    return E;
  }
  async function salvar() {
    try { const s = hex(await crypto.subtle.sign("HMAC", await selo(), bytes(jcs(E.eventos)))); localStorage.setItem("pa-percurso", JSON.stringify({ eventos: E.eventos, selo: s })); E.mexido = false; } catch { E.semSelo = true; }
  }
  async function marcar(Q, tipo, id, extra) {
    if (E.eventos.some(e => e.tipo === tipo && e.id === id)) return [];
    const a = resumo(Q, E.eventos); E.eventos.push({ tipo, id, ...extra }); await salvar(); const d = resumo(Q, E.eventos), g = [];
    for (const c of ["medalhas", "figurinhas", "trofeus", "ocultas"]) for (const x of d[c]) if (!a[c].some(y => y.id === x.id)) g.push({ grupo: c, ...x });
    if (d.nivel.numero > a.nivel.numero) g.push({ grupo: "nivel", nome: d.nivel.titulo, en: d.nivel.en });
    return g;
  }

  /* certificado e cópia */
  const LIMITE = "Certificado emitido pela própria pessoa. A assinatura mostra que o arquivo não mudou; não é avaliação de terceiro nem prova sobre promoção real.";
  const digerir = async t => new Uint8Array(await crypto.subtle.digest("SHA-256", bytes(t)));
  async function materia(d, p) { const a = await digerir(jcs({ ...p, "@context": d["@context"] })), { proof, ...s } = d, b = await digerir(jcs(s)); const r = new Uint8Array(64); r.set(a); r.set(b, 32); return r; }
  async function did(k) { const p = new Uint8Array(await crypto.subtle.exportKey("raw", k.publicKey)), r = new Uint8Array(34); r.set([0xed, 1]); r.set(p, 2); return "did:key:z" + b58(r); }
  async function emitir(Q, nome, hoje) {
    const r = resumo(Q, E.eventos), k = await par(), i = await did(k), f = r.feitos;
    const d = { "@context": ["https://www.w3.org/ns/credentials/v2", "https://purl.imsglobal.org/spec/ob/v3p0/context-3.0.3.json"], type: ["VerifiableCredential", "OpenBadgeCredential"], id: "urn:uuid:" + crypto.randomUUID(), name: "PromoAudit Quest: percurso", validFrom: hoje + "T00:00:00Z",
      issuer: { id: i, type: ["Profile"], name: `${nome} (emissão própria)` },
      credentialSubject: { type: ["AchievementSubject"], name: nome, achievement: { id: `urn:promoaudit:quest:nivel:${r.nivel.numero}`, type: ["Achievement"], name: r.nivel.titulo, description: LIMITE, criteria: { narrative: `Pontos: ${r.pontos}. Desafios: ${f.desafio.size}. Níveis da academia: ${f.academia.size}. Ovos: ${f.ovo.size}. Todo desfecho certo vale o mesmo.` } } },
      evidence: [{ type: ["Evidence"], name: "medalhas", narrative: r.medalhas.map(m => m.nome).join(", ") || "nenhuma ainda" }] };
    const p = { type: "DataIntegrityProof", cryptosuite: "eddsa-jcs-2022", created: hoje + "T00:00:00Z", verificationMethod: `${i}#${i.slice(8)}`, proofPurpose: "assertionMethod" };
    return { ...d, proof: { ...p, proofValue: "z" + b58(new Uint8Array(await crypto.subtle.sign("Ed25519", k.privateKey, await materia(d, p)))) } };
  }
  async function vale(idChave, msg, ass) { const p = de58(idChave.slice(9)); if (!idChave.startsWith("did:key:z") || p.length !== 34 || p[0] !== 0xed || p[1] !== 1) return false; return crypto.subtle.verify("Ed25519", await crypto.subtle.importKey("raw", p.slice(2), "Ed25519", false, ["verify"]), ass, msg); }
  async function conferir(texto) {
    let t = texto;
    if (t.slice(0, 2000).includes("<svg")) { const m = /<metadata id="credencial">([^<]{1,200000})<\/metadata>/.exec(t); if (!m) return { integro: false }; t = new DOMParser().parseFromString(`<!doctype html><body><textarea>${m[1]}</textarea>`, "text/html").querySelector("textarea").value; }
    try { const d = JSON.parse(t), { proofValue, ...p } = d.proof, ok = p.cryptosuite === "eddsa-jcs-2022" && p.verificationMethod.split("#")[0] === d.issuer.id && p.proofPurpose === "assertionMethod" && await vale(d.issuer.id, await materia(d, p), de58(proofValue.slice(1))); return ok ? { integro: true, nome: d.credentialSubject.name, nivel: d.credentialSubject.achievement.name, criterio: d.credentialSubject.achievement.criteria.narrative, palavra: "NAVALHA" } : { integro: false }; } catch { return { integro: false }; }
  }
  const x = s => String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#x27;" }[c]));
  function svg(d) {
    const s = d.credentialSubject, a = s.achievement, c = a.criteria.narrative;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 800" role="img" aria-labelledby="t d"><title id="t">Certificado PromoAudit Quest</title><desc id="d">${x(s.name)}, nível ${x(a.name)}. ${x(c)}</desc><metadata id="credencial">${x(jcs(d))}</metadata><rect width="1200" height="800" fill="#0f2136"/><rect x="28" y="28" width="1144" height="744" rx="24" fill="none" stroke="#38bdf8" stroke-width="3"/><g fill="none" stroke-linecap="round" stroke-linejoin="round" transform="translate(80 80) scale(1.35)"><circle cx="53" cy="53" r="30" stroke="#38bdf8" stroke-width="8"/><path d="M75 75l28 28" stroke="#38bdf8" stroke-width="10"/><path d="M37 53l11 11 22-25" stroke="#4ade80" stroke-width="7"/></g><g fill="#fff" font-family="Inter, system-ui, sans-serif"><text x="260" y="150" font-size="34" fill="#a9c7e4">PromoAudit Quest</text><text x="260" y="205" font-size="46" font-weight="700">Certificado de percurso</text><text x="96" y="370" font-size="64" font-weight="700">${x(s.name)}</text><text x="96" y="450" font-size="40" fill="#facc15">${x(a.name)}</text><text x="96" y="520" font-size="26" fill="#d5e3f0">${x(c.slice(0, 88))}</text><text x="96" y="556" font-size="26" fill="#d5e3f0">${x(c.slice(88))}</text><text x="96" y="650" font-size="22" fill="#a9c7e4">${x(d.validFrom.slice(0, 10))} · emitido pela própria pessoa · confira com: promoaudit quest conferir ARQUIVO</text><text x="96" y="690" font-size="20" fill="#a9c7e4">A assinatura mostra que o arquivo não mudou. Não é avaliação de terceiro.</text><text x="96" y="730" font-size="20" fill="#a9c7e4">O PromoAudit AI pode cometer erros. Verifique os resultados em fontes oficiais.</text></g></svg>\n`;
  }
  async function exportar() { const k = await par(), d = { formato: "promoaudit-quest-1", eventos: E.eventos, chave: await did(k) }; return { ...d, assinatura: b58(new Uint8Array(await crypto.subtle.sign("Ed25519", k.privateKey, bytes(jcs(d))))) }; }
  async function importar(d) {
    const { assinatura, ...c } = d;
    if (c.formato !== "promoaudit-quest-1" || !Array.isArray(c.eventos) || !await vale(c.chave, bytes(jcs(c)), de58(assinatura))) throw new Error("copia");
    let n = 0; for (const e of c.eventos) if (e && typeof e.id === "string" && Object.hasOwn(FORMA, e.tipo) && FORMA[e.tipo].test(e.id) && !E.eventos.some(y => y.tipo === e.tipo && y.id === e.id)) { E.eventos.push(e); n++; }
    await salvar(); return n;
  }
  function apagar() { E.eventos = []; E.mexido = false; try { localStorage.removeItem("pa-percurso"); } catch { /* sem armazenamento */ } }
  async function errou(id) { if (!E.eventos.some(e => e.tipo === "erro" && e.id === id)) { E.eventos.push({ tipo: "erro", id }); await salvar(); } }

  /* tela */
  function tela(h) {
    const { $, t, el, por, caixa, abrir, festa } = h; let Q = null;
    const nome = o => t(o.nome, o.en), dir = { medalhas: "medalha", figurinhas: "figurinha", trofeus: "trofeu" };
    const img = (c, o) => el("img", null, { src: `img/quest/${dir[c]}-${o.id.replace("fig_", "")}.svg`, alt: "", width: "84", height: c === "figurinhas" ? "84" : "92", loading: "lazy" });
    function aviso(g) { return g.length ? el("p", t("Ganhou: ", "You earned: ") + g.map(nome).join(", ") + ".", { class: "ganhou" }) : null; }
    function painel() {
      if (!Q) return; const r = resumo(Q, E.eventos), falta = r.proximo ? r.proximo.de - r.pontos : 0, base = r.nivel.de, topo = r.proximo ? r.proximo.de : r.pontos || 1;
      const b = el("progress", null, { max: String(topo - base || 1), value: String(r.pontos - base), "aria-label": t("Progresso no nível", "Progress in this level") });
      por("#painel", E.mexido ? caixa("alerta", el("p", E.semSelo ? t("Este navegador não deixou guardar o percurso com segurança. Você pode jogar, mas ele some ao fechar.", "This browser would not store your progress safely. You can play, but it goes away when you close it.") : t("O percurso guardado foi alterado por fora e não conta. Recomece ou importe a sua cópia.", "The stored progress was changed from outside and does not count. Start again or import your copy."))) : null,
        el("p", `${t("Nível", "Level")} ${r.nivel.numero}: ${t(r.nivel.titulo, r.nivel.en)}`, { class: "grande" }), b, el("p", t(`${r.pontos} pontos.`, `${r.pontos} points.`) + (falta ? t(` Faltam ${falta} para o próximo nível.`, ` ${falta} to the next level.`) : t(" Você chegou ao último nível.", " You reached the top level."))));
      const nos = [];
      for (const [c, pt, ing] of [["medalhas", "Medalhas", "Medals"], ["trofeus", "Troféus", "Trophies"], ["figurinhas", "Figurinhas", "Stickers"]]) {
        const u = el("ul", null, { class: "colecao" });
        for (const o of Q[c]) { const g = r[c].some(y => y.id === o.id), li = el("li", null, { class: g ? "tem" : "" }); li.append(img(c, o), el("strong", nome(o)), el("small", g ? t("conquistada", "earned") : o.como ? t(o.como, o.como_en) : c === "trofeus" ? t(`Conclua o nível ${o.id.slice(-1)} da academia`, `Finish academy level ${o.id.slice(-1)}`) : t("ainda escondida", "still hidden"))); u.append(li); }
        nos.push(el("h3", `${t(pt, ing)}: ${r[c].length} ${t("de", "of")} ${Q[c].length}`), u);
      }
      nos.push(el("p", t(`Conquistas ocultas: ${r.ocultas.length} de ${Q.ocultas.length}`, `Hidden achievements: ${r.ocultas.length} of ${Q.ocultas.length}`) + (r.ocultas.length ? ": " + r.ocultas.map(nome).join(", ") : "") + "."));
      por("#colecao", ...nos);
    }
    const campo = (rot, at) => { const l = el("label", rot), i = el("input", null, { autocomplete: "off", required: "", ...at }); l.append(i); return [l, i]; };
    function questao(bloco, certo, dica) {
      const f = el("form"), [l, i] = campo(t("Sua resposta", "Your answer")), b = el("button", t("Conferir", "Check"), { class: "botao" }), out = el("div", null, { class: "saida toda", role: "status" }); f.append(l, b, out);
      f.onsubmit = async ev => { ev.preventDefault(); b.disabled = true; try { const r = await abrir(bloco, i.value); if (r === null) out.replaceChildren(caixa("alerta", el("p", dica || t("Ainda não. Peça uma dica.", "Not yet. Ask for a hint.")))); else { const g = await certo(); if (g.length) festa(); out.replaceChildren(caixa("ok", el("p", r, { lang: "pt-BR" }), aviso(g))); painel(); } } finally { b.disabled = false; } };
      return f;
    }
    function academia() {
      if (!Q) return; const r = resumo(Q, E.eventos), abertos = new Set([...document.querySelectorAll("#academia-niveis details[open]")].map(d => d.dataset.id));
      por("#academia-niveis", ...Q.academia.map(a => {
        const d = el("details", null, { "data-id": a.nivel }), s = el("summary", `${a.nivel}. ${t(a.titulo, a.en)}` + (r.feitos.academia.has(a.nivel) ? t(" (concluído)", " (done)") : "")); if (abertos.has(a.nivel)) d.open = true;
        const c = el("dl"); t(a.conceitos, a.conceitos_en).forEach(([k, v]) => c.append(el("dt", k), el("dd", v)));
        d.append(s, el("p", t(a.objetivo, a.objetivo_en)), c, el("h2", t("Exercício", "Exercise"), { class: "menor" }), el("p", t(a.exercicio, a.exercicio_en)), questao(a.bloco, () => marcar(Q, "academia", a.nivel), t(a.dica, a.dica_en)), el("p", t("Para pensar: ", "Think about it: ") + t(a.reflita, a.reflita_en), { class: "nota" })); return d;
      }));
    }
    function ovos() {
      if (!Q) return; const r = resumo(Q, E.eventos), abertos = new Set([...document.querySelectorAll("#ovos details[open]")].map(d => d.dataset.id));
      por("#ovos", ...Q.ovos.map(o => { const d = el("details", null, { "data-id": o.id }); if (abertos.has(o.id)) d.open = true; let n = 0; const p = el("ol", null, { lang: "pt-BR" }), b = el("button", t("Quero uma dica", "Give me a hint"), { type: "button", class: "botao sec" }); b.onclick = () => { p.append(el("li", o.dicas[n++])); if (n > 2) b.disabled = true; };
        d.append(el("summary", o.id + (r.feitos.ovo.has(o.id) ? t(" (achado)", " (found)") : "")), questao(o.bloco, () => marcar(Q, "ovo", o.id)), p, b); return d; }));
    }
    const baixar = (n, txt, tipo) => { const a = el("a", null, { href: URL.createObjectURL(new Blob([txt], { type: tipo })), download: n }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); };
    const semApoio = () => caixa("erro", el("p", t("Este navegador não assina certificados (Ed25519). Atualize-o ou use o programa.", "This browser cannot sign certificates (Ed25519). Update it or use the program.")));
    $("#f-certificado").onsubmit = async ev => { ev.preventDefault(); const n = $("#f-certificado").elements.nome.value.trim().slice(0, 60); if (!n || !Q) return; const bl = raiz.Linguagem.bloqueios({ nome: n }); if (bl.length) { por("#s-certificado", caixa("alerta", el("p", t("Use um nome ou apelido simples, sem acusação nem documento.", "Use a plain name or nickname, with no accusation or ID.")))); return; }
      try { const d = new Date(), h = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`, s = svg(await emitir(Q, n, h)), i = el("img", null, { src: "data:image/svg+xml;charset=utf-8," + encodeURIComponent(s), alt: t(`Certificado de ${n}`, `Certificate for ${n}`), class: "cert" }), b = el("button", t("Baixar", "Download"), { type: "button", class: "botao" }); b.onclick = () => baixar("certificado-promoaudit.svg", s, "image/svg+xml"); por("#s-certificado", i, b, el("p", t("Quem emite é você. A assinatura mostra que o arquivo não mudou, não que alguém o avaliou.", "You issue it yourself. The signature shows the file has not changed, not that anyone assessed you."), { class: "nota" })); } catch { por("#s-certificado", semApoio()); } };
    $("#arq-certificado").onchange = async e => { const a = e.target.files[0]; if (!a) return; if (a.size > 1 << 20) { por("#s-conferir", caixa("erro", el("p", t("Arquivo grande demais.", "File too large.")))); return; } const r = await conferir(await a.text()); por("#s-conferir", r.integro ? caixa("ok", el("p", t(`O arquivo não mudou desde que foi assinado. ${r.nome}, ${r.nivel}.`, `The file has not changed since it was signed. ${r.nome}, ${r.nivel}.`)), el("p", r.criterio, { lang: "pt-BR" }), el("p", r.palavra)) : caixa("erro", el("p", t("A assinatura não confere: o arquivo mudou ou não é do PromoAudit.", "The signature does not match: the file changed or is not from PromoAudit.")))); };
    $("#exportar").onclick = async () => { try { baixar("percurso.json", JSON.stringify(await exportar(), null, 1), "application/json"); } catch { por("#s-copia", semApoio()); } };
    $("#importar").onchange = async e => { const a = e.target.files[0]; if (!a) return; try { const n = await importar(JSON.parse(await a.text())); por("#s-copia", caixa("ok", el("p", t(`${n} etapas juntadas.`, `${n} steps added.`)))); redesenhar(); } catch { por("#s-copia", caixa("erro", el("p", t("A cópia mudou depois de exportada, ou não é do PromoAudit.", "The copy changed after export, or is not from PromoAudit.")))); } e.target.value = ""; };
    /* modo laboratório: um ovo no rodapé */
    $("#lab").onclick = () => { const p = $("#modo-lab"), ab = p.hidden; p.hidden = !ab; $("#lab").setAttribute("aria-expanded", String(ab)); if (ab) { sortear(); p.scrollIntoView({ block: "nearest" }); } };
    function sortear() {
      const n = Math.min(100, Math.max(1, Number($("#lab-series").value) || 70)), c = Array(n).fill(0); for (let i = 0; i < 100; i++) c[i % n]++;
      const mx = Math.max(...c), s = 640 / n, ns = "http://www.w3.org/2000/svg", g = document.createElementNS(ns, "svg"); g.setAttribute("viewBox", "0 0 640 130"); g.setAttribute("role", "img"); g.setAttribute("aria-label", t(`Cem valores em ${n} séries: a que mais recebe fica com ${mx}, a que menos recebe com ${Math.min(...c)}.`, `A hundred values over ${n} series: the most one gets is ${mx}, the least is ${Math.min(...c)}.`));
      c.forEach((v, i) => { const q = document.createElementNS(ns, "rect"); q.setAttribute("x", i * s); q.setAttribute("width", Math.max(1, s - 1)); q.setAttribute("y", 120 - 110 * v / mx); q.setAttribute("height", 110 * v / mx); q.setAttribute("fill", v === mx && Math.min(...c) < mx ? "var(--ambar)" : "var(--azul)"); g.append(q); });
      por("#s-lab", g, el("p", g.getAttribute("aria-label")), el("p", t("OVO-06: com 70 séries, quantas recebem dois valores? A resposta vai na página da Quest.", "OVO-06: with 70 series, how many get two values? Enter the answer on the Quest page."), { class: "nota" }));
    }
    $("#lab-series").oninput = sortear;
    function redesenhar() { painel(); academia(); ovos(); if (!$("#modo-lab").hidden) sortear(); }
    return { iniciar: async q => { Q = q; await carregar(); redesenhar(); }, redesenhar, marcarDesafio: async (id, conclusao) => { const g = await marcar(Q, "desafio", id, { conclusao }); painel(); return g; }, errou, aviso, feitos: () => Q ? resumo(Q, E.eventos).feitos.desafio : new Set(), pontos: () => Q ? resumo(Q, E.eventos).pontos : 0, apagar: () => { apagar(); redesenhar(); } };
  }
  raiz.Quest = { tela, resumo, cumpre, jcs, conferir, b58, de58 };
  if (typeof module !== "undefined") module.exports = raiz.Quest;
})(typeof window === "undefined" ? globalThis : window);
