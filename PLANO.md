# Plano: Site de Cifras do Hinário Novo Cântico

## Decisões tomadas

| Tema | Decisão |
|---|---|
| Tecnologia | Site estático (HTML, CSS e JavaScript puro), gerado a partir dos dados dos hinos, sem servidor |
| Acesso | Público, no GitHub Pages, e aberto aos buscadores (no início ficava fora deles, com `noindex`) |
| Notação | Acordes menores aparecem como `F#m`, não `F#-` |
| Transposição | Botões de + e − e um seletor de tom. A escolha entre sustenido e bemol segue o tom de destino |
| Busca | Por número, título e trecho da letra, ignorando acentos e maiúsculas |
| Recurso extra | Repertório do culto salvo no aparelho, com o tom escolhido para cada hino |
| Revisão | Um arquivo ChordPro por hino, validação automática e lista de suspeitos para revisão manual |
| Dispositivo | Pensado primeiro para celular |
| Hospedagem | Decidida depois. O resultado é uma pasta estática que funciona em qualquer serviço |

## Fase 1: Extração do PDF (Python + PyMuPDF)

1. **Ler as palavras com posição e fonte.** Para cada palavra, guardar página, coordenadas e fonte (negrito, itálico ou normal).
2. **Separar as colunas.** Dividir cada página pela metade e ler a coluna esquerda e depois a direita, de página em página. Assim, um hino que continua na outra coluna ou página fica inteiro.
3. **Achar os hinos.** O cabeçalho em negrito tem o formato `Nº TÍTULO. Tom Compasso`, e cada um abre um hino novo.
4. **Classificar as linhas.** Uma linha só de acordes em negrito é linha de cifra. As demais são letra, e as em itálico são coro.
5. **Alinhar cifra e sílaba.** Para cada acorde, usar a posição horizontal dele para achar o caractere da letra logo abaixo, medindo a largura real dos caracteres. Isso produz algo como `[E]Não vos demo[B]reis, Jesus vos [E]chama`. Acordes que passam do fim da letra vão para o final da linha.
6. **Normalizar.** Converter `F#-` em `F#m` (também em `C#-7`, `A-/G` e casos parecidos), juntar acordes grudados (`CF` vira `C F`, `F#-B` vira `F#m B`) e separar estrofes e coro.
7. **Gravar os arquivos.** Cada hino vira um `hinos/205.cho` (ChordPro) com metadados: `{title}`, `{key}`, `{time}` e `{start_of_chorus}`.

**Status: concluída** (`python tools/extrair.py`; `--force` regrava tudo). Resultado:

- 407 arquivos: os hinos 1 a 400, mais 110A, 237A, 281A, 325A, 354A, 400A (Ofertório) e `amem.cho` (Amém Tríplice).
- Letra e acordes conferem 100% com o PDF (os mesmos caracteres e a mesma sequência de acordes em cada hino).
- Particularidades tratadas:
  - O PDF desloca os acordes em até ±1 letra, então cada acorde é ancorado no início de sílaba mais próximo.
  - Cifra e letra longas quebram juntas na coluna e são reunidas numa linha só.
  - Linha de cifra vazia acima de verso sem acordes (não é quebra de estrofe).
  - Rótulos de seção (`{comment: Rapazes}`), marcações como `[*2ª vez]`, `°` e `ª` em corpo pequeno.
  - Sobras de um "substituir tudo" do autor (`mortE-` corrigido para `morte -`).
- Os avisos por hino ficam em `tools/extracao_flags.json`, que é a entrada da Fase 2.

## Fase 2: Validação e revisão

- Um script valida todos os hinos e gera o arquivo `revisao.md` com os casos suspeitos:
  - algum token de cifra que não é um acorde válido;
  - hino sem nenhum acorde, ou estrofe com acordes muito diferentes das outras;
  - primeiro e último acorde diferentes do tom declarado no cabeçalho (sinal fraco, só para conferir);
  - texto que sobrou fora de qualquer hino;
  - hinos que atravessam colunas ou páginas, para conferência visual.
- Para cada suspeito, é gerada uma imagem da página do PDF ao lado do resultado, para comparação.
- As correções são feitas direto no `.cho`. Esses arquivos passam a ser a **fonte oficial**. O PDF só é usado uma vez, e rodar a extração de novo nunca apaga correções.

