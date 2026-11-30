"""Valida os hinos em hinos/*.cho e gera o material de revisão.

Uso:  python tools/validar.py [--sem-imagens]

Gera:
  revisao.md            resumo dos problemas, do mais grave para o menos grave
  revisao/index.html    cada hino com o trecho do PDF ao lado da versão extraída
  revisao/img/*.jpg     recortes do PDF (pulados com --sem-imagens se já existirem)

Os .cho são a fonte oficial: corrija-os à mão e rode este script de novo.
Para tirar um hino da lista depois de conferido, acrescente a linha {meta: revisado sim}.
"""
import html
import json
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
HINOS = RAIZ / "hinos"
FLAGS = RAIZ / "tools" / "extracao_flags.json"
REVISAO_MD = RAIZ / "revisao.md"
REVISAO_DIR = RAIZ / "revisao"
IMG_DIR = REVISAO_DIR / "img"

ACORDE_VALIDO = re.compile(
    r"^\(?[A-G][#b]?(?:m(?!aj))?(?:maj|M|sus|dim|aug|add)?\d*(?:[+°]\d*)?(?:/[A-G][#b]?)?\)?$"
)
DIRETIVAS = {"title", "key", "time", "comment", "meta", "start_of_chorus", "end_of_chorus"}

ERRO, ATENCAO, INFO = "erro", "atenção", "info"
ORDEM = {ERRO: 0, ATENCAO: 1, INFO: 2}


# ---------------------------------------------------------------- leitura do ChordPro

def ler_cho(caminho):
    """Lê um .cho: (meta, estrofes, problemas). Estrofe = {coro: bool, linhas: [str]}.

    Comentários no cabeçalho (antes da 1ª linha em branco) vão para meta["obs"];
    os demais ficam nas linhas da estrofe.
    """
    meta = {"paginas": [], "revisado": False, "obs": ""}
    estrofes, atual, coro = [], None, False
    cabecalho = True
    problemas = []
    for n, linha in enumerate(caminho.read_text(encoding="utf-8").splitlines(), 1):
        d = re.fullmatch(r"\{(\w+)(?::\s*(.*))?\}", linha.strip())
        if d:
            nome, valor = d.group(1), (d.group(2) or "").strip()
            if nome not in DIRETIVAS:
                problemas.append((ERRO, f"linha {n}: diretiva desconhecida {{{nome}}}"))
            elif nome == "meta":
                chave, _, resto = valor.partition(" ")
                if chave == "paginas":
                    meta["paginas"] = [int(p) for p in resto.split()]
                elif chave == "revisado":
                    meta["revisado"] = True
                else:
                    meta[chave] = resto
            elif nome in ("title", "key", "time"):
                meta[nome] = valor
            elif nome == "start_of_chorus":
                coro = True
                atual = None
            elif nome == "end_of_chorus":
                coro = False
                atual = None
            elif nome == "comment" and cabecalho:
                meta["obs"] = (meta["obs"] + " " + valor).strip()
            elif nome == "comment":
                if atual is None:
                    atual = {"coro": coro, "linhas": []}
                    estrofes.append(atual)
                atual["linhas"].append(linha.strip())
            continue
        if not linha.strip():
            atual = None
            cabecalho = False
            continue
        if linha.count("[") != linha.count("]"):
            problemas.append((ERRO, f"linha {n}: colchetes desbalanceados: {linha}"))
        if atual is None:
            atual = {"coro": coro, "linhas": []}
            estrofes.append(atual)
        atual["linhas"].append(linha)
    return meta, estrofes, problemas


def acordes(linha):
    return [a for a in re.findall(r"\[([^\]*][^\]]*)\]", linha)]


def raiz(acorde):
    m = re.match(r"\(?([A-G][#b]?)(m(?!aj))?", acorde)
    return (m.group(1) + ("m" if m.group(2) else "")) if m else None


# ---------------------------------------------------------------- verificações

