"""A14: paridade exata Python e JavaScript, e regras estáticas do site."""
import json
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from promoaudit import divulgacao
from promoaudit.busca import antes, determinar, prob_nenhum_antes
from promoaudit.precos import desconto_real
from promoaudit.regras import SENTIDOS, ErroRegra, apurar, formatar
from tests.test_nucleo import regra_aleatoria

RAIZ = Path(__file__).resolve().parent.parent
JS = """
const M=require(process.argv[1]);const v=JSON.parse(require('fs').readFileSync(0,'utf8'));
const f=x=>{try{return x()}catch(e){if(e instanceof M.Erro)return 'erro';throw e}};
console.log(JSON.stringify({ap:v.ap.map(([r,b,e])=>f(()=>{const a=M.apurar(r,b);return [a.numero,M.determinar(r,a.valores,e)]})),
an:v.an.map(a=>M.antes(...a)),pr:v.pr.map(a=>M.probNenhumAntes(...a)),ds:v.ds.map(a=>{const d=M.descontoReal(...a);return [d.anunciado,d.real,d.comFrete]})}))
"""


class Portal(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não instalado")
    def test_paridade(self):
        r, ap, esp = random.Random(11), [], []
        for _ in range(3000):
            regra, bil = regra_aleatoria(r), [f"{r.randrange(10**6):06d}" for _ in range(5)]
            e = {formatar(regra, {c["nome"]: r.randint(*c["faixa"]) for c in regra["componentes"]}): r.choice(["elegivel", "cancelado"]) for _ in range(r.randint(0, 9))}
            ap.append([regra, bil, e])
            try:
                a = apurar(regra, bil)
                esp.append([a["numero"], determinar(regra, a["valores"], e)["contemplado"]])
            except ErroRegra:
                esp.append("erro")
        an = [[n, r.randrange(n), r.randrange(n), s, r.choice(["inferior", "superior"]), "_depois_" not in s and r.random() < .5] for _ in range(3000) for n in [r.choice([2, 9, 50, 100000])] for s in [r.choice(SENTIDOS)]]
        pr = [[u, r.randrange(u // 2), r.randint(1, u // 3)] for _ in range(300) for u in [r.choice([100, 5000, 10 ** 6, 10 ** 8])]]
        dinheiro = lambda: f"{r.randint(1, 500000) / 100:.2f}"
        ds = [[dinheiro(), dinheiro(), dinheiro(), "0", dinheiro()] for _ in range(1000)] + [["100", "250", "120", "0", "0"]]
        p = subprocess.run(["node", "-e", JS, str(RAIZ / "portal/js/motor.js")], input=json.dumps({"ap": ap, "an": an, "pr": pr, "ds": ds}), capture_output=True, text=True, encoding="utf-8", check=True)
        j = json.loads(p.stdout)
        self.assertEqual(j["ap"], esp)
        self.assertEqual(j["an"], [antes(*a) for a in an])
        for a, x in zip(pr, j["pr"]):
            self.assertAlmostEqual(x, prob_nenhum_antes(*a), delta=1e-6 + 1e-3 * x, msg=a)
        self.assertEqual(j["ds"], [[d["desconto_anunciado"], d["desconto_real"], d["desconto_real_com_frete"]] for d in (desconto_real(*x) for x in ds)])

    def test_site_nao_carrega_nada_de_fora(self):
        h = (RAIZ / "portal/index.html").read_text(encoding="utf-8")
        self.assertIn("default-src 'none'", h)
        for m in re.finditer(r'<(?:script|link|img|iframe)[^>]+(?:src|href)="([^"]+)"', h):
            self.assertFalse(m[1].startswith("http"), m[1])
        js = (RAIZ / "portal/js/app.js").read_text(encoding="utf-8")
        self.assertNotRegex(js, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(|new Function")
        self.assertEqual(re.findall(r"fetch\(([^)]*)\)", js), ["`dados/${n}.json`"])

    def test_textos_nos_dois_idiomas_e_rodape(self):
        h = (RAIZ / "portal/index.html").read_text(encoding="utf-8")
        self.assertIn(divulgacao.RODAPE_PT, h)
        self.assertIn(divulgacao.RODAPE_EN, h)
        self.assertGreater(h.count("data-en="), 60)

    def test_monta_leve(self):
        import sys
        with tempfile.TemporaryDirectory() as t:
            subprocess.run([sys.executable, str(RAIZ / "scripts/construir_portal.py"), f"{t}/p"], check=True, capture_output=True)
            self.assertLess(sum(p.stat().st_size for p in Path(t, "p").rglob("*") if p.is_file() and p.suffix != ".webm"), 520_000)
            videos = list(Path(t, "p").rglob("*.webm"))  # só descem quando a pessoa aperta o play
            self.assertTrue(len(videos) == 2 and all(v.stat().st_size < 400_000 for v in videos))
            self.assertRegex(Path(t, "p/index.html").read_text(encoding="utf-8"), r'<video id="demo"[^>]*preload="none"')
            self.assertLess(sum(p.stat().st_size for p in Path(t, "p").rglob("*.js")), 150_000)
            for a in ("juridico", "minutas", "avisos", "desafios"):
                json.loads(Path(t, "p", "dados", f"{a}.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
