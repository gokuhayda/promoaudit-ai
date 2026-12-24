"""Instala o plugin nos clientes presentes e chama uma ferramenta por eles.

Claude Code e Codex instalam de um clone do repositório, como quem instala do GitHub; o Gemini CLI, do zip que ele baixa da versão.

Usa uma pasta HOME descartável: não toca na configuração de quem roda. Não usa modelo nem credencial, então
não mede se a IA escolhe a skill certa. Cliente ausente sai como NOT_RUN.
"""
import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
REGRA = {"componentes": [{"nome": "s", "digitos": [{"premio": 1, "posicao": 2}, {"premio": 1, "posicao": 1}], "faixa": [0, 99]}]}


def rodar(cmd, env, cwd, prazo=120, entrada=None):
    p = subprocess.run(cmd, env=env, cwd=cwd, input=entrada, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=prazo)
    return p.stdout + p.stderr


def claude(p, env, t):
    rodar(["claude", "plugin", "marketplace", "add", str(p)], env, t)
    a = rodar(["claude", "plugin", "install", "promoaudit@promoaudit-ai"], env, t)
    s = rodar(["claude", "-p", "oi", "--output-format", "stream-json", "--verbose"], {**env, "MCP_CONNECTION_NONBLOCKING": "false"}, t)  # o cliente não espera o servidor por padrão; aqui se quer o estado final
    ini = next((json.loads(l) for l in s.splitlines() if l.startswith("{") and '"init"' in l), {})
    srv = [x for x in ini.get("mcp_servers", []) if "promoaudit" in x["name"]]
    d = rodar(["claude", "plugin", "uninstall", "promoaudit@promoaudit-ai"], env, t)
    resta = "promoaudit@" in rodar(["claude", "plugin", "list"], env, t)
    return {"instalou": "Successfully installed" in a, "desinstalou": "uninstalled" in d.lower() and not resta, "skills": sum(str(x).startswith("promoaudit:") for x in ini.get("skills", [])), "servidor": srv, "ferramentas": sum("promoaudit" in x for x in ini.get("tools", []))}


def codex(p, env, t):
    env["CODEX_HOME"] = str(Path(env["HOME"]) / "codex")
    Path(env["CODEX_HOME"]).mkdir()
    rodar(["codex", "plugin", "marketplace", "add", str(p)], env, t)
    a = rodar(["codex", "plugin", "add", "promoaudit@promoaudit-ai"], env, t)
    x = subprocess.Popen(["codex", "app-server"], env=env, cwd=t, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    f = queue.Queue()
    threading.Thread(target=lambda: [f.put(l) for l in x.stdout], daemon=True).start()

    def pedir(i, m, pr):
        x.stdin.write(json.dumps({"id": i, "method": m, "params": pr}) + "\n")
        x.stdin.flush()
        fim = time.time() + 90
        while time.time() < fim:
            try:
                r = json.loads(f.get(timeout=max(.1, fim - time.time())))
            except queue.Empty:
                break
            if r.get("id") == i:
                return r
        return {"error": "sem resposta"}
    try:
        pedir(1, "initialize", {"clientInfo": {"name": "teste", "version": "1"}, "capabilities": {"experimentalApi": True}})
        th = pedir(2, "thread/start", {"cwd": str(t)})
        tid = th.get("result", {}).get("thread", {}).get("id")
        sk = pedir(5, "skills/list", {"cwds": [str(t)]})
        st = pedir(3, "mcpServerStatus/list", {})
        srv = next((s for s in st.get("result", {}).get("data", []) if "promoaudit" in s["name"]), {})
        ch = pedir(4, "mcpServer/tool/call", {"threadId": tid, "server": srv.get("name", "promoaudit"), "tool": "reproduce_draw", "arguments": {"regra": REGRA, "bilhetes": ["000042"]}})
        d = rodar(["codex", "plugin", "remove", "promoaudit@promoaudit-ai"], env, t)
        return {"instalou": "Installed plugin" in a, "desinstalou": "Removed plugin" in d, "skills": json.dumps(sk).count('"name": "promoaudit:'), "ferramentas": len(srv.get("tools", {})), "chamada": '42' in json.dumps(ch.get("result", {})), "erro": ch.get("error")}
    finally:
        x.kill()
        x.wait()


def gemini(p, env, t):
    a = rodar(["gemini", "extensions", "install", str(p), "--consent", "--skip-settings"], env, t, entrada="y\ny\n")
    m = rodar(["gemini", "mcp", "list"], env, t)
    s = rodar(["gemini", "skills", "list"], env, t)
    nomes = [x.parent.name for x in (p / "skills").glob("*/SKILL.md")]
    d = rodar(["gemini", "extensions", "uninstall", "promoaudit"], env, t)
    resta = (Path(env["HOME"]) / ".gemini/extensions/promoaudit").exists()
    return {"instalou": "installed successfully" in a, "desinstalou": "uninstalled" in d.lower() and not resta, "servidor": next((l.rsplit(" - ", 1)[-1] for l in m.splitlines() if "servidor.py" in l), "ausente"), "skills": sum(n in s for n in nomes)}


def main():
    g = next((RAIZ / "dist/release").glob("linux.promoaudit.zip"))
    z = Path(sys.argv[1]) if len(sys.argv) > 1 else next((RAIZ / "dist/release").glob("promoaudit-plugin-*.zip"))
    r = {}
    for f in (claude, codex, gemini):
        if not shutil.which(f.__name__):
            r[f.__name__] = "NOT_RUN: cliente não instalado"
            continue
        with tempfile.TemporaryDirectory(dir=Path.home(), ignore_cleanup_errors=True) as t:
            zipfile.ZipFile(z).extractall(t)
            zipfile.ZipFile(g).extractall(Path(t) / "gemini")
            env = {k: v for k, v in os.environ.items() if not k.startswith(("ANTHROPIC", "CLAUDE", "OPENAI", "GEMINI", "GOOGLE"))}
            env.update(HOME=str(Path(t) / "casa"), UV_CACHE_DIR=os.environ.get("UV_CACHE_DIR", str(Path.home() / ".cache/uv")))
            Path(env["HOME"]).mkdir()
            try:
                v = rodar([f.__name__, "--version"], env, t).strip().splitlines()[-1]
                repo = Path(t) / "repo"
                subprocess.run(["git", "clone", "-q", str(RAIZ), str(repo)], check=True)
                r[f.__name__] = {"versao": v} | f(Path(t) / "gemini" if f is gemini else repo, env, t)
                sobra = [str(p.relative_to(env["HOME"])) for p in Path(env["HOME"]).rglob("*") if p.name in ("lab", "tests", "harness") and "promoaudit" in str(p) and p.is_dir()]
                r[f.__name__]["pastas_de_desenvolvimento_instaladas"] = sobra
            except Exception as e:
                r[f.__name__] = f"FALHOU: {type(e).__name__}: {e}"
    print(json.dumps(r, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
