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
    R = { ac: g(d.acusacao), ino: g(d.inocentes, "g"), norma: g(d.norma, "g"), contra: g(d.contradiz), prat: g(d.praticou), inst: g(d.institucional), usei: g(d.usei, "g"), longe: d.longe.map((p, k) => g(p, k < 2 ? "g" : "")), paginas: new Set(d.paginas), fortes: g(d.fortes), inteira: g(`^(?:${d.fortes})$`), dep: g(d.minusculo_depois, "g"), ant: g(d.minusculo_antes, "g"), sob: g(d.sobrenome_depois, "g"), tema: g(d.tema, "g"), quem: g(d.quem_fez), rot: g(d.rotulo), gen: g(d.generico), genG: g(d.generico, "g"), genT: g(`^(?:${d.generico})$`), nor: g(d.normativo), norG: g(d.normativo, "g"), dito: g(d.dito_de), geral: new Set(d.norma_palavras), srv: g(d.servidor_acusa), srvTema: g(`^(?:${d.servidor_tema})$`), avesso: g(`^(?:${d.avesso})$`), extenso: g(d.cpf_extenso), nao: new Set(d.nao_e_nome), pre: new Set(d.prenomes.split(" ")) };
  }
  const troca = (t, m) => { let r = ""; for (const c of t) r += Object.hasOwn(m, c) ? m[c] : c; return r; };
  const semInvisivel = t => t.replace(/[\p{Cf}\p{Co}]|(?![\n\t\r])\p{Cc}/gu, "");
  const plano = t => troca(troca(troca(semInvisivel(String(t)), D.parecidas).toLowerCase(), D.parecidas).normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase(), D.parecidas);
  /* Mesmo algoritmo de html.unescape, com a tabela HTML5 inteira: entidade sem ponto e vírgula também vale. */
  const C1 = { 0: "\ufffd", 13: "\r", 128: "€", 129: "\x81", 130: "‚", 131: "ƒ", 132: "„", 133: "…", 134: "†", 135: "‡", 136: "ˆ", 137: "‰", 138: "Š", 139: "‹", 140: "Œ", 141: "\x8d", 142: "Ž", 143: "\x8f", 144: "\x90", 145: "‘", 146: "’", 147: "“", 148: "”", 149: "•", 150: "–", 151: "—", 152: "˜", 153: "™", 154: "š", 155: "›", 156: "œ", 157: "\x9d", 158: "ž", 159: "Ÿ" };
  const invalido = n => (n >= 1 && n <= 8) || n === 11 || (n >= 14 && n <= 31) || (n >= 127 && n <= 159) || (n >= 0xfdd0 && n <= 0xfdef) || (n & 0xfffe) === 0xfffe;
  function entidade(m, s) {
    if (s[0] === "#") {
      const n = /^#x/i.test(s) ? parseInt(s.slice(2).replace(";", ""), 16) : parseInt(s.slice(1).replace(";", ""), 10);
      if (Object.hasOwn(C1, n)) return C1[n];
      return n >= 0xd800 && n <= 0xdfff || n > 0x10ffff ? "\ufffd" : invalido(n) ? "" : String.fromCodePoint(n);
    }
    if (Object.hasOwn(D.entidades, s)) return D.entidades[s];
    for (let k = s.length - 1; k > 1; k--) if (Object.hasOwn(D.entidades, s.slice(0, k))) return D.entidades[s.slice(0, k)] + s.slice(k);
    return m;
  }
  function decodificar(t) {
    t = t.replace(/(?:%[0-9a-f]{2})+/gi, m => new TextDecoder().decode(Uint8Array.from(m.slice(1).split("%"), h => parseInt(h, 16))));
    return t.replace(/&(#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)/g, entidade);
  }
  const lim = t => troca(troca(semInvisivel(t), D.digitos).normalize("NFKC"), D.digitos);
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
      const p = plano(t), a1 = plano(t.replace(/(?<=[a-zà-öø-ÿ])(?=[A-ZÀ-ÖØ-Ý])|(?<=[A-ZÀ-ÖØ-Ý])(?=[A-ZÀ-ÖØ-Ý][a-zà-öø-ÿ])/g, " ")).replaceAll("_", " "), partes = [a1, a1.replace(/(?<=[a-z])[0-9]{1,3}(?=[a-z])/g, " ")];
      const junto = p.replace(/(?<=[a-z0-9@$!])[^\p{L}\p{N}_\s@$!,;:()]{1,8}(?=[a-z0-9@$!])|(?<=[a-z])_{1,8}(?=[a-z])/gu, "").replace(/(?<=[a-z])-[ \t]{0,8}\n\s{0,8}(?=[a-z])/g, "");
      const solto = p.replace(SOLTAS, m => m.replace(/[^a-z0-9@$!]/g, "")), base = [p, junto, solto, p.replace(INTERCALADA, m => m.replace(/[0-9]/g, ""))];
      r.push(...base, ...base.map(leet), ...[p, junto].map(v => v.replace(/([a-z])\1{2,}/g, "$1")), ...partes, ...partes.map(leet));
    }
    return [...new Set(r)];
  }
  function oficial(u) { try { const x = new URL(u.includes("://") ? u : "https://" + u); return !x.username && /^[\x00-\x7f]+$/.test(u.replace(/^https?:\/\//i, "").split(/[/?#]/)[0]) && D.oficiais.some(s => x.hostname.replace(/\.$/, "").endsWith(s)); } catch { return false; } }
  function tirarRessalvas(v) {
    const frase = (t, a, b) => { const ini = Math.max(...[".", ";", "\n", "!", "?"].map(x => a ? t.lastIndexOf(x, a - 1) : -1)) + 1, fins = [".", ";", "\n", "!", "?"].map(x => t.indexOf(x, b)).filter(k => k >= 0); return [t.slice(ini, a), t.slice(b, fins.length ? Math.min(...fins) : t.length).slice(0, 400)]; };
    const x = v.replace(R.ino, (m, ...a) => { const p = a[a.length - 2]; return R.contra.test(frase(v, p, p + m.length)[1]) || R.rot.test(m) ? m : " . "; });
    return x.replace(R.norma, (m, ...a) => { const p = a[a.length - 2]; return normaGeral(m, ...frase(x, p, p + m.length)) ? " . " : m; });
  }
  function normaGeral(trecho, antes, depois) {
    if (R.prat.test(antes + " " + depois) || R.rot.test(trecho)) return false;
    const m = R.nor.exec(trecho);
    if (m && R.ac.test(trecho.slice(0, m.index))) return false;
    const meio = m ? trecho.slice(m.index + m[0].length) : trecho, d = m && m[0].endsWith("que") ? R.dito.exec(meio) : null;
    if (d && !R.gen.test(meio.slice(0, d.index))) return false;
    const soltas = (meio.replace(R.norG, " ").replace(R.genG, " ").match(/\p{L}+/gu) || []).some(p => !R.geral.has(p));
    const alvo = /^\w* (?:d[aeo]s?|n[ao]s?|pel[ao]s?) (?:(?:uma?|ess[ea]|est[ea]|sua?) )?([a-z]+)/.exec(depois);
    return !soltas && !(alvo && !R.geral.has(alvo[1]) && !R.genT.test(alvo[1]));
  }
  const abreUrl = t => t.replace(/(?:%[0-9a-f]{2})+/gi, m => new TextDecoder().decode(Uint8Array.from(m.slice(1).split("%"), h => parseInt(h, 16))));
  function soOCaminho(m) {
    if (!oficial(m)) return m;
    let s = /^(?:https?:\/\/)?([^/?#]*)/i.exec(m), casa = plano(s[1].replace(/^www\.|:\d+$|(\.(gov|jus|mp|leg))?\.br\.?$/gi, ""));
    const colado = casa.split(/[-_.]+/).filter(x => R.srv.test(x) && !R.srvTema.test(x)).map(x => R.srv.exec(x)[0]);
    casa = (casa + " " + colado.join(" ")).replace(/[-_.:@]+/g, " ");
    const c = plano(abreUrl(abreUrl(m.slice(s[0].length)))).replace(/[-_/+.?=&#%]+/g, " ");
    const limpo = c.replace(R.tema, " "), sobra = (limpo.match(/[\p{L}\p{N}]+/gu) || []).some(p => !R.paginas.has(p) && !/^\d{1,8}$/.test(p));
    return " . " + casa.replace(R.tema, " ") + " . " + (sobra || R.quem.test(c) ? c : limpo) + " . ";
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
  const corrido = l => l.replace(/[*_`|"“”#>~]+/g, " ").replace(/\s+/g, " ").replace(R.usei, " . ");
  function longe(l) {
    const [marca, verbo, outro, forma, passiva, frase] = R.longe;
    for (const f of l.split(frase)) {
      if (passiva.test(f)) return true;
      for (const m of f.matchAll(marca)) {
        const fim = f.slice(m.index + m[0].length, m.index + m[0].length + D.janela);
        if (/^ (nao|does not|did not) (?!so |apenas |somente |only )/.test(fim)) continue;
        for (const x of fim.matchAll(verbo)) if (!forma.test(x[0]) && !outro.test(fim.slice(0, x.index))) return true;
      }
    }
    return false;
  }
  const institucional = t => leituras(t).some(v => {
    if (!/promo.{0,3}audit/.test(v)) return false;
    const u = v.replace(/\r\n?|[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]/g, "\n");
    return [...u.split("\n"), ...u.split(/\n\s*\n|\n(?=\s*(?:[-*#>|+•]|\d{1,3}[.)] ))/)].map(corrido).some(l => R.inst.test(l) || longe(l)) || R.longe[6].test(corrido(v).replace(/[-•+]+(?=\s)|\s+/g, " ").replaceAll("  ", " "));
  });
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