def verificar(meta, estrofes, flags_extracao):
    problemas = []
    linhas = [l for e in estrofes for l in e["linhas"] if not l.startswith("{")]
    todos = [a for l in linhas for a in acordes(l)]

    for campo, nome in (("title", "título"), ("key", "tom"), ("time", "compasso")):
        if not meta.get(campo):
            problemas.append((ERRO, f"{nome} ausente"))

    invalidos = sorted({a for a in todos if not ACORDE_VALIDO.match(a)})
    if invalidos:
        problemas.append((ERRO, f"acordes inválidos: {', '.join(invalidos)}"))
    if not todos:
        problemas.append((ERRO, "hino sem nenhum acorde"))

    if todos and meta.get("key"):
        tom = meta["key"]
        primeiro, ultimo = raiz(todos[0]), raiz(todos[-1])
        if tom not in (primeiro, ultimo):
            problemas.append((ATENCAO, f"tom do cabeçalho ({tom}) não é o primeiro ({primeiro}) "
                                       f"nem o último acorde ({ultimo})"))

    # estrofes (fora o coro) com números de linhas diferentes
    tamanhos = [len([l for l in e["linhas"] if not l.startswith("{")]) for e in estrofes if not e["coro"]]
    tamanhos = [t for t in tamanhos if t]
    irregulares = len(set(tamanhos)) > 1
    troca_coluna = any(f.startswith(("estrofe continuada", "estrofe nova")) for f in flags_extracao)
    if irregulares and troca_coluna:
        problemas.append((ATENCAO, f"estrofes com tamanhos diferentes: {tamanhos} "
                                   "(estrofe partida ou unida na troca de coluna/página?)"))
    elif irregulares:
        problemas.append((INFO, f"estrofes com tamanhos diferentes: {tamanhos} "
                                "(sem troca de coluna no meio: deve estar assim no PDF)"))

    # dois ou mais acordes colados sobre a mesma sílaba, no meio da linha
    colados = [l for l in linhas if re.search(r"\][ ]?\[(?!\*)[^\]]+\]\S", l) and not l.startswith("[*")]
    if colados:
        problemas.append((INFO, f"{len(colados)} linha(s) com acordes colados na mesma sílaba "
                                f"(posição ambígua), ex.: {colados[0]}"))

    # maiúscula no meio de palavra (sobras de substituição no PDF original)
    estranhas = sorted({m.group() for l in linhas
                        for m in re.finditer(r"\b\w*[a-zà-ú][A-ZÀ-Ú]\w*", re.sub(r"\[[^\]]*\]", "", l))})
    if estranhas:
        problemas.append((ATENCAO, f"maiúscula no meio de palavra: {', '.join(estranhas)}"))

    # avisos da extração que ainda interessam (os que não dependem de olhar só o .cho)
    for f in flags_extracao:
        f = re.sub(r"\s+", " ", f)
        if f.startswith(("estrofe continuada", "estrofe nova")):
            # só interessa se as estrofes ficaram irregulares (senão a decisão foi coerente)
            if irregulares:
                problemas.append((INFO, f"verificar troca de coluna/página: {f}"))
        elif f.startswith(("cifra e letra quebradas", "estrofe de ", "estrofes de ", "linha de letra unida", "cifra e letra separadas")):
            problemas.append((INFO, f))
        elif f.startswith("tom ausente"):
            problemas.append((ATENCAO, f))
    return problemas


# ---------------------------------------------------------------- recortes do PDF

def regioes_pdf():
    """Para cada arquivo de hino: lista de (página, retângulo) que ele ocupa no PDF."""
    # importados só aqui: o build usa este módulo e não precisa do PyMuPDF nem do PDF
    import pymupdf
    import extrair
    doc = pymupdf.open(extrair.PDF)
    regioes = {}
    for h in extrair.separar_hinos(extrair.ler_linhas(doc)):
        partes = {}
        for ln in h["linhas"]:
            partes.setdefault((ln["pag"], ln["col"]), []).append(ln["y"])
        rets = []
        for (pag, col), ys in sorted(partes.items()):
            x0, x1 = (78, 310) if col == 0 else (312, 560)
            rets.append((pag, pymupdf.Rect(x0, min(ys) - 4, x1, max(ys) + 14)))
        regioes[h["arquivo"]] = rets
    return doc, regioes


def gerar_imagens(doc, regioes, refazer):
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    nomes = {}
    for arquivo, rets in regioes.items():
        nomes[arquivo] = []
        for k, (pag, ret) in enumerate(rets):
            nome = f"{arquivo}_{k}.jpg"
            destino = IMG_DIR / nome
            if refazer or not destino.exists():
                doc[pag - 1].get_pixmap(dpi=130, clip=ret).save(destino, jpg_quality=70)
            nomes[arquivo].append((pag, nome))
    return nomes


# ---------------------------------------------------------------- saída HTML

def linha_html(linha):
    if linha.startswith("{comment:"):
        return f'<div class="com">{html.escape(linha[9:-1].strip())}</div>'
    partes = re.split(r"(\[[^\]]*\])", linha)
    blocos, acorde = [], ""
    for p in partes:
        if p.startswith("["):
            if acorde:
                blocos.append((acorde, ""))
            acorde = p[1:-1]
        elif p or acorde:
            blocos.append((acorde, p))
            acorde = ""
    if acorde:
        blocos.append((acorde, ""))
    out = []
    for k, (a, t) in enumerate(blocos):
        classe = "an" if a.startswith("*") else "ac"
        a = a.lstrip("*")
        # sílaba no meio da palavra: se o acorde for mais largo, o script mostra um hífen
        prox = blocos[k + 1][1] if k + 1 < len(blocos) else ""
        meio = " mw" if t[-1:].isalnum() and prox[:1].isalnum() else ""
        out.append(f'<span class="s{meio}"><b class="{classe}">{html.escape(a) or "&nbsp;"}</b>'
                   f'<span>{html.escape(t) or "&nbsp;"}</span></span>')
    return f'<div class="l">{"".join(out)}</div>'


