"""Roda os testes de JavaScript (tests/*.html) num navegador sem janela (Edge ou Chrome).

Uso:  python tools/testar.py

Cada página de teste escreve "OK n testes" ou "FALHOU ..." no elemento #saida.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CANDIDATOS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "msedge", "google-chrome", "chromium", "chrome",
]


def navegador():
    for c in CANDIDATOS:
        if Path(c).exists() or shutil.which(c):
            return c
    sys.exit("Nenhum navegador Edge/Chrome encontrado para rodar os testes.")


def main():
    nav = navegador()
    falhou = False
    for pagina in sorted((RAIZ / "tests").glob("*.html")):
        dom = subprocess.run(
            [nav, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
             "--virtual-time-budget=120000", "--dump-dom", pagina.as_uri()],
            capture_output=True, text=True, encoding="utf-8", timeout=180,
        ).stdout
        m = re.search(r'<pre id="saida">(.*?)</pre>', dom, re.S)
        resultado = m.group(1).strip() if m else "sem resultado (a página não rodou)"
        print(f"{pagina.name}: {resultado}")
        falhou |= not resultado.startswith("OK")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
