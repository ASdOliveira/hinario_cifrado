# Hinário Novo Cântico Cifrado

Site de cifras do Hinário Novo Cântico. Ele permite:

- buscar hinos por número, título ou trecho da letra;
- mudar o tom de qualquer hino;
- montar um repertório para o culto, com o tom escolhido para cada hino.

**Acesse:** <https://www.cifrahinario.mus.br/>

É um site estático, em HTML, CSS e JavaScript puro, sem servidor nem banco de dados. Foi pensado para o celular e também abre direto do disco (`dist/index.html`).

Contribuições são bem-vindas, seja corrigindo uma cifra ou melhorando o site. Veja [Como contribuir](#como-contribuir).

## Como funciona

```
Hinario_NC_Cifrado.pdf ──extrair.py──▶ hinos/*.cho ──build.py──▶ dist/ (o site)
                         (feito uma vez)  (fonte oficial,
                                          editada à mão)
```

- **`hinos/*.cho`** são a fonte oficial: um arquivo por hino, no formato [ChordPro](https://www.chordpro.org/). Toda correção é feita neles.
- **`dist/`** é o site pronto, gerado pelo build. Nunca é editado à mão nem vai para o repositório.

## Pastas

| Pasta / arquivo | O que é |
|---|---|
| `hinos/` | Os 407 hinos (1 a 400, as variantes 110A, 237A, 281A, 325A, 354A e 400A, e `amem.cho`) |
| `site/` | Código do site: `index.html`, `app.js`, `transpose.js`, `style.css` |
| `tools/` | Scripts em Python: `extrair.py`, `validar.py`, `build.py`, `testar.py` |
| `tests/` | Testes automáticos do site (rodados pelo `testar.py`) |
| `PLANO.md` | Plano e decisões do projeto |

## Requisitos

- **Python 3.10 ou mais novo.**
- **Microsoft Edge ou Google Chrome**, para os testes automáticos.
- **PyMuPDF**, só para extrair do PDF ou gerar as imagens da revisão (`pip install pymupdf`). O build e os testes não precisam dele.

## Como contribuir

### Encontrou um erro numa cifra ou letra?

**Opção 1: avise.** Abra uma [issue](https://github.com/ASdOliveira/hinario_cifrado/issues) com:
- o número do hino;
- o verso com o erro;
- como deveria ficar.

**Opção 2: corrija você mesmo, pelo navegador, sem instalar nada.**
1. Abra o arquivo do hino na pasta [`hinos/`](hinos). O hino 205, por exemplo, é `hinos/205.cho`.
2. Clique no lápis (*Edit this file*) e faça a correção. O formato está explicado logo abaixo.
3. Clique em *Commit changes…* e escolha *Propose changes*. Isso cria um *pull request*.
4. Depois de revisada e aceita, a correção entra no site automaticamente.

### Quer melhorar o site?

1. Faça um *fork* do repositório e clone-o no seu computador.
2. Gere o site e rode os testes:
   ```
   python tools/build.py
   python tools/testar.py
   ```
3. Abra `dist/index.html` no navegador para ver o resultado.
4. Envie um *pull request* descrevendo a mudança. Os testes precisam continuar passando.

Ideias e sugestões também podem ser registradas como [issue](https://github.com/ASdOliveira/hinario_cifrado/issues).

## Formato dos hinos (ChordPro)

```
{title: O Amor que Chama}
{meta: numero 205}
{key: E}                          ← tom original (a transposição parte dele)
{time: 2/2}
{meta: paginas 81}
{meta: revisado sim}              ← opcional: marca o hino como conferido

[E]Não vos demoreis, [B]Jesus vos [E]chama,    ← o acorde vem ANTES da sílaba
[C#m]Ele [B]chama [E]com amor.
                                               ← linha em branco = nova estrofe
{start_of_chorus}                              ← início do coro
[E]Não vos demoreis!
{end_of_chorus}                                ← fim do coro

{comment: Rapazes}                             ← rótulo de seção (não é cantado)
Quem [A]me [F#]socorre[B]rá? [*2ª vez]         ← [*...] = anotação, não muda com o tom
```

- **Acorde na sílaba errada:** recorte o `[X]` e cole antes da sílaba certa.
- **Acordes menores:** escreva com `m` (`F#m`, não `F#-`).
- **Acordes válidos:** `C`, `C#m`, `Bb`, `D7`, `E4`, `G/B`, `C#m/B`, `D#°`, `E5+`, `A7+` e outros nessa linha. Use também `(G` e `D)` para acordes opcionais entre parênteses.
- **Erros no arquivo:** se um `.cho` tiver um erro, como um colchete sem fechar ou um acorde inválido, o build para e mostra o arquivo e a linha.

## Comandos

| Comando | Para quê |
|---|---|
| `python tools/build.py` | Gera o site em `dist/`. Valida os hinos antes |
| `python tools/testar.py` | Roda os testes: transposição, busca, repertório, todos os hinos abrindo |
| `python tools/validar.py --sem-imagens` | Gera `revisao.md` e `revisao/index.html`, que listam os pontos suspeitos e mostram cada hino ao lado do PDF |
| `python tools/extrair.py` | Extrai do PDF **só os hinos que ainda não existem** em `hinos/` |

> ⚠️ **Nunca rode `python tools/extrair.py --force`.** Ele recria todos os `.cho` a partir do PDF e apaga todas as correções manuais.

### Testar no celular

Com o computador e o celular na mesma rede Wi-Fi:

```
python -m http.server 8000 -d dist
```

No celular, abra `http://IP-DO-COMPUTADOR:8000`. Para descobrir o IP no Windows, rode `ipconfig` e procure o "Endereço IPv4".

## Publicação

O site é publicado no **GitHub Pages** automaticamente. A cada alteração na branch `main`, o GitHub Actions (`.github/workflows/publicar.yml`):

1. roda o build;
2. roda os testes;
3. se tudo passar, publica a pasta `dist/`.

Se um hino tiver erro ou algum teste falhar, nada é publicado e o site continua na versão anterior.

**Configuração (uma vez só):** em *Settings → Pages → Build and deployment*, escolha *Source: GitHub Actions*.

**Domínio:** o site está em `www.cifrahinario.mus.br`, configurado em *Settings → Pages → Custom domain*. O endereço antigo (`asdoliveira.github.io/hinario_cifrado`) e o domínio sem `www` redirecionam para ele. Se o domínio mudar, atualize também o `site/index.html` (endereço canônico e `og:url`) e o `site/sitemap.xml`.

Como o site é só a pasta `dist/`, ele também funciona em qualquer outra hospedagem de site estático, como Netlify ou Cloudflare Pages.

## Bom saber

- **O repertório fica salvo no aparelho** (no armazenamento do navegador):
  - não é compartilhado entre pessoas nem entre aparelhos;
  - limpar os dados do navegador apaga o repertório.
- **O site lembra o último tom usado em cada hino** naquele aparelho. O botão "↺" volta ao tom original.
- **Com um hino aberto, a tela não apaga sozinha.** Funciona nos navegadores atuais com o site publicado (HTTPS); aberto direto do disco, a tela apaga normalmente.
- **Grafia dos acordes:** segue o tom de destino. Tons com bemóis (F, Bb, Eb, Ab, Db) usam bemol; os demais usam sustenido.
- **Buscadores:** o site pode ser indexado. A página inicial tem descrição e prévia de link (`site/index.html`), e o `site/sitemap.xml` é enviado ao Google pelo Search Console. Como os hinos são abertos por endereços com `#` (`#/hino/205`), o Google indexa só a página inicial, não cada hino.

## Direitos autorais

As letras e cifras do Hinário Novo Cântico têm direitos autorais da editora. Questões sobre direitos podem ser enviadas por meio de uma [issue](https://github.com/ASdOliveira/hinario_cifrado/issues).
