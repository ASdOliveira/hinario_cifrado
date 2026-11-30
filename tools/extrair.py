"""Extrai os hinos de Hinario_NC_Cifrado.pdf para arquivos ChordPro (hinos/NNN.cho).

Uso:  python tools/extrair.py [--force]

Sem --force, hinos que já existem em hinos/ não são sobrescritos (preserva correções manuais).
Também grava tools/extracao_flags.json com os pontos suspeitos de cada hino (usado na revisão).
Hinos com sufixo A (ex.: 110A) e o Amém Tríplice viram 110A.cho e amem.cho.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

RAIZ = Path(__file__).resolve().parent.parent
PDF = RAIZ / "Hinario_NC_Cifrado.pdf"
SAIDA = RAIZ / "hinos"
FLAGS = RAIZ / "tools" / "extracao_flags.json"

MEIO_PAGINA = 300      # x que separa coluna esquerda (85) da direita (319)
PASSO_LINHA = 11.55    # distância normal entre linhas consecutivas
LIMITE_GAP = 17        # acima disso há uma linha em branco (nova estrofe)

# Um acorde: raiz, menor (- ou m), extensões, baixo. Ex.: F#-, C#-/B, D4, D5+, B-7, Bbmaj7, F#°
ACORDE = re.compile(
    r"[A-G][#b]?"
    r"(?:-|m(?!aj))?"
    r"(?:maj|M|sus|dim|aug|add)?\d*"
    r"(?:[+°º]\d*)?"
    r"(?:/[A-G][#b]?)?"
)


# ---------------------------------------------------------------- leitura do PDF

def ler_linhas(doc):
    """Retorna as linhas do PDF na ordem de leitura (página, coluna, y).

    Cada linha: dict(pag, col, y, estilo, chars=[(c, x0, x1)]).
    Caracteres em corpo pequeno viram ° (O/o depois de acorde) ou ª/º.
    """
    linhas = []
    for pn, pagina in enumerate(doc):
        brutas = {}
        for bloco in pagina.get_text("rawdict")["blocks"]:
            for linha in bloco.get("lines", []):
                for span in linha["spans"]:
                    pequeno = span["size"] < 7
                    estilo = ("negrito" if "Bold" in span["font"] else
                              "italico" if "Italic" in span["font"] else "normal")
                    for ch in span["chars"]:
                        c = ch["c"]
                        x0, y0, x1, _ = ch["bbox"]
                        if pequeno:
                            if not c.strip():
                                continue
                            c = {"O": "°", "o": "°" if estilo == "negrito" else "º", "a": "ª"}.get(c, c)
                        col = 0 if linha["bbox"][0] < MEIO_PAGINA else 1
                        chave = (col, round(linha["bbox"][1]))
                        brutas.setdefault(chave, []).append((c, x0, x1, estilo))
        for (col, y), chars in sorted(brutas.items()):
            chars.sort(key=lambda t: t[1])
            estilos = Counter(e for c, _, _, e in chars if c.strip())
            if not estilos:
                continue
            linha = {
                "pag": pn + 1,
                "col": col,
                "y": y,
                "estilo": estilos.most_common(1)[0][0],
                "chars": [(c, x0, x1) for c, x0, x1, _ in chars],
            }
            if linha["estilo"] != "negrito":
                corrigir_travessao(linha)
            linhas.append(linha)
    return linhas


def corrigir_travessao(linha):
    """Desfaz um 'substituir tudo' do PDF original que trocou "morte - triste" por "mortE- triste"."""
    ch = linha["chars"]
    k = 1
    while k + 2 < len(ch):
        if (ch[k][0] in "ABCDEFG" and ch[k - 1][0].isalpha() and ch[k - 1][0].islower()
                and ch[k + 1][0] == "-" and not ch[k + 2][0].strip()):
            c, x0, x1 = ch[k]
            ch[k] = (c.lower(), x0, x1)
            ch.insert(k + 1, (" ", x1, x1))
            k += 2
        k += 1


def texto(linha):
    return "".join(c for c, _, _ in linha["chars"])


# ---------------------------------------------------------------- tokens de cifra

def palavras(linha):
    """Agrupa os caracteres não-brancos em palavras: [(texto, [x0 de cada char])]."""
    res, atual, xs = [], "", []
    for c, x0, _ in linha["chars"]:
        if c.strip():
            atual += c
            xs.append(x0)
        elif atual:
            res.append((atual, xs))
            atual, xs = "", []
    if atual:
        res.append((atual, xs))
    return res


def tokens_cifra(linha):
    """Quebra uma linha em negrito em acordes e anotações.

    Retorna lista de dicts {tipo: 'acorde'|'anotacao', txt, x}.
    """
    toks = []
    for palavra, xs in palavras(linha):
        i = 0
        while i < len(palavra):
            c = palavra[i]
            if c in "()":
                toks.append({"tipo": "paren", "txt": c, "x": xs[i]})
                i += 1
                continue
            m = ACORDE.match(palavra, i)
            # '-' solto logo após um acorde ("F# -") é o menor desse acorde
            if c == "-" and toks and toks[-1]["tipo"] == "acorde" and not toks[-1]["txt"].endswith("-"):
                toks[-1]["txt"] += "-"
                i += 1
                continue
            if m and m.end() > i and _fim_valido(palavra, m.end()):
                toks.append({"tipo": "acorde", "txt": m.group(), "x": xs[i]})
                i = m.end()
                continue
            # não é acorde: o resto da palavra é anotação
            toks.append({"tipo": "anotacao", "txt": palavra[i:], "x": xs[i]})
            break

    # parênteses grudam no acorde vizinho: "(" no próximo, ")" no anterior
    res = []
    abre = None
    for t in toks:
        if t["tipo"] == "paren":
            if t["txt"] == "(":
                abre = t
            elif res and res[-1]["tipo"] == "acorde":
                res[-1]["txt"] += ")"
            else:
                res.append({"tipo": "anotacao", "txt": ")", "x": t["x"]})
            continue
        if abre is not None:
            if t["tipo"] == "acorde":
                t = {**t, "txt": "(" + t["txt"], "x": abre["x"]}
            else:
                res.append({"tipo": "anotacao", "txt": "(", "x": abre["x"]})
            abre = None
        res.append(t)
    if abre is not None:
        res.append({"tipo": "anotacao", "txt": "(", "x": abre["x"]})

    # anotações vizinhas viram uma só ("2ª" + "vez" -> "2ª vez")
    juntos = []
    for t in res:
        if t["tipo"] == "anotacao" and juntos and juntos[-1]["tipo"] == "anotacao":
            juntos[-1]["txt"] += " " + t["txt"]
        else:
            juntos.append(dict(t))
    for t in juntos:
        if t["tipo"] == "acorde":
            t["txt"] = normalizar_acorde(t["txt"])
    return juntos


def _fim_valido(palavra, fim):
    """Depois de um acorde só pode vir fim da palavra, outro acorde, '-', ou parêntese."""
    if fim >= len(palavra):
        return True
    return palavra[fim] in "()-" or bool(ACORDE.match(palavra, fim))


def normalizar_acorde(a):
    """F#- -> F#m, C#-/B -> C#m/B, B-7 -> Bm7, ° (e º) -> °."""
    a = a.replace("º", "°")
    return re.sub(r"([A-G][#b]?)-", r"\1m", a)


