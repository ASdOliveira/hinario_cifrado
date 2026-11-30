"""Gera o site em dist/ a partir dos hinos em hinos/*.cho.

Uso:  python tools/build.py

- valida os hinos (para se houver erro; avisos de atenção não impedem o build)
- gera dist/hinos.js com todos os hinos já divididos em sílabas com acorde
- copia os arquivos do site (site/) para dist/

dist/hinos.js é JSON precedido de "window.HINOS = ". Assim o site funciona também aberto
direto do disco (o navegador bloqueia ler um .json de file://, mas carrega um .js).

Formato dos dados (lista, na ordem do hinário):
  {
    "id": "205",            # usado no endereço: #/hino/205
    "n": "205",             # número exibido ("110A"; vazio no Amém Tríplice)
    "t": "O Amor que Chama",
    "k": "E",               # tom original
    "c": "2/2",             # compasso
    "obs": "Coro 3/4",      # observação do cabeçalho (opcional)
    "e": [                  # estrofes
      {"coro": false, "l": [
        [["E", "Não vos demoreis, "], ["B", "Jesus vos "], ["E", "chama,"]],
        {"com": "Rapazes"}  # rótulo de seção
      ]}
    ]
  }
Cada linha é uma lista de pares [acorde, texto]; acorde vazio = sem acorde.
Acordes que começam com "*" são anotações (ex.: "*2ª vez") e não são transpostos.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import validar

RAIZ = Path(__file__).resolve().parent.parent
SITE = RAIZ / "site"
DIST = RAIZ / "dist"


def segmentos(linha):
    """'Ele a[F#m]calma a [B]vossa' -> [['', 'Ele a'], ['F#m', 'calma a '], ['B', 'vossa']]"""
    partes = re.split(r"\[([^\]]*)\]", linha)
    segs = [["", partes[0]]] if partes[0] else []
    for k in range(1, len(partes), 2):
        segs.append([partes[k], partes[k + 1]])
    return segs


def chave_ordem(caminho):
    """Ordem do hinário: 1..400 (cada um seguido do seu 'A'), Amém Tríplice no fim."""
    m = re.fullmatch(r"(\d+)(A?)", caminho.stem)
    return (int(m.group(1)), m.group(2)) if m else (10_000, caminho.stem)


def converter(caminho, meta, estrofes):
    hino = {
        "id": caminho.stem.lstrip("0") if caminho.stem[:1].isdigit() else caminho.stem,
        "n": meta.get("numero", ""),
        "t": meta.get("title", ""),
        "k": meta.get("key", ""),
        "c": meta.get("time", ""),
    }
    if meta["obs"]:
        hino["obs"] = meta["obs"]
    estrofes_json = []
    for e in estrofes:
        linhas = []
        for l in e["linhas"]:
            m = re.fullmatch(r"\{comment:\s*(.*)\}", l)
            linhas.append({"com": m.group(1)} if m else segmentos(l))
        estrofes_json.append({"coro": e["coro"], "l": linhas})
    hino["e"] = estrofes_json
    return hino


def main():
    hinos, erros = [], []
    for caminho in sorted(validar.HINOS.glob("*.cho"), key=chave_ordem):
        meta, estrofes, probs = validar.ler_cho(caminho)
        probs += validar.verificar(meta, estrofes, [])
        erros += [f"{caminho.name}: {txt}" for nivel, txt in probs if nivel == validar.ERRO]
        hinos.append(converter(caminho, meta, estrofes))

    if erros:
        print("Build interrompido. Corrija os erros abaixo nos .cho:")
        print("\n".join(f"  - {e}" for e in erros))
        return 1

    DIST.mkdir(exist_ok=True)
    if SITE.exists():
        shutil.copytree(SITE, DIST, dirs_exist_ok=True)
    destino = DIST / "hinos.js"
    dados = json.dumps(hinos, ensure_ascii=False, separators=(",", ":"))
    destino.write_text(f"window.HINOS = {dados};\n", encoding="utf-8")
    antigo = DIST / "hinos.json"
    if antigo.exists():
        antigo.unlink()
    print(f"{len(hinos)} hinos -> {destino.relative_to(RAIZ)} ({destino.stat().st_size / 1024:.0f} KB)")
    if not SITE.exists():
        print("Aviso: a pasta site/ ainda não existe; só o hinos.js foi gerado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