**Status: ferramenta pronta** (`python tools/validar.py`; `--sem-imagens` reaproveita os recortes já gerados). Resultado:

- `revisao.md`: lista os hinos com *erro* ou *atenção*, do mais grave para o menos grave.
- `revisao/index.html`: cada hino com o recorte do PDF ao lado da versão extraída, com filtro por nível e busca por número.
- Um hino conferido sai da lista ao receber a linha `{meta: revisado sim}`.
- A extração passou a corrigir a diagramação irregular das estrofes: junta 6 + 2 numa de 8 e divide 16 em 8 + 8.
- Situação atual: 0 erros, 28 hinos com atenção (estrofes de tamanhos diferentes perto de troca de coluna) e o restante só com avisos informativos.
- Falta a revisão humana dos 28 hinos com atenção, mais uma amostra dos informativos.

## Fase 3: Build

- O script `build.py` lê os 400 `.cho` e gera:
  - `dist/hinos.json` com os hinos já processados (versos com os acordes e suas posições);
  - `dist/busca.json` com o índice de busca (número, título e letra sem acentos).
- O conteúdo total deve ficar em torno de 1 MB, o que permite carregar tudo de uma vez e buscar no próprio navegador, sem biblioteca de busca.

**Status: concluída** (`python tools/build.py`). Mudanças em relação ao planejado:

- Um único `dist/hinos.json` (578 KB, cerca de 120 KB comprimido), sem o `busca.json`. O navegador monta o índice de busca sem acentos ao carregar a página.
- O formato está documentado no topo do `tools/build.py`. Cada linha é uma lista de pares `[acorde, texto]`, e acordes que começam com `*` são anotações, que não são transpostas.
- O build valida os hinos antes de gerar o arquivo. Se algum tiver *erro*, ele para e aponta o arquivo e a linha. Avisos de atenção não impedem o build.
- O build também copia `site/` para `dist/`.
- Ordem dos hinos: de 1 a 400, cada hino seguido da sua variante A, e o Amém Tríplice no fim. O endereço de cada hino é `#/hino/205`, `#/hino/110A` ou `#/hino/amem`.

## Fase 4: Site (`dist/`)

**Páginas, numa única página com rotas por `#`:**

- **Início e busca.** Um campo de busca com resultados instantâneos. Um número exato vai direto para o hino, e na busca por letra o trecho encontrado aparece destacado. Logo abaixo fica a lista completa de 1 a 400.
- **Hino** (`#/hino/205`). Mostra o título, o tom atual e o compasso, com os controles **− [seletor de tom] +** e o botão "voltar ao original". Também tem o botão "adicionar ao repertório", que salva o tom atual.
- **Repertório** (`#/repertorio`). Lista ordenável, com opção de remover hinos. Cada hino abre já no tom salvo, e há navegação de anterior e próximo entre os hinos da lista.

**Como a cifra aparece:** cada acorde fica num bloco empilhado sobre a sílaba dele, como nos sites de cifra comuns. Assim o alinhamento continua certo em qualquer largura de tela e com quebra de linha no celular. O coro aparece recuado e em itálico.

**Transposição** (módulo `transpose.js`):

- Interpreta raiz, sufixo e baixo de cada acorde (`F#m7/C#`).
- Desloca a raiz e o baixo pelo número de semitons.
- Escolhe a grafia pelo tom de destino: tons com bemóis (F, Bb, Eb, Ab, Db) usam bemol, e os outros usam sustenido.
- Tem testes unitários com casos conhecidos.

**Armazenamento:** o repertório fica no `localStorage` do aparelho. Ficam guardados também o último tom usado em cada hino e o tamanho da fonte.

**Layout:** pensado para celular, com áreas de toque grandes, os controles de tom fixos no topo ao rolar e fonte legível. Sem frameworks, apenas HTML, CSS e JS puro.

**Status: concluída.** O código fica em `site/` (`index.html`, `app.js`, `transpose.js`, `style.css`, `sitemap.xml`) e o build gera `dist/`.

