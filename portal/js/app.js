"use strict";
(() => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const guardar = { ler(k) { try { return localStorage.getItem("pa-" + k); } catch { return null; } }, por(k, v) { try { localStorage.setItem("pa-" + k, v); } catch { /* sem armazenamento, segue sem guardar */ } } };
  let en = false;
  const t = (pt, ing) => en ? ing : pt;
  const el = (tag, txt, attrs = {}) => { const e = document.createElement(tag); if (txt != null) e.textContent = txt; for (const [k, v] of Object.entries(attrs)) k === "class" ? e.className = v : e.setAttribute(k, v); return e; };
  const por = (onde, ...nos) => { const o = $(onde); o.replaceChildren(...nos.filter(Boolean)); return o; };
  const caixa = (classe, ...nos) => { const d = el("div", null, { class: "res " + classe }); d.append(...nos.filter(Boolean)); return d; };
  const nf = (v, o) => new Intl.NumberFormat(en ? "en-GB" : "pt-BR", o).format(v);
  const brl = c => new Intl.NumberFormat(en ? "en-GB" : "pt-BR", { style: "currency", currency: "BRL" }).format(c / 100);
  const semAcento = s => String(s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const tabela = (titulo, cab, linhas) => { const d = el("div", null, { class: "rolar", tabindex: "0", role: "region", "aria-label": titulo }), tb = el("table"); tb.append(el("caption", titulo)); const h = el("tr"); cab.forEach(c => h.append(el("th", c, { scope: "col" }))); const th = el("thead"); th.append(h); const b = el("tbody"); linhas.forEach(l => { const r = el("tr"); l.forEach(c => r.append(el("td", c, { class: typeof c === "string" && /^[\d.,%-]+$/.test(c) ? "n" : "" }))); b.append(r); }); tb.append(th, b); d.append(tb); return d; };

  /* idioma, tema e navegação */
  const estat = new Map(), TITULO = [document.title, document.documentElement.dataset.titleEn || document.title];
  $$("[data-en]").forEach(e => estat.set(e, e.textContent));
  const redesenhar = [];
  function idioma(v) {
    en = v; document.documentElement.lang = en ? "en" : "pt-BR"; document.title = en ? TITULO[1] : TITULO[0];
    estat.forEach((pt, e) => { e.textContent = en ? e.dataset.en : pt; });
    const b = $("#idioma"); b.textContent = en ? "Português" : "English"; b.lang = en ? "pt-BR" : "en";
    guardar.por("idioma", en ? "en" : "pt"); $("nav").setAttribute("aria-label", t("Principal", "Main")); rotuloTema(); figuras(); redesenhar.forEach(f => f());
  }
  const escuro = () => document.documentElement.dataset.tema ? document.documentElement.dataset.tema === "escuro" : matchMedia("(prefers-color-scheme:dark)").matches;
  function rotuloTema() { $("#tema").textContent = escuro() ? t("Tema claro", "Light theme") : t("Tema escuro", "Dark theme"); }
  function figuras() { const l = en ? "en" : "pt", c = escuro() ? "escuro" : "claro"; $$("img[data-fig]").forEach(i => { i.src = `img/${i.dataset.fig}-${l}-${c}.svg`; i.alt = en ? i.dataset.altEn : i.dataset.alt; }); const v = $("#demo"); if (v && v.dataset.l !== l) { v.dataset.l = l; v.poster = `img/demo-${l}.png`; v.src = `img/demo-${l}.webm`; v.setAttribute("aria-label", t("Demonstração gravada do programa rodando, sem som", "Recorded demo of the program running, no sound")); } }
  $("#idioma").onclick = () => idioma(!en);
  $("#tema").onclick = () => { document.documentElement.dataset.tema = escuro() ? "claro" : "escuro"; guardar.por("tema", document.documentElement.dataset.tema); rotuloTema(); figuras(); };
  if (["claro", "escuro"].includes(guardar.ler("tema"))) document.documentElement.dataset.tema = guardar.ler("tema");
  function ir(foco) {
    const id = $$("main>section").some(s => "#" + s.id === location.hash) ? location.hash.slice(1) : "inicio";
    if (location.hash === "#conteudo") return;
    $$("main>section").forEach(s => { s.hidden = s.id !== id; });
    $$("nav a").forEach(a => a.getAttribute("href") === "#" + id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
    if (foco) { scrollTo(0, 0); const h = $("#" + id + " h1"); h.tabIndex = -1; h.focus({ preventScroll: true }); }
  }
  addEventListener("hashchange", () => ir(true));

  /* sorteio */
  const lista = s => s.split(/[,\s]+/).filter(Boolean);
  $("#exemplo").onclick = () => { const f = $("#f-sorteio").elements; f.bilhetes.value = "042046, 006564, 053708, 018061, 000530"; f.sp.value = "1,2"; f.sd.value = "2"; f.s0.value = "0"; f.s1.value = "29"; f.np.value = "1,2,3,4,5"; f.nd.value = "1"; f.pub.value = "16.64902"; f.qtd.value = "300"; $("#f-sorteio").requestSubmit(); };
  function sorteio(ev) {
    if (ev) ev.preventDefault();
    const f = $("#f-sorteio").elements;
    try {
      const pr = s => lista(s).map(x => { if (!/^[1-9]$/.test(x)) throw new Motor.Erro("premio"); return Number(x); });
      const np = pr(f.np.value), sp = pr(f.sp.value), comps = [];
      if (!np.length) throw new Motor.Erro("premio");
      if (sp.length) {
        if (!/^\d+$/.test(f.s0.value) || !/^\d+$/.test(f.s1.value) || Number(f.s1.value) < Number(f.s0.value)) throw new Motor.Erro("serie");
        comps.push({ nome: "serie", digitos: sp.map(p => ({ premio: p, posicao: Number(f.sd.value) })), faixa: [Number(f.s0.value), Number(f.s1.value)], ajuste: "subtrair_ate_caber", largura: Math.max(sp.length, f.s1.value.length) });
      }
      comps.push({ nome: "numero_", digitos: np.map(p => ({ premio: p, posicao: Number(f.nd.value) })), faixa: [0, 10 ** np.length - 1] });
      const regra = { componentes: comps }, r = Motor.apurar(regra, lista(f.bilhetes.value)), nos = [];
      const passos = el("ul");
      r.passos.forEach(p => passos.append(el("li", (p.nome === "serie" ? t("Série", "Series") : t("Número", "Number")) + `: ${p.bruto}` + (p.voltas ? t(`; tirando ${comps[0].faixa[1] - comps[0].faixa[0] + 1} por ${p.voltas} vez(es)`, `; minus ${comps[0].faixa[1] - comps[0].faixa[0] + 1}, ${p.voltas} time(s)`) : "") + ` → ${p.final}`)));
      nos.push(caixa("", el("p", t("Número de referência", "Reference number")), el("p", r.numero, { class: "grande" }), passos));
      if (f.pub.value.trim()) {
        const alvo = Motor.lerNumero(regra, f.pub.value), igual = Motor.formatar(regra, alvo) === r.numero;
        nos.push(igual ? caixa("ok", el("p", t("O número divulgado é igual ao de referência. Isso não confirma se quem o tinha podia ganhar.", "The published number matches the reference. This does not confirm the holder was eligible.")))
          : caixa("alerta", el("p", t("Os números são diferentes. Isso pode ser normal: o número de referência pode não ter dono, e a regra manda procurar outro. Só a ata e a lista de números confirmam.", "The numbers differ. That can be normal: nobody may hold the reference number, so the rules point to another one. Only the official record and the list of numbers can confirm it."))));
        if (!igual) {
          const n = /^\d+$/.test(f.qtd.value) ? Number(f.qtd.value) : 0, u = Motor.universo(regra), linhas = [];
          const nomes = { numero: t("número inteiro", "whole number"), serie: t("só a série", "series only"), numero_: t("mesma série", "same series") }, sent = { superior: t("subindo", "upwards"), inferior: t("descendo", "downwards"), alternado: t("alternando", "alternating") };
          for (const un of sp.length ? ["numero", "serie", "numero_"] : ["numero"]) for (const s of ["superior", "inferior", "alternado"]) { const p = Motor.posicoesAntes(regra, r.valores, alvo, { unidade: un, sentido: s, primeiro: "inferior" }); if (p != null) { const q = n ? Motor.probNenhumAntes(u, p, n) : null; linhas.push([nomes[un], sent[s], nf(p), q == null ? t("informe a quantidade", "enter how many") : q < 0.001 ? t("menos de 0,1%", "under 0.1%") : nf(q, { style: "percent", maximumFractionDigits: 1 })]); } }
          nos.push(tabela(t("Se a busca foi assim, quantas posições vieram antes", "If the search ran this way, how many positions came first"), [t("O que varia", "What varies"), t("Sentido", "Direction"), t("Posições antes", "Positions before"), t("Chance de ninguém ter essas posições*", "Chance nobody held them*")], linhas), el("p", t("* Supõe números distribuídos por acaso, de modo uniforme. Não é chance de fraude. Use só a busca que o regulamento prevê.", "* Assumes numbers were handed out uniformly at random. It is not the chance of fraud. Use only the search the rules describe."), { class: "nota" }));
        }
      }
      por("#s-sorteio", ...nos);
    } catch (e) {
      if (!(e instanceof Motor.Erro)) throw e;
      const m = { bilhete: t("Escreva os bilhetes com 5 ou 6 algarismos, separados por vírgula.", "Write the tickets with 5 or 6 digits, separated by commas."), premio: t("Nos prêmios, use números de 1 a 5 separados por vírgula.", "For prizes, use numbers from 1 to 5 separated by commas."), digito: t("A regra usa um prêmio que não está na lista de bilhetes.", "The rule uses a prize missing from the tickets."), serie: t("Informe a primeira e a última série.", "Enter the first and last series."), faixa: t("O valor não cabe na faixa. Veja no regulamento o que fazer nesse caso.", "The value is out of range. Check what the rules say for this case."), numero: t("O número divulgado não tem o formato desta regra.", "The published number does not fit this rule.") };
      por("#s-sorteio", caixa("erro", el("p", m[e.message] || t("Confira os campos.", "Check the fields."))));
    }
  }
  $("#f-sorteio").onsubmit = sorteio;

  /* desconto */
  function desconto(ev) {
    if (ev) ev.preventDefault();
    const f = $("#f-desconto").elements;
    try {
      const r = Motor.descontoReal(f.h.value, f.a.value, f.p.value, f.f0.value || "0", f.f1.value || "0"), p = v => nf(v, { minimumFractionDigits: 1 }) + "%";
      const frase = r.comFrete > 0 ? t(`Você paga ${p(r.comFrete)} a menos que o habitual.`, `You pay ${p(r.comFrete)} less than usual.`) : r.comFrete < 0 ? t(`Você paga ${p(-r.comFrete)} a mais que o habitual.`, `You pay ${p(-r.comFrete)} more than usual.`) : t("Você paga o mesmo que o habitual.", "You pay the same as usual.");
      por("#s-desconto", caixa(r.comFrete > 0 ? "ok" : "alerta", el("p", frase, { class: "grande" }), el("p", t("Desconto anunciado: ", "Advertised discount: ") + p(r.anunciado) + ". " + t("Diferença em dinheiro: ", "Difference in cash: ") + brl(r.economia) + ".")), el("p", t("O preço pode variar por loja, região e pagamento. Compare condições iguais. Isto não demonstra intenção da loja.", "Prices vary by store, region and payment. Compare like with like. This says nothing about the store's intent."), { class: "nota" }));
    } catch (e) { if (!(e instanceof Motor.Erro)) throw e; por("#s-desconto", caixa("erro", el("p", t("Escreva os valores em reais, como 1.234,56. Os dois primeiros devem ser maiores que zero.", "Write the amounts in reais, such as 1234.56. The first two must be above zero.")))); }
  }
  $("#f-desconto").onsubmit = desconto;

  /* radar */
  let proms = null;
  const UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split(" "), fr = $("#f-radar").elements;
  ["", ...UFS].forEach(u => $("#uf-radar").append(new Option(u, u))); fr.ano.value = new Date().getFullYear();
  function linkRadar() { $("#baixar").href = "https://api.scpc.estaleiro.serpro.gov.br/v1/promocao-comercial/export/json?anoPromocao=" + encodeURIComponent(fr.ano.value.replace(/\D/g, "")); }
  fr.ano.oninput = linkRadar; linkRadar(); $("#f-radar").onsubmit = e => e.preventDefault();
  $("#arq-radar").onchange = async e => {
    const a = e.target.files[0]; if (!a) return;
    try {
      const d = JSON.parse(await a.text()); if (!Array.isArray(d) || !d.every(p => p && p.numeroPromocao)) throw new Error();
      proms = [...new Map(d.map(p => [p.numeroPromocao, p])).values()]; $("#busca-radar").hidden = false; radar();
    } catch { proms = null; $("#busca-radar").hidden = true; por("#s-radar", caixa("erro", el("p", t("Não reconheci o arquivo. Use o JSON baixado da fonte oficial.", "I could not read the file. Use the JSON from the official source.")))); }
  };
  function radar() {
    if (!proms) return;
    const q = semAcento($("#q-radar").value), dia = s => s ? new Date(s).toLocaleDateString(en ? "en-GB" : "pt-BR", { timeZone: "America/Sao_Paulo" }) : "";
    const uf = $("#uf-radar").value, r = proms.filter(p => (!uf || /\bBR\b/.test(p.abrangencia) || String(p.abrangencia).includes(uf)) && semAcento(`${p.nome} ${(p.mandatario || {}).nomeFantasia} ${p.numeroCA}`).includes(q));
    por("#s-radar", el("p", t(`${nf(r.length)} de ${nf(proms.length)} promoções. Mostrando até 100.`, `${nf(r.length)} of ${nf(proms.length)} promotions. Showing up to 100.`)),
      tabela(t("Promoções", "Promotions"), [t("Promoção", "Promotion"), t("Empresa", "Company"), t("Modalidade", "Type"), t("Autorização", "Authorisation"), t("Início", "Start"), t("Fim", "End"), t("Situação", "Status")], r.slice(0, 100).map(p => [p.nome, (p.mandatario || {}).nomeFantasia, p.modalidade, p.numeroCA, dia(p.dataInicio), dia(p.dataFim), p.situacao])),
      el("p", t("Estar no cadastro mostra que a promoção foi autorizada. Não diz se o sorteio foi correto. Não estar aqui não prova que falta autorização: confira o ano e o estado.", "Being registered shows the promotion was authorised, not that the draw was right. Absence proves nothing: check year and state."), { class: "nota" }));
  }
  $("#q-radar").oninput = $("#uf-radar").onchange = radar;

  /* direitos */
  const ACH = { divergencia_matematica: ["O número que calculei é diferente", "My number is different"], regra_ausente: ["O regulamento não explica algo", "The rules leave something out"], publicidade_contraditoria: ["O anúncio diz uma coisa e a regra, outra", "The advert and the rules disagree"], sem_resposta: ["A empresa não respondeu", "The company did not reply"], documento_indisponivel: ["Falta um documento", "A document is missing"], elegibilidade: ["Tenho dúvida sobre quem podia ganhar", "I doubt who could win"], sem_autorizacao: ["Não achei a autorização", "I found no authorisation"], premio_nao_entregue: ["Não recebi o prêmio", "I did not get the prize"], dados_pessoais: ["Expuseram dados pessoais", "Personal data was exposed"], nao_conformidade: ["Tenho documentos de que a regra não foi seguida", "I have documents showing the rules were broken"], golpe_ou_falsificacao: ["Pediram dinheiro ou usaram documento falso", "Someone asked for money or used a false document"] };
  let J = null, MIN = null, AV = null;
  function direitos() {
    if (!J) return;
    const s = $("#f-canal").elements.achado, v = s.value; s.replaceChildren(...Object.keys(J.encaminhamento).map(k => new Option(t(...(ACH[k] || [k, k])), k))); if (v) s.value = v;
    $("#aviso-legal").textContent = t(J.aviso, "General information produced by software. It is not legal advice. Details below are in Portuguese."); canal();
    por("#normas", ...J.normas.filter(n => !n.vigencia_fim).map(n => { const d = el("details"); d.append(el("summary", n.nome)); const u = el("ul"); n.pontos.forEach(p => u.append(el("li", p))); const p = el("p"); p.append(el("a", t("Texto oficial", "Official text"), { href: n.url, rel: "noopener noreferrer" }), ` · ${n.situacao}, ${J.conferido_em.split("-").reverse().join("/")}`); d.append(u, p); return d; }));
  }
  function canal() {
    const e = J.encaminhamento[$("#f-canal").elements.achado.value], o = el("ol");
    e.ordem.forEach(k => { const c = J.canais[k], li = el("li"); li.append(c.url ? el("a", c.nome, { href: c.url, rel: "noopener noreferrer" }) : el("strong", c.nome), `: ${c.quando}. ${c.obs}`); if (c.prazo_dias) li.append(` Prazo de resposta: ${c.prazo_dias} dias.`); li.lang = "pt-BR"; o.append(li); });
    por("#s-canal", caixa("", el("p", e.antes, { lang: "pt-BR" }), o)); $("#f-minuta").elements.tipo.value = e.minuta;
  }
  $("#f-canal").onchange = canal; $("#f-canal").onsubmit = e => e.preventDefault();
  $("#f-minuta").onsubmit = ev => {
    ev.preventDefault(); const f = $("#f-minuta").elements, v = { nome: "" }; ["promocao", "certificado", "empresa", "fatos"].forEach(k => { v[k] = f[k].value.trim(); });
    if (!MIN) return;
    const bl = Linguagem.bloqueios(v);
    if (bl.length) {
      const PT = { CPF: "CPF", documento: "documento", cartão: "número de cartão", "e-mail": "e-mail", telefone: "telefone", "nome de ganhador": "nome de ganhador" }, EN = { CPF: "CPF (tax ID)", documento: "ID document", cartão: "card number", "e-mail": "email", telefone: "phone number", "nome de ganhador": "winner's name" };
      const frase = { acusa: x => t(`O texto acusa (“${x}”). Troque por fatos: o que viu, onde e quando.`, `The text accuses (“${x}”). Use facts instead: what you saw, where and when.`), institucional: () => t("A conclusão é sua: não a atribua ao PromoAudit.", "The conclusion is yours: do not attribute it to PromoAudit."), alfabeto: x => t(`Há palavra com letra de outro alfabeto (“${x}”). Escreva de novo.`, `A word uses letters from another alphabet (“${x}”). Type it again.`), pii: x => t(`Retire dado pessoal: ${PT[x]}.`, `Remove personal data: ${EN[x]}.`), longo: () => t("O texto é longo demais. Divida em partes.", "The text is too long. Split it."), padroes: () => t("A conferência do texto não carregou. Recarregue a página.", "The text check did not load. Please reload the page.") };
      const u = el("ul"); bl.forEach(([k, x]) => u.append(el("li", frase[k](x))));
      por("#s-minuta", caixa("alerta", el("p", t("O rascunho ainda não pode ser gerado:", "The draft cannot be created yet:")), u), el("p", t("Nada foi enviado nem apagado. CPF e contato vão nos campos do próprio canal.", "Nothing was sent or deleted. Your ID and contact details go in the channel's own fields."), { class: "nota" }));
      return;
    }
    const txt = MIN[f.tipo.value].replace(/\{(\w+)\}/g, (_, k) => v[k] || `[${k}]`), pre = el("pre", txt, { lang: "pt-BR" }), b = el("button", t("Copiar", "Copy"), { type: "button", class: "botao sec" });
    b.onclick = async () => { try { await navigator.clipboard.writeText(txt); b.textContent = t("Copiado", "Copied"); } catch { const r = document.createRange(); r.selectNodeContents(pre); getSelection().removeAllRanges(); getSelection().addRange(r); } };
    por("#s-minuta", pre, b, el("p", t("Nada foi enviado. Revise e decida se quer mandar.", "Nothing was sent. Review it and decide whether to send it."), { class: "nota" }));
  };

  /* desafios */
  const CONC = { regular: ["Está certo", "It is right"], divergente: ["Está errado, e dá para mostrar", "It is wrong, and it can be shown"], ambiguo: ["O texto permite mais de uma leitura", "The text allows more than one reading"], sem_dados: ["Falta dado para concluir", "Not enough data to conclude"] };
  let D = null;
  const hex = s => Uint8Array.from(s.match(/../g), x => parseInt(x, 16)), norm = s => String(s).normalize("NFKD").replace(/[^\x00-\x7f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  async function abrir(b, resp) {
    const S = crypto.subtle, e = new TextEncoder(), k0 = await S.importKey("raw", e.encode(norm(resp)), "PBKDF2", false, ["deriveBits"]);
    const k = await S.importKey("raw", await S.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: hex(b.sal), iterations: 200000 }, k0, 256), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
    const c = Uint8Array.from(atob(b.texto), x => x.charCodeAt(0)), m = new Uint8Array(c.length + 1); m[0] = 116; m.set(c, 1);
    if (!await S.verify("HMAC", k, hex(b.confere), m)) return null;
    for (let i = 0; i * 32 < c.length; i++) { const n = new Uint8Array(5); n[0] = 102; new DataView(n.buffer).setUint32(1, i); const f = new Uint8Array(await S.sign("HMAC", k, n)); for (let j = 0; j < 32 && i * 32 + j < c.length; j++) c[i * 32 + j] ^= f[j]; }
    return new TextDecoder().decode(c);
  }
  function festa() { if (matchMedia("(prefers-reduced-motion:reduce)").matches) return; const cores = ["#38bdf8", "#4ade80", "#fbbf24", "#f472b6"]; por("#festa", ...Array.from({ length: 40 }, (_, i) => { const x = el("i"); x.style.left = Math.random() * 100 + "vw"; x.style.background = cores[i % 4]; x.style.animationDelay = Math.random() * .6 + "s"; return x; })); setTimeout(() => $("#festa").replaceChildren(), 3500); }
  const Q = Quest.tela({ $, t, el, por, caixa, abrir, festa });
  function placar() { const n = Q.feitos().size; $("#placar").textContent = t(`Resolvidos neste navegador: ${n} de ${D ? D.length : 18}.`, `Solved in this browser: ${n} of ${D ? D.length : 18}.`); }
  function desafios() {
    if (!D) return; placar(); const feitos = Q.feitos();
    const antes = new Map($$("#lista-desafios details").map(x => [x.dataset.id, { aberto: x.open, valores: [...x.querySelectorAll("select,input")].map(c => c.value) }]));
    por("#lista-desafios", ...D.map(d => {
      const x = el("details"), s = el("summary"), f = el("form"), out = el("div", null, { class: "saida", role: "status" }); s.append(`${d.id}. `, el("span", d.titulo, { lang: "pt-BR" }), feitos.has(d.id) ? t(" (resolvido)", " (solved)") : "");
      const l = el("label", t("Sua conclusão", "Your conclusion")), sel = el("select"); Object.entries(CONC).forEach(([k, v]) => sel.append(new Option(t(...v), k))); l.append(sel); f.append(l); let inp = null;
      if (d.pede_numero) { const l2 = el("label", t("Número", "Number")); inp = el("input", null, { autocomplete: "off", required: "" }); l2.append(inp); f.append(l2); }
      const b = el("button", t("Conferir", "Check"), { class: "botao" }); f.append(b);
      f.onsubmit = async ev => { ev.preventDefault(); b.disabled = true; try { const r = await abrir(d.bloco, sel.value + (inp ? inp.value : "")); if (r) { const nova = !Q.feitos().has(d.id), g = await Q.marcarDesafio(d.id, sel.value); placar(); out.replaceChildren(caixa("ok", el("p", t("Certo! 100 pontos.", "Right! 100 points."), { class: "grande" }), el("p", r, { lang: "pt-BR" }), Q.aviso(g))); if (nova) festa(); } else { await Q.errou(d.id); out.replaceChildren(caixa("alerta", el("p", t("Ainda não. Releia o regulamento e tente derrubar a sua conclusão.", "Not yet. Read the rules again and try to prove yourself wrong.")))); } } finally { b.disabled = false; } };
      x.append(s, el("pre", d.texto, { lang: "pt-BR" }), f, out); x.dataset.id = d.id;
      const a = antes.get(String(d.id)); if (a) { x.open = a.aberto; f.querySelectorAll("select,input").forEach((c, i) => { if (a.valores[i] != null) c.value = a.valores[i]; }); }
      return x;
    }));
  }
  $("#apagar").onclick = () => { Q.apagar(); desafios(); $("#apagar").textContent = t("Progresso apagado", "Progress deleted"); };

  /* arquivo */
  async function arquivo() {
    const a = $("#arq").files[0]; if (!a) return;
    const h = [...new Uint8Array(await crypto.subtle.digest("SHA-256", await a.arrayBuffer()))].map(b => b.toString(16).padStart(2, "0")).join(""), e = $("#f-arquivo").elements.esperado.value.trim().toLowerCase();
    por("#s-arquivo", caixa(e ? e === h ? "ok" : "erro" : "", e && el("p", e === h ? t("Igual: o arquivo não mudou.", "Match: the file has not changed.") : t("Diferente: o arquivo não é o mesmo, ou o código foi copiado com erro.", "No match: the file is not the same, or the code was copied wrongly.")), el("pre", h)));
  }
  $("#arq").onchange = arquivo; $("#f-arquivo").oninput = arquivo; $("#f-arquivo").onsubmit = e => e.preventDefault();

  redesenhar.push(() => { if ($("#s-sorteio").firstChild) sorteio(); if ($("#s-desconto").firstChild) desconto(); radar();
    const tipo = $("#f-minuta").elements.tipo.value, tinha = $("#s-minuta").firstChild; direitos(); if (tinha) { $("#f-minuta").elements.tipo.value = tipo; $("#f-minuta").requestSubmit(); }
    desafios(); Q.redesenhar(); arquivo(); if (AV) { por("#avisos", ...(en ? AV.en : AV.pt).map(x => el("li", x))); } });
  idioma(guardar.ler("idioma") === "en"); ir(false);
  Promise.all(["juridico", "minutas", "avisos", "desafios", "linguagem", "quest"].map(n => fetch(`dados/${n}.json`).then(r => { if (!r.ok) throw new Error(n); return r.json(); }))).then(async ([a, b, c, d, l, q]) => { Linguagem.carregar(l); J = a; MIN = b; AV = c; D = d.desafios; await Q.iniciar(q); redesenhar.forEach(f => f()); })
    .catch(() => { ["#s-canal", "#lista-desafios", "#painel"].forEach(s => por(s, caixa("erro", el("p", t("Não consegui carregar esta parte. Recarregue a página.", "This part did not load. Please reload the page."))))); });
})();
