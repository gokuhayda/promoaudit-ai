"""Gera os artefatos da versão em dist/release, com lista de componentes e hashes. Não publica nada.

  python scripts/empacotar.py        (precisa do pacote `build`)
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "plugin/skills/promoaudit/scripts"), str(RAIZ / "scripts")]
from construir_portal import construir  # noqa: E402
from promoaudit import __version__ as V  # noqa: E402

DATA = (2026, 1, 1, 0, 0, 0)
FORA = {"__pycache__", ".DS_Store"}
P = RAIZ / "plugin"
# Lista fechada: arquivo fora dela derruba o empacotamento.
PLUGIN = [".claude-plugin", ".codex-plugin", "plugin.json", "mcp.json", "mcp_config.json", "rules", "gemini-extension.json", "GEMINI.md", "skills", "servidor.py", "servidor.py.lock", "README.md", "LICENSE"]
EXTRAS = ["docs/politicas", "README.en.md", "SECURITY.md"]


def arquivos(p):
    return [p] if p.is_file() else sorted(x for x in p.rglob("*") if x.is_file() and not FORA & set(x.parts) and x.suffix != ".pyc" and not any(y.endswith(".egg-info") for y in x.parts))


def zipar(destino, itens):
    """Zip reprodutível: ordem, data e permissões fixas."""
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for nome, dados in sorted(itens.items()):
            i = zipfile.ZipInfo(nome, DATA)
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(i, dados)


def ligar(itens, prefixo="promoaudit/"):
    """Links relativos para arquivos que não vão no zip passam a apontar para o repositório."""
    import re
    base = "https://github.com/gokuhayda/promoaudit-ai/blob/main/"
    for nome in [n for n in itens if n.endswith(".md")]:
        pasta = Path(nome).parent

        def troca(m):
            alvo = m[2].split("#")[0]
            if re.match(r"[a-z]+:|#", m[2]) or not alvo:
                return m[0]
            caminho = Path(*[p for p in (pasta / alvo).parts])
            partes = []
            for p in caminho.parts:
                partes = partes[:-1] if p == ".." else partes + [p]
            alvo_zip = "/".join(partes)
            if alvo_zip in itens or any(k.startswith(alvo_zip.rstrip("/") + "/") for k in itens):
                return m[0]
            return f"{m[1]}{base}{alvo_zip.removeprefix(prefixo)}{m[3]}"
        itens[nome] = re.sub(r"(\]\(|(?:src|href)=\")([^)\"\s]+)([)\"])", troca, itens[nome].decode()).encode()
    return itens


def coletar(caminhos, prefixo="", base=None):
    base = base or P
    return {prefixo + a.relative_to(base).as_posix(): a.read_bytes() for c in caminhos for a in arquivos(base / c)}


def conferir_plugin():
    sobra = sorted(x.name for x in P.iterdir() if x.name not in PLUGIN and x.name not in FORA)
    if sobra:
        raise SystemExit(f"arquivos não previstos em plugin/: {sobra}")


def travadas():
    """[(nome, versão)] do arquivo de versões exatas do servidor."""
    import re
    return re.findall(r'(?m)^name = "([^"]+)"\nversion = "([^"]+)"', (P / "servidor.py.lock").read_text(encoding="utf-8"))


def opcionais():
    """[(nome, versão)] dos extras de mídia e fala, só o que o servidor já não traz."""
    ja = {n for n, _ in travadas()}
    ls = [l.split("==") for l in (RAIZ / "scripts/opcionais.txt").read_text(encoding="utf-8").splitlines() if "==" in l]
    return [(n, v) for n, v in ls if n not in ja]


def skill_unica():
    """Uma skill só, com as demais como referência e o motor junto. Para agentes que aceitam skill e não plugin."""
    s = {f"promoaudit/{k}": v for k, v in coletar(["scripts"], base=P / "skills/promoaudit").items() if not k.endswith("mcp_servidor.py")}
    t = (P / "skills/promoaudit/SKILL.md").read_text(encoding="utf-8")
    for p in sorted((P / "skills").glob("*/SKILL.md")):
        n = p.parent.name
        if n != "promoaudit":
            t = t.replace(f"`{n}`", f"`references/{n}.md`")
            s[f"promoaudit/references/{n}.md"] = p.read_text(encoding="utf-8").split("\n---\n", 1)[1].lstrip().encode()
    s["promoaudit/SKILL.md"], s["promoaudit/LICENSE"] = t.encode(), (RAIZ / "LICENSE").read_bytes()
    s.update({"promoaudit/references/politicas/" + Path(k).name: v for k, v in coletar(["docs/politicas"], base=RAIZ).items()})
    return s


def so_skills():
    """Plugin sem servidor, com uma skill que leva o motor: é o que o portal da OpenAI aceita sem servidor remoto."""
    m = json.loads((P / "plugin.json").read_text(encoding="utf-8"))
    m["extensions"]["com.openai"]["interface"] |= {"logo": "./assets/icon.png", "composerIcon": "./assets/icon.png"}  # o portal exige ícone
    return {"plugin.json": (json.dumps(m, ensure_ascii=False, indent=2) + "\n").encode(), "LICENSE": (RAIZ / "LICENSE").read_bytes(), "README.md": (P / "README.md").read_bytes(), "assets/icon.png": (P / ".claude-plugin/icon.png").read_bytes()} | {f"skills/{k}": v for k, v in skill_unica().items()}


def mcpb():
    p = json.loads((P / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    m = {"manifest_version": "0.4", "name": "promoaudit", "display_name": "PromoAudit AI", "version": p["version"], "description": p["description"], "author": p["author"],
         "homepage": p["homepage"], "license": "MIT", "icon": "icon.png", "keywords": p["keywords"],
         "server": {"type": "uv", "entry_point": "servidor.py", "mcp_config": {"command": "uv", "args": ["run", "--frozen", "--script", "${__dirname}/servidor.py"], "env": {"PROMOAUDIT_PASTA": "${user_config.pasta}"}}},
         "user_config": {"pasta": {"type": "directory", "title": "Pasta de trabalho", "description": "Onde ficam regulamentos, relatórios e a base local. O servidor só lê e grava aqui.", "required": True, "default": "${HOME}/Documents"}},
         "compatibility": {"platforms": ["darwin", "win32", "linux"], "runtimes": {"python": ">=3.11"}}}
    return coletar(["skills/promoaudit/scripts", "servidor.py", "servidor.py.lock"]) | {"manifest.json": json.dumps(m, ensure_ascii=False, indent=2).encode(), "icon.png": (RAIZ / "marca/logo-512.png").read_bytes(), "LICENSE": (RAIZ / "LICENSE").read_bytes()}


def sbom(saida):
    lic = json.loads((RAIZ / "scripts/licencas.json").read_text(encoding="utf-8"))
    comp = [{"type": "library", "name": n, "version": v, "scope": "optional", "purl": f"pkg:pypi/{n}@{v}", **({"licenses": [{"expression": lic[n]}]} if n in lic else {"properties": [{"name": "promoaudit:licenca", "value": "não conferida: só entra em outro sistema"}, *extra]} if extra or n not in lic else {})} for n, v, extra in [(n, v, []) for n, v in travadas()] + [(n, v, [{"name": "promoaudit:extra", "value": "midia ou fala"}]) for n, v in opcionais()]]
    d = {"bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1, "metadata": {"component": {"type": "application", "name": "promoaudit-ai", "version": V, "licenses": [{"license": {"id": "MIT"}}]}}, "components": comp}
    (saida / "sbom.cdx.json").write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    conferir_plugin()
    saida, candidatos = RAIZ / "dist/release", RAIZ / "dist/candidatos"
    shutil.rmtree(candidatos, ignore_errors=True)
    candidatos.mkdir(parents=True)
    shutil.rmtree(saida, ignore_errors=True)
    saida.mkdir(parents=True)
    with tempfile.TemporaryDirectory() as t:
        copia = Path(t) / "src"
        shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns("dist", ".git", "__pycache__", "*.egg-info", "build", ".venv"))
        subprocess.run([sys.executable, "-m", "build", "-q", "-o", str(saida), str(copia)], check=True)
        site = construir(Path(t) / "site")
        zipar(saida / f"promoaudit-portal-{V}.zip", {a.relative_to(site).as_posix(): a.read_bytes() for a in arquivos(site)})
    zipar(saida / f"promoaudit-plugin-{V}.zip", ligar(coletar(PLUGIN, "promoaudit/") | coletar(EXTRAS, "promoaudit/", RAIZ)))
    zipar(saida / f"promoaudit-skill-{V}.zip", skill_unica())
    gem = coletar(PLUGIN) | coletar(["docs/politicas"], base=RAIZ)
    for so in ("darwin", "linux", "win32"):  # o Gemini CLI procura o arquivo do sistema, com o manifesto na raiz
        zipar(saida / f"{so}.promoaudit.zip", ligar(gem, ""))
    zipar(candidatos / f"promoaudit-openai-skills-{V}.zip", ligar(so_skills(), ""))
    zipar(candidatos / f"promoaudit-{V}.mcpb", mcpb())  # fora da versão até ser testado no Claude Desktop
    (candidatos / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in sorted(candidatos.iterdir()) if p.name != "SHA256SUMS"))
    sbom(saida)
    linhas = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}" for p in sorted(saida.iterdir())]
    (saida / "SHA256SUMS").write_bytes(("\n".join(linhas) + "\n").encode())
    print("\n".join(linhas))


if __name__ == "__main__":
    main()
