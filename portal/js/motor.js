/* Espelho do motor em JavaScript puro. A igualdade com o Python é testada em tests/test_portal.py. */
(function (raiz) {
  "use strict";
  class Erro extends Error {}
  const larg = c => c.largura || c.digitos.length;
  const zeros = (v, n) => String(v).padStart(n, "0");
  function apurar(regra, bilhetes) {
    if (!bilhetes.length || bilhetes.some(b => !/^[0-9]{5,6}$/.test(b))) throw new Erro("bilhete");
    const valores = {}, passos = [];
    for (const c of regra.componentes) {
      let bruto = "";
      for (const d of c.digitos) {
        const b = bilhetes[d.premio - 1];
        if (!b || d.posicao > b.length) throw new Erro("digito");
        bruto += b[b.length - d.posicao];
      }
      let v = Number(bruto);
      const [lo, hi] = c.faixa, n = hi - lo + 1, aj = c.ajuste || "nenhum";
      let voltas = 0;
      if (aj !== "nenhum" && v > hi) { voltas = Math.ceil((v - hi) / n); v -= voltas * n; }
      else if (aj === "somar_ou_subtrair_ate_caber" && v < lo) { voltas = Math.floor((v - lo) / n); v -= voltas * n; }
      if (v < lo || v > hi) throw new Erro("faixa");
      valores[c.nome] = v;
      passos.push({ nome: c.nome, bruto, voltas, final: zeros(v, larg(c)) });
    }
    return { valores, numero: formatar(regra, valores), passos };
  }
  const formatar = (r, v) => r.componentes.map(c => zeros(v[c.nome], larg(c))).join(".");
  function lerNumero(regra, texto) {
    const d = String(texto).replace(/[.\-/ ]/g, ""), total = regra.componentes.reduce((s, c) => s + larg(c), 0);
    if (!/^[0-9]+$/.test(d) || d.length !== total) throw new Erro("numero");
    const v = {}; let i = 0;
    for (const c of regra.componentes) {
      v[c.nome] = Number(d.slice(i, i += larg(c)));
      if (v[c.nome] < c.faixa[0] || v[c.nome] > c.faixa[1]) throw new Erro("numero");
    }
    return v;
  }
  function antes(n, i0, alvo, s, primeiro, circular) {
    primeiro = primeiro || "inferior";
    if (circular && s.includes("_depois_")) throw new Erro("busca");
    if (alvo === i0) return 0;
    if (circular) {
      const inf = ((i0 - alvo) % n + n) % n, sup = ((alvo - i0) % n + n) % n;
      if (s !== "alternado") return s === "inferior" ? inf : sup;
      const d = Math.min(inf, sup);
      return 1 + 2 * (d - 1) + (inf !== sup && (inf < sup ? "inferior" : "superior") !== primeiro ? 1 : 0);
    }
    const d = Math.abs(alvo - i0), lado = alvo < i0 ? "inferior" : "superior";
    if (s === "superior_depois_inferior") return lado === "superior" ? d : n - 1 - alvo;
    if (s === "inferior_depois_superior") return lado === "inferior" ? d : alvo;
    if (s !== "alternado") return lado === s ? d : null;
    const ab = i0, ac = n - 1 - i0;
    let t = 1 + Math.min(d - 1, ab) + Math.min(d - 1, ac);
    if (lado !== primeiro && d <= (primeiro === "inferior" ? ab : ac)) t += 1;
    return t;
  }
  const tam = c => c.faixa[1] - c.faixa[0] + 1;
  const universo = r => r.componentes.reduce((t, c) => t * tam(c), 1);
  const indice = (r, v) => r.componentes.reduce((i, c) => i * tam(c) + v[c.nome] - c.faixa[0], 0);
  function posicoesAntes(r, base, alvo, b) {
    if (b.unidade === "numero") return antes(universo(r), indice(r, base), indice(r, alvo), b.sentido, b.primeiro, b.circular);
    if (r.componentes.some(c => c.nome !== b.unidade && base[c.nome] !== alvo[c.nome])) return null;
    const c = r.componentes.find(x => x.nome === b.unidade), lo = c.faixa[0];
    return antes(tam(c), base[c.nome] - lo, alvo[c.nome] - lo, b.sentido, b.primeiro, b.circular);
  }
  function determinar(r, base, estados) {
    const ref = formatar(r, base), sit = estados[ref] || "nao_distribuido";
    if (sit === "elegivel") return ref;
    const b = sit === "nao_distribuido" ? r.busca : r.busca_desclassificado;
    if (!b) return null;
    let m = null;
    for (const [num, e] of Object.entries(estados)) {
      if (e !== "elegivel") continue;
      const p = posicoesAntes(r, base, lerNumero(r, num), b);
      if (p && (!m || p < m[0])) m = [p, num];
    }
    return m && m[1];
  }
  const G = [676.5203681218851, -1259.1392167224028, 771.32342877765313, -176.61502916214059, 12.507343278686905, -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7];
  function lnGama(x) { x -= 1; let a = 0.99999999999980993; G.forEach((g, i) => { a += g / (x + i + 1); }); const t = x + 7.5; return 0.5 * Math.log(2 * Math.PI) + (x + 0.5) * Math.log(t) - t + Math.log(a); }
  /* Chance de nenhuma das `a` posições anteriores ter sido distribuída, dado que o alvo foi. */
  function probNenhumAntes(u, a, n) {
    const o = u - 1, l = o - a, k = n - 1;
    if (n < 1 || k > o) return null;
    if (!a || !k) return 1;
    if (k > l) return 0;
    if (Math.min(a, k) <= 200000) { let s = 0; const m = Math.min(a, k), w = Math.max(a, k); for (let i = 0; i < m; i++) s += Math.log1p(-w / (o - i)); return Math.min(1, Math.exp(s)); }
    return Math.min(1, Math.exp(lnGama(l + 1) - lnGama(l - k + 1) - lnGama(o + 1) + lnGama(o - k + 1)));
  }
  function centavos(t) {
    t = String(t).replace("R$", "").trim();
    if (t.includes(",") || /^[1-9]\d{0,2}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, "").replace(",", ".");
    if (!/^\d{1,9}(\.\d{1,2})?$/.test(t)) throw new Erro("valor");
    const [a, b = ""] = t.split(".");
    return Number(a) * 100 + Number(b.padEnd(2, "0"));
  }
  function descontoReal(hab, anu, pro, f0, f1) {
    const [h, a, p, x, y] = [hab, anu, pro, f0 || 0, f1 || 0].map(centavos);
    if (!h || !a) throw new Erro("valor");
    const r = (n, d) => { const q = Math.abs(n) * 1000, k = q % d, i = (q - k) / d; return Math.sign(n) * (2 * k > d || (2 * k === d && i % 2) ? i + 1 : i) / 10 || 0; };
    return { anunciado: r(a - p, a), real: r(h - p, h), comFrete: r(h + x - p - y, h + x), economia: h + x - p - y };
  }
  raiz.Motor = { apurar, formatar, lerNumero, antes, posicoesAntes, determinar, universo, probNenhumAntes, centavos, descontoReal, Erro };
  if (typeof module !== "undefined") module.exports = raiz.Motor;
})(typeof window === "undefined" ? {} : window);