- O build gera `dist/hinos.js` (`window.HINOS = [...]`) em vez de `hinos.json`. Assim o site funciona também aberto direto do disco, com dois cliques no `dist/index.html`, sem servidor.
- Busca: o número exato vem primeiro; depois títulos; depois a letra, nesta ordem: frase exata, todas as palavras no mesmo verso, palavras espalhadas. Ignora acentos e maiúsculas e destaca as palavras encontradas.
- Hino:
  - na linha do título, os botões A− / A+ para o tamanho da letra;
  - abaixo, uma linha fixa no topo ao rolar, com os controles de tom − / seletor / +, o botão "↺" de voltar ao tom original (aparece quando o hino está transposto; em telas maiores que 430px mostra também o tom, "↺ E") e o botão "+ Repertório", que vira "✓ Repertório" preenchido quando o hino já está na lista; a descrição completa aparece ao passar o mouse e é lida pelos leitores de tela;
  - hífen quando um acorde largo separa as sílabas de uma palavra;
  - navegação para o hino anterior e o próximo;
  - o aparelho lembra o último tom usado em cada hino.
- Repertório:
  - cada hino fica salvo com o seu tom; dá para subir, descer, remover e limpar a lista;
  - aberto pelo repertório, o hino mostra a posição ("2 de 5") e navega dentro da lista, e uma mudança de tom fica salva no item.
- Página "Sobre" (`#/sobre`), aberta pelo ícone ⓘ na barra superior e por um link discreto no fim da lista do início: avisa que o site não é oficial da IPB, que se baseia num PDF amplamente disponível na internet e qual é a intenção do site.
- Com um hino aberto, a tela do aparelho não apaga sozinha (Wake Lock API).
- Buscadores: a página inicial tem descrição, endereço canônico, prévia de link (Open Graph) e `sitemap.xml`.
- Modo escuro automático, conforme a configuração do aparelho.
- Testes: `python tools/testar.py` roda `tests/transpose.html` (41 testes) e `tests/site.html` (33 testes de ponta a ponta), num Edge ou Chrome sem janela. A varredura transpõe todos os acordes dos 407 hinos nos 12 tons e abre os 407 hinos.

## Fase 5: Testes e publicação

- Testes da transposição, conferência visual de uma amostra (uns 20 hinos, incluindo os que atravessam colunas e páginas) e teste no celular.
- Um `README` explica como corrigir um hino (editar o `.cho` e rodar `build.py`) e como publicar a pasta `dist/` no GitHub Pages, no Netlify ou no Vercel.

**Status: concluída**, exceto a publicação, que depende de uma conta na hospedagem escolhida.

- `README.md`: explica o formato ChordPro, como corrigir um hino, os comandos, como testar no celular pela rede local, como publicar (recomendação: Netlify Drop) e os cuidados com acesso e direitos autorais.
- `.gitignore`: deixa de fora `dist/`, `revisao/` e `__pycache__/`, que são gerados.
- O build não depende mais do PyMuPDF, que só é necessário para extrair do PDF e gerar as imagens da revisão.
- Verificação final:
  - build do zero e 74 testes passando;
  - site servido por HTTP: todos os arquivos respondem 200, `hinos.js` tem 152 KB comprimido e `noindex` está presente;
  - conferência visual de hinos com notação incomum (139, 272, Amém Tríplice).
- Recomendação de hospedagem: Netlify Drop (arrastar a pasta `dist`). Assim só o site vai para a internet, e o PDF e os `.cho` não ficam expostos. O GitHub Pages gratuito exigiria um repositório público.

## Estrutura do projeto

```
hinario/
├─ Hinario_NC_Cifrado.pdf
├─ tools/        extrair.py · validar.py · build.py
├─ hinos/        001.cho … 400.cho   ← fonte oficial, editável
├─ site/         index.html · app.js · transpose.js · style.css
├─ dist/         resultado do build, é o que vai para publicação
└─ revisao.md
```

## Riscos

- **Alinhamento de acordes:** em alguns versos o acorde no PDF está um pouco fora da sílaba. A lista de suspeitos e a correção manual no `.cho` resolvem esses casos.
- **Direitos autorais:** o Novo Cântico tem direitos da editora. Manter o site fora dos buscadores reduz a exposição, mas não substitui uma autorização se o site for divulgado.