def eh_rotulo(linha):
    """Linha em negrito que é texto (ex.: "LOUVOR", "DECLARAÇÃO", "Rapazes", "2ª vez"), não cifra."""
    if linha["estilo"] != "negrito":
        return False
    textuais = 0
    for palavra, _ in palavras(linha):
        toks = tokens_cifra({"chars": [(c, 0, 0) for c in palavra]})
        anot = [t for t in toks if t["tipo"] == "anotacao" and t["txt"] not in "()/."]
        if not anot:
            return False
        if sum(ch.isalpha() for ch in palavra) >= 2:
            textuais += 1
    return textuais > 0


def eh_linha_cifra(linha):
    if linha["estilo"] != "negrito" or eh_rotulo(linha):
        return False
    return any(t["tipo"] == "acorde" for t in tokens_cifra(linha))


# ---------------------------------------------------------------- cabeçalho

def ler_cabecalho(txt_cab, n):
    txt_cab = re.sub(r"\s+", " ", txt_cab).strip()
    m = re.match(r"(?:\d+(?:\s*-\s*A)?\s+)?(.*)", txt_cab)
    resto = m.group(1)
    if "." not in resto:   # título sem ponto final (Amém Tríplice): termina antes do tom
        resto = re.sub(r"^(.*?)\s+(?=[A-G][#b]?-?\s+\d+/\d+)", r"\1. ", resto)
    corte = resto.rfind(".")
    if corte == -1:
        titulo, resto = resto, ""
    else:
        titulo, resto = resto[:corte], resto[corte + 1:]
    titulo = re.sub(r"\s+([!?,])", r"\1", titulo).strip(" .")

    tom = None
    mk = re.match(r"\s*([A-G][#b]?)\s*(-|m)?(?=\s|,|$)", resto)
    if mk:
        tom = mk.group(1) + ("m" if mk.group(2) else "")
        resto = resto[mk.end():]
    compassos = re.findall(r"\d+/\d+", resto)
    if compassos:
        resto = resto.replace(compassos[0], "", 1)
    obs = re.sub(r"\s+", " ", resto.replace(",", " ")).strip()
    return {
        "numero": n,
        "titulo": titulo_formatado(titulo),
        "tom": tom,
        "compasso": compassos[0] if compassos else None,
        "obs": obs,
    }


