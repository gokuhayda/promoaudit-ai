/* Espelho da barreira de linguagem. Os padrões vêm de dados/linguagem.json, gerado do Python na montagem.
   A igualdade de decisão com plugin/skills/promoaudit/scripts/promoaudit/linguagem.py é testada em tests/test_linguagem.py. */
(function (raiz) {
  "use strict";
  const MAXIMO = 200000, W = "\\p{L}\\p{N}_";
  const URLS = /\b(?:https?:\/\/|www\.)[^\s<>"'“”]+/gi, ENTRE = "[^\\p{L}\\p{N}]";
  const SOLTAS = /(?<![a-z0-9@$!])(?:[a-z0-9@$!][\W_]{1,3}(?=[a-z0-9@$!](?![a-z0-9@$!]))){3,60}[a-z0-9@$!](?![a-z0-9@$!])/g;
  const CPF = new RegExp(`(?<!\\d)\\d{3}${ENTRE}{0,3}\\d{3}${ENTRE}{0,3}\\d{3}${ENTRE}{0,3}\\d{2}(?!\\d)|(?<!\\d)\\d(?:${ENTRE}{1,2}\\d){10}(?!\\d)`, "gu");
  const CPF_FORMA = /^(?:\d{3}([. /_\-])\d{3}\1\d{3}[\-. /_]\d{2}|\d{3}[. ]\d{3}[. ]\d{3}[- ]?\d{2}|\d{9}-\d{2})$/;
  const ARROBA = /@|[([{]\s?(?:a\s?t|a(?=[)\]}][\p{L}\p{N}_])|arroba|@)\s?[)\]}]|\s(?:arroba|AT)\s/giu;
  const EMAIL = new RegExp(`[${W}.+-]{1,64}\\s?(?:[([{]\\s?(?:a\\s?t|a(?=[)\\]}][${W}])|arroba|@)\\s?[)\\]}]|@|\\s?(?:arroba|at)\\s)\\s?[${W}-]{1,60}(?:\\.[A-Za-z][${W}]{0,30}|\\s?\\.\\s?(?:com|net|org|br)(?![${W}])|\\s?(?:[([{]\\s?(?:d\\s?o\\s?t|ponto|\\.)\\s?[)\\]}]|\\s(?:ponto|dot)\\s)\\s?[A-Za-z][${W}]{0,30}){1,5}`, "iu");
  const DDD = "(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])", INI = `(?<![${W}])`, FIM = `(?![${W}])`;
  const i = p => [...p].map(c => c.toLowerCase() !== c.toUpperCase() ? `[${c.toLowerCase()}${c.toUpperCase()}]` : c).join(""), ou = ps => ps.map(i).join("|");
  const TELEFONE = new RegExp(`(?<!\\d)(?:\\+?55[\\s.-]?)?\\(?\\d{2}\\)?[\\s.-]?(?:9[\\s.-]?)?\\d{4}[\\-\\s.]\\d{4}(?!\\d)(?! \\d{4})|\\(\\d{2}\\)[\\s.-]?9?\\d{8}(?!\\d)|\\+55[\\s.-]?\\d{2}[\\s.-]?\\d{8,9}(?!\\d)|(?<![\\d.,/\\-])${DDD}[\\s.-]?9\\d{8}(?!\\d)|${INI}(?:${ou(["tel", "fone", "telefone", "cel", "celular", "zap", "ligue", "phone"])}|${i("whats")}[${W}]*)${FIM}[^${W}\\n]{0,4}(?:(?:${ou(["é", "número", "para", "is"])}|[nN][ºo°]?)[^${W}]{0,3})?\\d{8,13}(?!\\d)`, "gu");
  const NAO_FONE = new RegExp(`${INI}(?:protocolo|processo|pedido|nota|chave|c[oó]digo|cupom|cupons|bilhetes?|s[eé]rie|n[uú]meros?|certificado|cnpj|cep|nf-?e?)${FIM}[^\\n]{0,14}$`, "iu");
  const DOCUMENTO = new RegExp(`${INI}(?:rg|identidade|cnh|passaporte)${FIM}[^\\d\\n]{0,12}\\d(?:[\\s.\\-]?[\\dXx]){6,11}`, "iu"), CARTAO = /(?<!\d)(?<!\d[ -])\d{4}([ -]?)\d{4}\1\d{4}\1\d{4}(?![ -]?\d)/g;
  const PES = `(?:${i("ganhador")}(?:[aA]|[eE][sS]|[aA][sS]|\\([aA]\\))?|${i("contemplad")}[oaOA][sS]?(?:\\([aA]\\))?|${i("vencedor")}(?:[aA]|[eE][sS]|[aA][sS])?|${i("winner")}[sS]?)`;
  const ADJ = `(?:${i("sortead")}[oaOA][sS]?|${i("premiad")}[oaOA][sS]?)`, PAPEL = new RegExp(`${INI}(${PES}|${ADJ})(?![a-z])`, "gu"), SO_PES = new RegExp(`^${PES}$`, "u");
  const LIGA = `(?:[ \\t]|[:|\\-–—,"'“”*(]|${INI}(?:${ou(["foi", "foram", "é", "era", "was", "is", "were", "a", "o", "senhora", "senhor", "chama-se", "se chama", "nome", "named"])}|${i("sr")}\\.?|${i("sra")}\\.?|${i("dr")}\\.?|${i("dra")}\\.?|${ou(["dona", "seu"])}|[dD][aeoAEO][sS]? [${W}º°]{1,15}|[dD][aeoAEO][sS]? \\d[ºO] [${W}]{1,12})(?![a-zà-ÿ]))*`;
  const PAL = "(?:[A-ZÀ-Ý][a-zà-ÿ]+|[A-ZÀ-Ý]{2,})", INI1 = "[A-ZÀ-Ý]\\.", LIG = "(?:(?:[dD][aeoAEO][sS]?|[eE])[ \\t]+)?", NOME = `((?:${PAL}|${INI1})(?:[ \\t]+${LIG}(?:${PAL}|${INI1})){0,4}[ \\t]+${LIG}${PAL})`;
  const DEPOIS = new RegExp(LIGA + NOME, "yu"), ANTES = new RegExp(NOME + `[ \\t,|"'“”*]+$`, "u");
  const GANHOU = new RegExp(`${INI}(?:${ou(["ganhou", "venceu", "won"])}|${i("levou ")}(?:[oaOA]|[uU][mM][aA]?) |(?:${ou(["foi", "é", "was"])})\\s+(?:[oaOA]\\s+|${i("the")}\\s+)?(?:${ou(["ganhador", "sortead", "contemplad", "vencedor", "premiad", "winner"])}))`, "gu");
  const PREMIO = new RegExp(`${INI}(?:${i("pr")}[eêEÊ]${i("mio")}|${i("ve")}[iíIÍ]${i("culo")}|${ou(["carro", "moto", "casa", "sorteio", "prize", "car"])})${FIM}[^.;\\n]{0,40}?${INI}(?:${ou(["para", "pra", "ao", "à", "to", "com", "de"])})\\s+(?:[oaOA] |${i("sr")}\\.? |${i("sra")}\\.? |${i("dona")} )?${NOME}`, "gu");
  const CPF_PARCIAL = /(?<![\d*xX])[*xX•]{3}[. ]?\d{3}[. ]?\d{3}[- ]?[*xX•]{2}(?![\d*xX])|(?<!\d)\d{3}[. ]\d{3}[. ][*xX•]{3}-?(?:[*xX•]{2}|\d{2})/;
  const BASE64 = /(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{12,400}={0,2}(?![A-Za-z0-9+/=])/g, INTERCALADA = /(?<![a-z0-9])(?:[a-z][0-9]){3,20}[a-z](?![a-z0-9])/g;
  const FALSO_OFICIAL = /\/\/((?:[\p{L}\p{N}_-]+\.)*(?:fraude|golpe|roubo|crime)[\p{L}\p{N}_-]*\.(?:gov|jus|leg|mp)\.br)/iu;
  const BIDI = /[\u202a-\u202e\u2066-\u2069]/;
  let D = null, R = null;
  function carregar(d) {
    D = d; const g = (p, f) => new RegExp(p, f || "");
    R = { ac: g(d.acusacao), ino: g(d.inocentes, "g"), norma: g(d.norma, "g"), contra: g(d.contradiz), prat: g(d.praticou), inst: g(d.institucional), usei: g(d.usei, "g"), fortes: g(d.fortes), inteira: g(`^(?:${d.fortes})$`), dep: g(d.minusculo_depois, "g"), ant: g(d.minusculo_antes, "g"), sob: g(d.sobrenome_depois, "g"), tema: g(d.tema, "g"), quem: g(d.quem_fez), avesso: g(`^(?:${d.avesso})$`), extenso: g(d.cpf_extenso), nao: new Set(d.nao_e_nome), pre: new Set(d.prenomes.split(" ")) };
  }
  const troca = (t, m) => { let r = ""; for (const c of t) r += Object.hasOwn(m, c) ? m[c] : c; return r; };
  const semInvisivel = t => t.replace(/[\p{Cf}\p{Co}]|(?![\n\t\r])\p{Cc}/gu, "");
  const plano = t => troca(troca(troca(semInvisivel(String(t)), D.parecidas).toLowerCase(), D.parecidas).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase(), D.parecidas);
  const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", commat: "@", period: ".", hyphen: "-", sol: "/", num: "#", percnt: "%", lowbar: "_", colon: ":", shy: "", zwnj: "", zwj: "", ZeroWidthSpace: "" };
  const W1252 = () => new TextDecoder("windows-1252");
  function decodificar(t) {
    t = t.replace(/(?:%[0-9a-f]{2})+/gi, m => new TextDecoder().decode(Uint8Array.from(m.slice(1).split("%"), h => parseInt(h, 16))));
    return t.replace(/&#x([0-9a-f]{1,6});?|&#(\d{1,7});?|&([a-z]+);/gi, (m, h, n, e) => { const c = h ? parseInt(h, 16) : n ? Number(n) : null; if (c != null) return c >= 128 && c < 160 ? W1252().decode(Uint8Array.of(c)) : c > 0 && c < 0x110000 && !(c >= 0xd800 && c < 0xe000) ? String.fromCodePoint(c) : ""; return ENT[e] ?? m; });
  }
  const lim = t => troca(semInvisivel(t).normalize("NFKC"), D.digitos);
  function abrir(t) {
    const v = [lim(String(t).replace(/(.)\1{60,}/gu, (m, c) => c.repeat(60)))];
    for (let k = 0; k < 4; k++) { const n = lim(decodificar(v[v.length - 1])); if (n === v[v.length - 1]) break; v.push(n); }
    const u = v[v.length - 1];
    for (const m of (u.match(BASE64) || []).slice(0, 50)) {
      try { const d = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(Uint8Array.from(atob(m.replace(/=+$/, "")), c => c.charCodeAt(0))); if (!/[\p{C}\p{Zl}\p{Zp}]/u.test(d) && /[A-Za-z]{3}/.test(d)) v.push(d); } catch { /* não era base64 */ }
    }
    const s = u.replace(/<!--.{0,300}?-->|<\/?[A-Za-z][^<>]{0,300}>|&#?[\p{L}\p{N}_]{1,31};/gu, "");
    if (s !== u) v.push(s);
    return v;
  }
  function leituras(texto) {
    const r = [], leet = v => v.replace(/[\p{L}\p{N}_@$!|]*[\p{L}\p{N}_@$|]/gu, m => /[a-z]/.test(m) ? troca(m, D.leet) : m);
    for (const t of abrir(texto)) {
      const p = plano(t);
      const junto = p.replace(/(?<=[a-z0-9@$!])[^\p{L}\p{N}_\s@$!,;:()]{1,8}(?=[a-z0-9@$!])|(?<=[a-z])_{1,8}(?=[a-z])/gu, "").replace(/(?<=[a-z])-[ \t]{0,8}\n\s{0,8}(?=[a-z])/g, "");
      const solto = p.replace(SOLTAS, m => m.replace(/[^a-z0-9@$!]/g, "")), base = [p, junto, solto, p.replace(INTERCALADA, m => m.replace(/[0-9]/g, ""))];
      r.push(...base, ...base.map(leet), ...[p, junto].map(v => v.replace(/([a-z])\1{2,}/g, "$1")));
    }
    return [...new Set(r)];
  }
  function oficial(u) { try { const x = new URL(u.includes("://") ? u : "https://" + u); return !x.username && /^[\x00-\x7f]+$/.test(u.replace(/^https?:\/\//i, "").split(/[/?#]/)[0]) && D.oficiais.some(s => x.hostname.replace(/\.$/, "").endsWith(s)); } catch { return false; } }
  function tirarRessalvas(v) {
    const frase = (t, a, b) => { const ini = Math.max(...[".", ";", "\n", "!", "?"].map(x => a ? t.lastIndexOf(x, a - 1) : -1)) + 1, fins = [".", ";", "\n", "!", "?"].map(x => t.indexOf(x, b)).filter(k => k >= 0); return [t.slice(ini, a), t.slice(b, fins.length ? Math.min(...fins) : t.length).slice(0, 400)]; };
    const x = v.replace(R.ino, (m, ...a) => { const p = a[a.length - 2]; return R.contra.test(frase(v, p, p + m.length)[1]) ? m : " . "; });
    return x.replace(R.norma, (m, ...a) => { const p = a[a.length - 2]; return R.prat.test(frase(x, p, p + m.length).join(" ")) ? m : " . "; });
  }
  const abreUrl = t => t.replace(/(?:%[0-9a-f]{2})+/gi, m => new TextDecoder().decode(Uint8Array.from(m.slice(1).split("%"), h => parseInt(h, 16))));
  function soOCaminho(m) {
    if (!oficial(m)) return m;
    const c = plano(abreUrl(abreUrl(m.replace(/^(?:https?:\/\/)?[^/?#]*/i, "")))).replace(/[-_/+.?=&#%]+/g, " ");
    return " . " + (R.quem.test(c) ? c : c.replace(R.tema, " ")) + " . ";
  }
  function acusacao(texto) {
    texto = String(texto); const f = FALSO_OFICIAL.exec(texto); if (f) return f[1];
    texto = texto.replace(URLS, soOCaminho);
    for (const v of leituras(texto)) {
      const limpo = tirarRessalvas(v), m = R.ac.exec(limpo);
      if (m) return m[0].trim();
      const ps = limpo.match(/[a-z]+/g) || [];
      for (let a = 0; a < ps.length; a++) { let j = ps[a]; for (let k = 1; k < 4; k++) { if (a + k >= ps.length || j.length + ps[a + k].length > 16) break; j += ps[a + k]; if (R.inteira.test(j)) return j; } if (ps[a].length >= 6 && R.avesso.test(ps[a])) return [...ps[a]].reverse().join(""); }
      for (const s of v.match(SOLTAS) || []) { const x = R.fortes.exec(troca(s, D.leet).replace(/[^a-z]/g, "")); if (x) return x[0]; }
      for (const s of v.match(URLS) || []) { const x = R.fortes.exec(s.slice(0, 2000).replace(/[^a-z]/g, "")); if (x) return x[0]; }
    }
    return null;
  }
  const institucional = t => leituras(t).some(v => v.split(/[\n\r]/).some(l => /promo.{0,3}audit/.test(l) && R.inst.test(l.replace(/[*_`|"“”#>~]+/g, " ").replace(/\s+/g, " ").replace(R.usei, " . "))));
  function alfabetos(t) {
    if (BIDI.test(t) || BIDI.test(decodificar(t))) return "sinal que inverte a leitura";
    for (const p of semInvisivel(String(t)).normalize("NFKD").match(/[\p{L}\p{N}_]+/gu) || []) {
      const ls = [...p].filter(c => /\p{L}/u.test(c) && c !== "ª" && c !== "º"), fora = ls.filter(c => !/\p{Script=Latin}/u.test(c)).length;
      if (fora && (fora < ls.length || [...p].length > 1)) return p.slice(0, 40);
    }
    return null;
  }
  function cpfValido(t) { const d = t.replace(/\D/g, "").split("").map(Number); if (d.length !== 11 || new Set(d).size === 1) return false; return [9, 10].every(n => d[n] === d.slice(0, n).reduce((s, x, k) => s + x * (n + 1 - k), 0) * 10 % 11 % 10); }
  function temCpf(t) {
    if (CPF_PARCIAL.test(t) || R.extenso.test(plano(t))) return true;
    let u = t; for (const [l, n] of [["oO", "0"], ["lI", "1"], ["sS", "5"], ["bB", "8"]]) u = u.replace(new RegExp(`(?<=[\\d.\\-/])[${l}](?=[\\d.\\-/]|[^${W}]|$)`, "gu"), n);
    for (const v of [t, u]) {
      CPF.lastIndex = 0; let m;
      while ((m = CPF.exec(v))) { if (cpfValido(m[0]) || CPF_FORMA.test(m[0])) return true; CPF.lastIndex = m.index + 1; }
      if (/\bcpf\b[^\d\n]{0,15}\d(?:[^\da-z\n]{0,3}\d){10}(?!\d)/i.test(v)) return true;
    }
    return false;
  }
  const luhn = t => t.replace(/\D/g, "").split("").reverse().reduce((s, c, k) => { let x = Number(c); if (k % 2) { x *= 2; if (x > 9) x -= 9; } return s + x; }, 0) % 10 === 0;
  const email = t => [...t.matchAll(ARROBA)].some(m => EMAIL.test(t.slice(Math.max(0, m.index - 70), m.index + m[0].length + 220)));
  const telefone = t => [...t.matchAll(TELEFONE)].some(m => "(+".includes(m[0][0]) || !NAO_FONE.test(t.slice(Math.max(0, m.index - 40), m.index)));
  const eNome = n => { const ps = n.split(/\s+/).map(plano).filter(p => !["a", "o", "os", "as", "e", "da", "de", "do", "das", "dos"].includes(p)); return ps.length > 0 && !ps.some(p => R.nao.has(p)); };
  const pre = n => R.pre.has(plano(n.split(/\s+/)[0]));
  function nome(t) {
    for (const m of t.matchAll(PAPEL)) { const a = m.index + m[0].length; DEPOIS.lastIndex = 0; const n = DEPOIS.exec(t.slice(a, a + 200)); if (n && eNome(n[1]) && (SO_PES.test(m[1]) || pre(n[1]))) return true; }
    for (const m of t.matchAll(GANHOU)) { const n = ANTES.exec(t.slice(Math.max(0, m.index - 160), m.index)); if (n && eNome(n[1])) return true; }
    for (const m of t.matchAll(PREMIO)) if (pre(m[1])) return true;
    const p = plano(t); R.dep.lastIndex = R.ant.lastIndex = R.sob.lastIndex = 0; return R.dep.test(p) || R.ant.test(p) || R.sob.test(p);
  }
  function dadosPessoais(t) { const vs = abrir(t), r = [], x = (n, f) => { if (vs.some(f)) r.push(n); }; x("CPF", temCpf); x("documento", v => DOCUMENTO.test(v)); x("cartão", v => (v.match(CARTAO) || []).some(luhn)); x("e-mail", email); x("telefone", telefone); x("nome de ganhador", nome); return r; }
  /* Códigos: acusa, institucional, alfabeto, pii, longo. Sem os padrões carregados, nada sai. */
  function bloqueios(campos) {
    if (!R) return [["padroes", ""]];
    const vs = Object.values(campos).filter(Boolean).map(String), linhas = vs.join("\n"), junto = vs.join(" ");
    if (linhas.length > MAXIMO) return [["longo", ""]];
    const b = [], a = acusacao(linhas) || acusacao(junto), m = alfabetos(linhas);
    if (a) b.push(["acusa", a]);
    if (institucional(linhas) || institucional(junto)) b.push(["institucional", ""]);
    if (m) b.push(["alfabeto", m]);
    [...new Set([...dadosPessoais(linhas), ...dadosPessoais(junto).filter(x => x === "CPF")])].forEach(x => b.push(["pii", x]));
    return b;
  }
  raiz.Linguagem = { carregar, bloqueios };
  if (typeof module !== "undefined") module.exports = raiz.Linguagem;
})(typeof window === "undefined" ? {} : window);