ESTILO = """
:root { --fundo:#fafaf7; --texto:#1d1d1b; --suave:#6b6b66; --borda:#dedbd2; --acorde:#b4441f;
        --erro:#b3261e; --atencao:#a05a00; --info:#3b5b8c; --cartao:#fff; }
* { box-sizing:border-box }
body { margin:0; font:15px/1.4 system-ui,sans-serif; background:var(--fundo); color:var(--texto) }
header { position:sticky; top:0; z-index:2; background:var(--cartao); border-bottom:1px solid var(--borda);
         padding:10px 16px; display:flex; gap:12px; flex-wrap:wrap; align-items:center }
header h1 { font-size:17px; margin:0 12px 0 0 }
header input { padding:6px 8px; width:110px }
main { padding:16px; max-width:1400px; margin:auto }
.hino { background:var(--cartao); border:1px solid var(--borda); border-radius:8px; margin:0 0 20px; padding:14px 16px }
.hino h2 { font-size:17px; margin:0 0 6px }
.hino h2 small { color:var(--suave); font-weight:normal }
.probs { margin:0 0 10px; padding-left:18px }
.erro { color:var(--erro) } .atenção { color:var(--atencao) } .info { color:var(--info) }
.cols { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1fr); gap:20px }
.pdf img { max-width:100%; display:block; border:1px solid var(--borda); margin-bottom:6px }
.pdf figcaption { color:var(--suave); font-size:12px }
.cho { font-family:Georgia,serif; font-size:15px }
.est { margin-bottom:14px } .coro { padding-left:18px; font-style:italic }
.l { display:flex; flex-wrap:wrap; align-items:flex-end; white-space:pre }
.s { display:inline-flex; flex-direction:column; align-items:flex-start }
.s b { font:600 13px system-ui,sans-serif; min-height:17px; padding-right:4px }
.hif > span { display:flex; align-self:stretch } .hif > span::after { content:"-"; margin-left:auto; padding:0 2px; color:var(--suave) }
.ac { color:var(--acorde) } .an { color:var(--suave); font-style:italic }
.com { color:var(--suave); font:italic 13px system-ui,sans-serif; margin:4px 0 }
.ok { color:var(--suave); font-size:13px }
@media (max-width:800px) { .cols { grid-template-columns:1fr } }
"""

SCRIPT = """
function hifenizar(cartao) {
  if (cartao.dataset.hif) return;
  cartao.dataset.hif = 1;
  for (const el of cartao.querySelectorAll('.mw')) {
    if (el.firstChild.getBoundingClientRect().width > el.lastChild.getBoundingClientRect().width + 1) el.classList.add('hif');
  }
}
const filtro = document.getElementById('filtro'), busca = document.getElementById('busca');
function aplicar() {
  const nivel = filtro.value, termo = busca.value.trim().toUpperCase();
  let n = 0;
  for (const el of document.querySelectorAll('.hino')) {
    const visivel = (nivel === 'todos' || el.dataset.niveis.includes(nivel)) &&
                    (!termo || el.dataset.num === termo || el.dataset.num === termo.padStart(3, '0'));
    el.hidden = !visivel; if (visivel) { n++; hifenizar(el); }
  }
  document.getElementById('total').textContent = n + ' hinos';
}
filtro.onchange = aplicar; busca.oninput = aplicar; aplicar();
"""


def gerar_html(resultados, imagens):
    cartoes = []
    for arquivo, meta, estrofes, probs in resultados:
        niveis = " ".join(sorted({p[0] for p in probs})) or "nenhum"
        lista = "".join(f'<li class="{nivel}"><b>{nivel}:</b> {html.escape(txt)}</li>' for nivel, txt in probs)
        figs = "".join(f'<figure><img loading="lazy" src="img/{nome}" alt="PDF página {pag}">'
                       f'<figcaption>página {pag}</figcaption></figure>' for pag, nome in imagens.get(arquivo, []))
        corpo = "".join(
            f'<div class="est{" coro" if e["coro"] else ""}">{"".join(linha_html(l) for l in e["linhas"])}</div>'
            for e in estrofes)
        num = meta.get("numero", "")
        cartoes.append(f"""
<section class="hino" id="h{arquivo}" data-num="{html.escape(arquivo)}" data-niveis="{niveis}">
  <h2>{html.escape(num)} {html.escape(meta.get('title', ''))}
      <small>· tom {html.escape(meta.get('key', '?'))} · {html.escape(meta.get('time', '?'))}
      {' · ' + html.escape(meta['obs']) if meta['obs'] else ''} · hinos/{arquivo}.cho
      {' · revisado' if meta['revisado'] else ''}</small></h2>
  {f'<ul class="probs">{lista}</ul>' if probs else '<p class="ok">Nenhum problema detectado.</p>'}
  <div class="cols"><div class="pdf">{figs}</div><div class="cho">{corpo}</div></div>
</section>""")
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisão do Hinário</title><style>{ESTILO}</style></head>
<body>
<header><h1>Revisão do Hinário</h1>
  <label>Mostrar <select id="filtro">
    <option value="erro">com erro</option>
    <option value="atenção" selected>com atenção</option>
    <option value="info">com info</option>
    <option value="todos">todos</option></select></label>
  <label>Nº <input id="busca" placeholder="ex.: 205"></label>
  <span id="total"></span>