MINUSCULAS = {"a", "à", "ao", "aos", "as", "às", "com", "da", "das", "de", "do", "dos", "e",
              "em", "na", "nas", "no", "nos", "o", "os", "ou", "para", "pela", "pelas",
              "pelo", "pelos", "por", "que", "sem", "sob", "um", "uma"}


def titulo_formatado(t):
    res = []
    for i, p in enumerate(t.split()):
        baixa = p.lower()
        if i > 0 and baixa in MINUSCULAS:
            res.append(baixa)
        else:
            res.append("-".join(s[:1].upper() + s[1:].lower() for s in p.split("-")))
    return " ".join(res)


# ---------------------------------------------------------------- alinhamento

VOGAIS = set("aeiouáéíóúâêôãõàüy")
GRUPOS_INSEPARAVEIS = {"bl", "br", "ch", "cl", "cr", "dr", "fl", "fr", "gl", "gr", "lh", "nh",
                       "pl", "pr", "tr", "vr", "gu", "qu"}

BONUS_PALAVRA = 2.5     # início de palavra é preferido a meio de palavra (em pontos)
PENALIDADE_FIM = 1.5    # fim de palavra só ganha se estiver claramente mais perto
PENALIDADE_REPETIDA = 3.0   # dois acordes na mesma sílaba só quando nenhuma outra está perto


def inicios_silabas(palavra):
    """Índices onde começam as sílabas de uma palavra (aproximação para o português)."""
    w = palavra.lower()
    inicios = []
    for i in range(1, len(w)):
        if w[i] in VOGAIS and w[i - 1] not in VOGAIS and w[i - 1].isalpha():
            j = i - 1
            while j > 0 and w[j - 1] not in VOGAIS and w[j - 1].isalpha():
                j -= 1
            if j == 0 or not w[j - 1].isalpha():
                continue   # consoantes no início da palavra
            grupo = w[j:i]
            inicios.append(i - 2 if len(grupo) >= 2 and grupo[-2:] in GRUPOS_INSEPARAVEIS else i - 1)
    return inicios


def candidatos(chars):
    """Posições onde um acorde pode ser ancorado: (índice, x, ajuste_de_distância)."""
    cands = []
    i = 0
    while i < len(chars):
        if not chars[i][0].strip():
            i += 1
            continue
        fim = i
        while fim < len(chars) and chars[fim][0].strip():
            fim += 1
        palavra = "".join(c for c, _, _ in chars[i:fim])
        letras = [k for k, c in enumerate(palavra) if c.isalnum()]
        if letras:
            primeira = letras[0]
            cands.append((i + primeira, chars[i + primeira][1], -BONUS_PALAVRA))
            for s in inicios_silabas(palavra):
                if s > primeira:
                    cands.append((i + s, chars[i + s][1], 0.0))
        if fim == len(chars):
            cands.append((fim, chars[fim - 1][2], PENALIDADE_FIM))   # depois da última palavra
        i = fim
    return sorted(set(cands))


