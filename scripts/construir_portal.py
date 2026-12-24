"""Monta o site estático em dist/portal a partir de portal/, marca/ e dos dados do pacote."""
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "plugin/skills/promoaudit/scripts"))

from promoaudit import desafios, divulgacao, jogo, juridico, linguagem  # noqa: E402


def construir(destino):
    destino = Path(destino)
    if destino.exists():
        shutil.rmtree(destino)
    shutil.copytree(RAIZ / "portal", destino)
    (destino / "dados").mkdir(exist_ok=True)
    (destino / "img").mkdir(exist_ok=True)
    minutas = {p.stem: p.read_text(encoding="utf-8") for p in sorted((RAIZ / "plugin/skills/promoaudit/scripts/promoaudit/dados/minutas").glob("*.md"))}
    avisos = {"pt": divulgacao.AVISO_PT, "en": divulgacao.AVISO_EN, "rodape_pt": divulgacao.RODAPE_PT, "rodape_en": divulgacao.RODAPE_EN}
    for nome, d in (("juridico", juridico.dados()), ("minutas", minutas), ("avisos", avisos), ("desafios", desafios.carregar()), ("linguagem", linguagem.padroes_js()), ("quest", jogo.dados())):
        (destino / "dados" / f"{nome}.json").write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for a in ("logo.svg", "favicon.ico", "apple-touch-icon.png", "card.png"):
        shutil.copyfile(RAIZ / "marca" / a, destino / "img" / a)
    for a in [*(RAIZ / "marca").glob("*-??-claro.svg"), *(RAIZ / "marca").glob("*-??-escuro.svg"), *(RAIZ / "marca/demo").glob("*.webm"), *(RAIZ / "marca/demo").glob("demo-??.png")]:
        shutil.copyfile(a, destino / "img" / a.name)
    shutil.copytree(RAIZ / "marca/quest", destino / "img/quest", ignore=shutil.ignore_patterns("*.png"))
    (destino / ".nojekyll").write_bytes(b"")
    return destino


if __name__ == "__main__":
    print(construir(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "dist" / "portal"))