</header>
<main>{''.join(cartoes)}</main>
<script>{SCRIPT}</script>
</body></html>"""


# ---------------------------------------------------------------- saída Markdown

def gerar_md(resultados):
    cont = Counter()
    por_hino = []
    for arquivo, meta, _, probs in resultados:
        if meta["revisado"] or not probs:
            continue
        for nivel, _ in probs:
            cont[nivel] += 1
        pior = min(ORDEM[p[0]] for p in probs)
        por_hino.append((pior, arquivo, meta, probs))
    por_hino.sort(key=lambda t: (t[0], t[1]))

    revisados = sum(1 for _, m, _, _ in resultados if m["revisado"])
    so_info = sum(1 for t in por_hino if t[0] == ORDEM[INFO])
    por_hino = [t for t in por_hino if t[0] < ORDEM[INFO]]
    out = [
        "# Revisão dos hinos extraídos",
        "",
        "Gerado por `python tools/validar.py`. Abra `revisao/index.html` para ver cada hino ao lado do PDF.",
        "",
        "Corrija direto em `hinos/NNN.cho`. Depois de conferir um hino, acrescente `{meta: revisado sim}`",
        "para tirá-lo desta lista.",
        "",
        f"- Hinos: {len(resultados)} ({revisados} marcados como revisados)",
        f"- Com erro ou atenção (listados abaixo): {len(por_hino)}",
        f"- Só com avisos informativos: {so_info} (veja no HTML, filtro \"com info\")",
        f"- Avisos: {cont[ERRO]} erros, {cont[ATENCAO]} de atenção, {cont[INFO]} informativos",
        "",
        "**Níveis:** *erro* precisa de correção; *atenção* provavelmente precisa; *info* é só para conferir.",
        "",
    ]
    secao = None
    for pior, arquivo, meta, probs in por_hino:
        titulo_secao = ["Com erro", "Atenção"][pior]
        if titulo_secao != secao:
            out += [f"## {titulo_secao}", ""]
            secao = titulo_secao
        out.append(f"### {meta.get('numero', '')} {meta.get('title', '')} (`hinos/{arquivo}.cho`, "
                   f"pág. {', '.join(map(str, meta['paginas']))})")
        for nivel, txt in sorted(probs, key=lambda p: ORDEM[p[0]]):
            out.append(f"- **{nivel}:** {txt}")
        out.append("")
    return "\n".join(out)


# ----------------------------------------------------------------

def main():
    sem_imagens = "--sem-imagens" in sys.argv
    flags = json.loads(FLAGS.read_text(encoding="utf-8")) if FLAGS.exists() else {}

    resultados = []
    for caminho in sorted(HINOS.glob("*.cho"), key=lambda p: (p.stem == "amem", p.stem)):
        meta, estrofes, probs = ler_cho(caminho)
        probs += verificar(meta, estrofes, flags.get(caminho.stem, []))
        probs.sort(key=lambda p: ORDEM[p[0]])
        resultados.append((caminho.stem, meta, estrofes, probs))

    doc, regioes = regioes_pdf()
    imagens = gerar_imagens(doc, regioes, refazer=not sem_imagens)

    REVISAO_DIR.mkdir(exist_ok=True)
    (REVISAO_DIR / "index.html").write_text(gerar_html(resultados, imagens), encoding="utf-8")
    REVISAO_MD.write_text(gerar_md(resultados), encoding="utf-8")

    cont = Counter(p[0] for _, m, _, probs in resultados if not m["revisado"] for p in probs)
    com_erro = sum(1 for _, m, _, probs in resultados if not m["revisado"] and any(p[0] == ERRO for p in probs))
    print(f"{len(resultados)} hinos validados: {cont[ERRO]} erros, {cont[ATENCAO]} atenção, {cont[INFO]} info.")
    print(f"{com_erro} hinos com erro. Veja revisao.md e revisao/index.html")
    return 1 if com_erro else 0


if __name__ == "__main__":
    sys.exit(main())