def alinhar(cifra, letra):
    """Combina uma linha de cifra com a linha de letra abaixo.

    Retorna (texto_chordpro, avisos). O PDF tem um desvio de cerca de uma letra entre a
    posição do acorde e a sílaba pretendida, então cada acorde é ancorado no início de
    sílaba mais próximo (com preferência por início de palavra), sempre avançando na linha.
    """
    avisos = []
    chars = list(letra["chars"]) if letra else []
    # remove recuo à esquerda (coro) e espaços finais
    while chars and not chars[0][0].strip():
        chars.pop(0)
    while chars and not chars[-1][0].strip():
        chars.pop()

    cands = candidatos(chars)
    anexos = [[] for _ in range(len(chars) + 1)]   # anexos[i] = marcas antes do char i
    anterior = -1
    for t in tokens_cifra(cifra) if cifra else []:
        marca = f"[{t['txt']}]" if t["tipo"] == "acorde" else f"[*{t['txt']}]"
        if t["tipo"] == "anotacao":
            avisos.append(f"anotação '{t['txt']}'")
        # acordes colados sobre a mesma sílaba (ex.: "B4 B") podem dividi-la, com uma penalidade
        livres = [(abs(x - t["x"]) + ajuste + (PENALIDADE_REPETIDA if idx == anterior else 0), idx)
                  for idx, x, ajuste in cands if idx >= anterior]
        i = min(livres)[1] if livres else len(chars)
        anexos[i].append(marca)
        anterior = i

    # monta o texto, colapsando espaços repetidos
    saida, anterior_espaco = [], False
    for i, (c, _, _) in enumerate(chars):
        espaco = not c.strip()
        if espaco and anterior_espaco:
            saida[-1] = "".join(anexos[i]) + saida[-1] if anexos[i] else saida[-1]
            continue
        saida.append("".join(anexos[i]) + (" " if espaco else c))
        anterior_espaco = espaco
    if anexos[len(chars)]:
        # acordes depois do fim da letra ficam separados por espaço
        saida.append(" " + " ".join(anexos[len(chars)]))
    return "".join(saida).strip(), avisos


# ---------------------------------------------------------------- hinos

def separar_hinos(linhas):
    """Divide as linhas em hinos, usando os cabeçalhos numerados em sequência 1..400.

    Também reconhece os hinos com sufixo A (ex.: "110-A", logo após o 110) e o Amém Tríplice final.
    numero é texto ("110", "110A", ""), arquivo é o nome do .cho sem extensão.
    """
    hinos, atual, proximo = [], None, 1
    for ln in linhas:
        t = texto(ln)
        m = re.match(r"\s*(\d{1,3})(\s*-\s*A)?\s+\S", t)
        novo = None
        if ln["estilo"] == "negrito" and m:
            n = int(m.group(1))
            if not m.group(2) and n == proximo:
                novo = {"numero": str(n), "arquivo": f"{n:03d}"}
                proximo += 1
            elif m.group(2) and n == proximo - 1:
                novo = {"numero": f"{n}A", "arquivo": f"{n:03d}A"}
        elif ln["estilo"] == "negrito" and re.match(r"\s*AMÉM TRÍPLICE", t):
            novo = {"numero": "", "arquivo": "amem"}
        if novo:
            atual = {**novo, "linhas": [ln]}
            hinos.append(atual)
        elif atual:
            atual["linhas"].append(ln)
    return hinos


def extensao(linha):
    """(x inicial, x final) dos caracteres não-brancos da linha."""
    visiveis = [(x0, x1) for c, x0, x1 in linha["chars"] if c.strip()]
    return visiveis[0][0], visiveis[-1][1]


def largura(linha):
    ini, fim = extensao(linha)
    return fim - ini


def deslocar(chars, novo_inicio):
    """Move uma linha quebrada para continuar a partir de novo_inicio (mantendo o recuo relativo)."""
    base = chars[0][1]
    return [(" ", novo_inicio - 2.5, novo_inicio)] + [(c, x0 - base + novo_inicio, x1 - base + novo_inicio)
                                                       for c, x0, x1 in chars]


