"""Instala cada artefato numa pasta limpa e o usa de verdade."""
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import venv
import zipfile
from pathlib import Path

R = Path(__file__).resolve().parent.parent / "dist/release"
um = lambda g: next(R.glob(g))


def py(exe, *a, cwd, **e):
    return subprocess.run([str(exe), *a], cwd=cwd, capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PROMOAUDIT_PASTA": str(cwd), "PYTHONIOENCODING": "utf-8", **e})


def main():
    r = {}
    soma = dict(reversed(l.split("  ")) for l in (R / "SHA256SUMS").read_text().splitlines())
    r["hashes"] = all(hashlib.sha256((R / n).read_bytes()).hexdigest() == h for n, h in soma.items()) and set(soma) == {p.name for p in R.iterdir()} - {"SHA256SUMS"}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        for tipo in ("*.whl", "*.tar.gz"):
            v = t / ("v" + tipo[-3:])
            venv.create(v, with_pip=True)
            exe = v / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            i = py(exe, "-m", "pip", "install", "-q", str(um(tipo)), cwd=t)
            pac = json.loads(py(exe, "-m", "pip", "list", "--format", "json", cwd=t).stdout)
            d = py(exe, "-m", "promoaudit", "desconto-real", "--habitual", "100", "--anunciado", "250", "--promocional", "120", cwd=t)
            m = py(exe, "-m", "promoaudit", "esclarecimento", "--fatos", "teste", cwd=t)
            r[tipo] = {"instala": i.returncode == 0, "outros_pacotes": sorted(p["name"] for p in pac if p["name"] not in ("pip", "setuptools", "promoaudit-ai")), "roda": "desconto real: -20" in d.stdout and m.returncode == 0}
        import tarfile
        with tarfile.open(um("*.tar.gz")) as f:
            f.extractall(t / "fonte", filter="data")
        raiz = next((t / "fonte").iterdir())
        x = py(sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", ".", cwd=raiz)
        r["bateria_a_partir_do_pacote_fonte"] = {"passou": x.returncode == 0, "resumo": " ".join(x.stderr.strip().splitlines()[-3:])}
        z = zipfile.ZipFile(um("promoaudit-plugin-*.zip"))
        import re
        nomes, quebrados = set(z.namelist()), []
        for n in nomes:
            if n.endswith(".md"):
                for a in re.findall(r"\]\(([^)\s#]+)", z.read(n).decode()):
                    if not re.match(r"[a-z]+:", a) and os.path.normpath(os.path.join(os.path.dirname(n), a)) not in nomes and not any(k.startswith(os.path.normpath(os.path.join(os.path.dirname(n), a)) + "/") for k in nomes):
                        quebrados.append((n, a))
        r["links_quebrados_no_zip"] = quebrados
        zipfile.ZipFile(um("promoaudit-skill-*.zip")).extractall(t / "s")
        motor = t / "s/promoaudit/motor"
        r["skill"] = {"roda": py(sys.executable, "-I", "-c", f"import sys;sys.path.insert(0,{str(motor)!r});from promoaudit.cli import main;main(['desafio'])", cwd=t).returncode == 0,
                      "referencias": len(list((t / "s/promoaudit/referencias").glob("*.md")))}
        zipfile.ZipFile(next((R.parent / "candidatos").glob("*.mcpb"))).extractall(t / "m")

        async def mcpb():
            from mcp import Client, StdioServerParameters
            from mcp.client.stdio import stdio_client
            async with Client(stdio_client(StdioServerParameters(command="uv", args=["run", "--directory", str(t / "m"), "servidor.py"], env={**os.environ, "PROMOAUDIT_PASTA": str(t)}))) as c:
                n = len((await c.list_tools()).tools)
                x = await c.call_tool("price_intelligence", {"acao": "desconto-real", "dados": {"habitual": "100", "anunciado": "250", "promocional": "120"}})
                return n, "-20" in json.dumps(x.model_dump(mode="json"))
        r["mcpb_pelo_uv"] = asyncio.run(mcpb())
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