def gap(a, b):
    """Tipo de separação entre duas linhas consecutivas: 'linha', 'estrofe' ou 'coluna'."""
    if a["pag"] != b["pag"] or a["col"] != b["col"]:
        return "coluna"
    dy = b["y"] - a["y"]
    # letra -> letra com uma linha vazia no meio: é a linha de cifra vazia de um verso sem acordes
    if dy < 2.5 * PASSO_LINHA and a["estilo"] != "negrito" and b["estilo"] != "negrito":
        return "linha"
    return "estrofe" if dy > LIMITE_GAP else "linha"


def eh_coro(estrofe):
    com_letra = [it for it in estrofe if it["letra"]]
    italicas = [it for it in com_letra if it["letra"]["estilo"] == "italico"]
    return bool(com_letra) and len(italicas) > len(com_letra) / 2


def regularizar_estrofes(estrofes, flags):
    """Corrige a diagramação irregular do PDF nas estrofes (fora o coro).

    - estrofes vizinhas que somadas dão o tamanho da maior: sobrou uma linha em branco, junta;
    - estrofe com 2 ou 3 vezes o tamanho típico das outras: faltou a linha em branco, divide.
    """
    def tamanho(e):
        return sum(1 for it in e if not it["rotulo"])

    # junta
    maior = max((tamanho(e) for e in estrofes if not eh_coro(e)), default=0)
    juntas = []
    for e in estrofes:
        ant = juntas[-1] if juntas else None
        if (ant and not eh_coro(ant) and not eh_coro(e) and tamanho(ant) < maior and tamanho(e) < maior
                and tamanho(ant) + tamanho(e) == maior):
            flags.append(f"estrofes de {tamanho(ant)} e {tamanho(e)} linhas unidas numa de {maior}")
            juntas[-1] = ant + e
        else:
            juntas.append(e)

    # divide
    res = []
    for k, e in enumerate(juntas):
        outras = Counter(tamanho(o) for j, o in enumerate(juntas) if j != k and not eh_coro(o) and tamanho(o))
        base = outras.most_common(1)[0][0] if outras else 0
        n = tamanho(e)
        if not eh_coro(e) and base >= 3 and n in (2 * base, 3 * base):
            flags.append(f"estrofe de {n} linhas dividida em {n // base} de {base}")
            pedaco, cont = [], 0
            for it in e:
                if cont == base and not it["rotulo"]:
                    res.append(pedaco)
                    pedaco, cont = [], 0
                pedaco.append(it)
                cont += 0 if it["rotulo"] else 1
            res.append(pedaco)
        else:
            res.append(e)
    return res


def processar_hino(h):
    lns = h["linhas"]
    flags = []

    # cabeçalho: a linha numerada + linhas em negrito coladas logo abaixo
    k = 1
    while k < len(lns) and gap(lns[k - 1], lns[k]) == "linha" and lns[k]["estilo"] == "negrito" \
            and not (k + 1 < len(lns) and gap(lns[k], lns[k + 1]) == "linha" and lns[k + 1]["estilo"] != "negrito"):
        k += 1
    cab = ler_cabecalho(" ".join(texto(l) for l in lns[:k]), h["numero"])
    corpo = lns[k:]

    # agrupa em "itens": (cifra, letra) — qualquer um pode faltar
    itens = []   # dict(cifra, letra, sep) ; sep = separação antes do item
    i = 0
    sep = "estrofe"
    while i < len(corpo):
        ln = corpo[i]
        prox = corpo[i + 1] if i + 1 < len(corpo) else None
        g_prox = gap(ln, prox) if prox else None
        if eh_linha_cifra(ln) or ln["estilo"] == "negrito":
            # linha só de anotação colada entre cifra e letra ("2ª vez"): vai para a cifra anterior
            if (not eh_linha_cifra(ln) and itens and itens[-1]["cifra"] is not None
                    and itens[-1]["letra"] is None and sep == "linha"):
                itens[-1]["extra"].append(texto(ln).strip())
                i += 1
                if prox and g_prox in ("linha", "coluna") and prox["estilo"] != "negrito":
                    itens[-1]["letra"] = prox
                    i += 1
                    sep = gap(prox, corpo[i]) if i < len(corpo) else None
                else:
                    sep = g_prox
                continue
            if eh_rotulo(ln):
                rotulo = re.sub(r"\s+", " ", texto(ln)).strip()
                if rotulo.isupper():
                    rotulo = rotulo.capitalize()
                itens.append({"cifra": None, "letra": None, "rotulo": rotulo, "sep": sep, "extra": []})
                i += 1
                sep = g_prox
                continue
            # verso longo demais para a coluna: cifra e letra quebram juntas em duas linhas
            #   cifra1 / cifra2 (curta) / letra1 / [letra2 (curta)]
            letra1 = corpo[i + 2] if i + 2 < len(corpo) else None
            if (prox and eh_linha_cifra(prox) and g_prox == "linha" and letra1
                    and letra1["estilo"] != "negrito" and gap(prox, letra1) == "linha"):
                fim1 = extensao(letra1)[1] + 2.5
                cifra = {**ln, "chars": ln["chars"] + deslocar(prox["chars"], fim1)}
                letra = letra1
                consumidas = 3
                letra2 = corpo[i + 3] if i + 3 < len(corpo) else None
                if (letra2 and letra2["estilo"] != "negrito" and gap(letra1, letra2) == "linha"
                        and largura(letra1) > 150 and largura(letra2) < 100):
                    letra = {**letra1, "chars": letra1["chars"] + deslocar(letra2["chars"], fim1)}
                    consumidas = 4
                flags.append(f"cifra e letra quebradas em duas linhas, reunidas: '{texto(letra).strip()}'")
                itens.append({"cifra": cifra, "letra": letra, "rotulo": None, "sep": sep, "extra": []})
                i += consumidas
                sep = gap(corpo[i - 1], corpo[i]) if i < len(corpo) else None
                continue

            item = {"cifra": ln, "letra": None, "rotulo": None, "sep": sep, "extra": []}
            # a letra correspondente vem logo abaixo (ou no topo da coluna seguinte)
            if prox and prox["estilo"] != "negrito" and g_prox in ("linha", "coluna"):
                item["letra"] = prox
                if g_prox == "coluna":
                    flags.append(f"cifra e letra separadas pela troca de coluna (pág. {ln['pag']})")
                i += 2
                sep = gap(prox, corpo[i]) if i < len(corpo) else None
            else:
                if prox and eh_linha_cifra(prox) and g_prox == "linha":
                    flags.append(f"duas linhas de cifra seguidas: '{texto(ln).strip()}' / '{texto(prox).strip()}'")
                i += 1
                sep = g_prox
            itens.append(item)
        else:
            if re.fullmatch(r"\s*\([^()]*\)\s*", texto(ln)):
                # linha inteira entre parênteses sem cifra: indicação ("(NA CRIAÇÃO)", "(bis)")
                itens.append({"cifra": None, "letra": None, "rotulo": texto(ln).strip(), "sep": sep, "extra": []})
            else:
                itens.append({"cifra": None, "letra": ln, "rotulo": None, "sep": sep, "extra": []})
            i += 1
            sep = g_prox

    # letra que começa com minúscula (ou após palavra hifenizada) logo após outra letra é
    # continuação quebrada pela largura da coluna
    unidos = []
    for it in itens:
        ant = unidos[-1] if unidos else None
        hifen = bool(ant and ant["letra"] and texto(ant["letra"]).rstrip().endswith("-"))
        if (ant and ant["letra"] and it["letra"] and it["cifra"] is None and it["sep"] == "linha"
                and (texto(it["letra"]).strip()[:1].islower() or hifen)):
            base = list(ant["letra"]["chars"])
            while base and not base[-1][0].strip():
                base.pop()
            fim_x = base[-1][2]
            inicio = [ch for ch in it["letra"]["chars"] if ch[0].strip()]
            desloc = (fim_x if hifen else fim_x + 2.5) - inicio[0][1]
            novos = ([] if hifen else [(" ", fim_x, fim_x + 2.5)]) + [(c, x0 + desloc, x1 + desloc) for c, x0, x1 in
                                                   it["letra"]["chars"][it["letra"]["chars"].index(inicio[0]):]]
            ant["letra"] = {**ant["letra"], "chars": base + novos}
            flags.append(f"linha de letra unida à anterior: '{texto(it['letra']).strip()}'")
            continue
        unidos.append(it)
    itens = unidos

    # estrofes: quebra em 'estrofe'; em 'coluna' decide pelo tamanho típico das estrofes
    blocos = [[]]
    for it in itens:
        if it["sep"] == "estrofe" and blocos[-1]:
            blocos.append([])
        blocos[-1].append(it)
    tamanhos = Counter(len(b) for b in blocos if b and not any(it["sep"] == "coluna" for it in b[1:]))
    tipico = tamanhos.most_common(1)[0][0] if tamanhos else None
    estrofes = []
    for b in blocos:
        atual = []
        for it in b:
            if it["sep"] == "coluna" and atual:
                ultimo = atual[-1]["letra"] or atual[-1]["cifra"]
                fim_coluna = ultimo["y"] > 700
                if tipico and len(atual) >= tipico or not fim_coluna:
                    flags.append(f"estrofe nova iniciada na troca de coluna/página (pág. {ultimo['pag']})")
                    estrofes.append(atual)
                    atual = []
                else:
                    flags.append(f"estrofe continuada na outra coluna/página (pág. {ultimo['pag']})")
            atual.append(it)
        if atual:
            estrofes.append(atual)
    estrofes = regularizar_estrofes(estrofes, flags)

    # monta o ChordPro
    out = [f"{{title: {cab['titulo']}}}"]
    if cab["numero"]:
        out.append(f"{{meta: numero {cab['numero']}}}")
    if not cab["tom"]:
        primeiro = next((t["txt"] for it in itens if it["cifra"] for t in tokens_cifra(it["cifra"])
                         if t["tipo"] == "acorde"), None)
        cab["tom"] = primeiro.strip("()") if primeiro else None
        flags.append(f"tom ausente no cabeçalho; usado o primeiro acorde ({cab['tom']})")
    if cab["tom"]:
        out.append(f"{{key: {cab['tom']}}}")
    if cab["compasso"]:
        out.append(f"{{time: {cab['compasso']}}}")
    else:
        flags.append("compasso ausente no cabeçalho")
    if cab["obs"]:
        out.append(f"{{comment: {cab['obs']}}}")
    paginas = sorted({l["pag"] for l in lns})
    out.append(f"{{meta: paginas {' '.join(map(str, paginas))}}}")

    for est in estrofes:
        coro = eh_coro(est)
        out.append("")
        if coro:
            out.append("{start_of_chorus}")
        for it in est:
            if it["rotulo"]:
                out.append(f"{{comment: {it['rotulo']}}}")
                continue
            linha, avisos = alinhar(it["cifra"], it["letra"])
            for extra in it["extra"]:
                linha += f" [*{extra}]"
            flags.extend(f"{a} em: {linha}" for a in avisos)
            out.append(linha)
        if coro:
            out.append("{end_of_chorus}")

    if not any(it["cifra"] for it in itens):
        flags.append("hino sem nenhuma cifra")
    return cab, "\n".join(out) + "\n", flags


def main():
    forcar = "--force" in sys.argv
    doc = pymupdf.open(PDF)
    hinos = separar_hinos(ler_linhas(doc))
    SAIDA.mkdir(exist_ok=True)
    todas_flags, gravados, mantidos = {}, 0, 0
    for h in hinos:
        cab, cho, flags = processar_hino(h)
        destino = SAIDA / f"{h['arquivo']}.cho"
        if destino.exists() and not forcar:
            mantidos += 1
        else:
            destino.write_text(cho, encoding="utf-8")
            gravados += 1
        if flags:
            todas_flags[h["arquivo"]] = flags
    FLAGS.write_text(json.dumps(todas_flags, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(hinos)} hinos encontrados; {gravados} gravados, {mantidos} mantidos (já existiam).")
    print(f"{len(todas_flags)} hinos com avisos -> {FLAGS.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
