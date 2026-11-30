/* Hinário: busca, página do hino com transposição e repertório.
 *
 * Rotas (pelo # do endereço):
 *   #/                  início e busca
 *   #/hino/205          hino (no último tom usado neste aparelho)
 *   #/hino/205?rep=2    hino aberto a partir do 3º item do repertório (no tom salvo nele)
 *   #/repertorio        repertório
 *   #/sobre             sobre o site (link discreto no fim da lista do início)
 */
(function () {
  'use strict';

  const HINOS = window.HINOS || [];
  const T = window.Transpor;
  const POR_ID = new Map(HINOS.map((h, i) => [h.id, i]));
  const app = document.getElementById('app');

  // ---------------------------------------------------------------- armazenamento local
  // localStorage pode estar indisponível (navegação privada, bloqueio): o site funciona sem ele.
  const guardado = {
    ler(chave, padrao) {
      try {
        const v = localStorage.getItem('hinario.' + chave);
        return v === null ? padrao : JSON.parse(v);
      } catch (e) {
        return padrao;
      }
    },
    gravar(chave, valor) {
      try {
        localStorage.setItem('hinario.' + chave, JSON.stringify(valor));
      } catch (e) { /* sem armazenamento: segue só em memória */ }
    },
  };

  // repertório: [{id, d}] onde d = deslocamento em semitons (0 = tom original)
  let repertorio = guardado.ler('repertorio', []).filter(r => r && POR_ID.has(r.id));
  const tonsUsados = guardado.ler('tons', {});   // {id: deslocamento}
  let fonte = guardado.ler('fonte', 19);

  function salvarRepertorio() {
    guardado.gravar('repertorio', repertorio);
    atualizarContador();
  }

  function atualizarContador() {
    const el = document.getElementById('cont-rep');
    el.textContent = repertorio.length;
    el.hidden = repertorio.length === 0;
  }

  function aplicarFonte() {
    document.documentElement.style.setProperty('--fs', fonte + 'px');
  }

  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // ---------------------------------------------------------------- busca
  // Normaliza caractere a caractere (sem acento, minúsculo) para que as posições no texto
  // normalizado sejam as mesmas do original e o destaque caia no lugar certo.
  function normChar(c) {
    const n = c.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    return n.length === 1 ? n : (n[0] || ' ');
  }
  const normalizar = s => Array.from(s, normChar).join('');
  const palavras = q => normalizar(q).split(/[^a-z0-9ºª]+/).filter(Boolean);
  const textoLinha = l => (Array.isArray(l) ? l.map(s => s[1]).join('') : '');
  const semPontuacao = s => ' ' + s.replace(/[^a-z0-9ºª]+/g, ' ').trim() + ' ';

  let indice = null;
  function montarIndice() {
    indice = HINOS.map(h => {
      const linhas = h.e.flatMap(e => e.l).map(textoLinha)
        .map(t => t.replace(/\s+/g, ' ').trim()).filter(Boolean);
      return {
        h,
        titulo: normalizar(h.t),
        linhas,
        linhasNorm: linhas.map(normalizar),
        tudo: normalizar(h.t + ' ' + linhas.join(' ')),
        tudoLimpo: semPontuacao(normalizar(linhas.join(' '))),
      };
    });
  }

  /** Resultados em ordem: número exato, número que começa igual, título, letra
   *  (na letra: frase exata, depois todas as palavras no mesmo verso, depois espalhadas). */
  function buscar(consulta) {
    if (!indice) montarIndice();
    const termo = consulta.trim();
    const numero = /^\d{1,3}a?$/i.test(termo) ? termo.toUpperCase() : null;
    const ps = palavras(termo);
    const frase = ' ' + ps.join(' ') + ' ';
    const res = [];
    for (const it of indice) {
      let nivel = -1;
      let linha = -1;
      if (numero && it.h.n.toUpperCase() === numero) nivel = 0;
      else if (numero && it.h.n.startsWith(numero)) nivel = 1;
      else if (ps.length && ps.every(p => it.titulo.includes(p))) nivel = 2;
      else if (ps.length && ps.every(p => it.tudo.includes(p))) {
        let melhor = -1;   // verso com mais palavras da busca, para o trecho
        it.linhasNorm.forEach((ln, i) => {
          const n = ps.filter(p => ln.includes(p)).length + (semPontuacao(ln).includes(frase) ? 1 : 0);
          if (n > melhor) { melhor = n; linha = i; }
        });
        nivel = it.tudoLimpo.includes(frase) ? 3 : melhor >= ps.length ? 4 : 5;
      }
      if (nivel >= 0) res.push({ it, nivel, linha });
    }
    return res.sort((a, b) => a.nivel - b.nivel);   // sort estável: mantém a ordem do hinário
  }

  function destacar(original, ps) {
    if (!ps.length) return esc(original);
    const norm = normalizar(original);
    const marcado = new Array(original.length).fill(false);
    for (const p of ps) {
      for (let i = norm.indexOf(p); i >= 0; i = norm.indexOf(p, i + p.length)) {
        for (let k = i; k < i + p.length; k++) marcado[k] = true;
      }
    }
    let out = '';
    let dentro = false;
    for (let i = 0; i < original.length; i++) {
      if (marcado[i] !== dentro) {
        out += marcado[i] ? '<mark>' : '</mark>';
        dentro = marcado[i];
      }
      out += esc(original[i]);
    }
    return out + (dentro ? '</mark>' : '');
  }

  // ---------------------------------------------------------------- tela: início
  let consulta = '';

  function itemLista(h, conteudo) {
    return `<li><a href="#/hino/${encodeURIComponent(h.id)}"><span class="num">${esc(h.n || '–')}</span>` +
      `<span>${conteudo}</span></a></li>`;
  }

  function telaInicio() {
    document.title = 'Hinário Novo Cântico Cifrado';
    app.innerHTML = `
      <div class="busca">
        <input id="q" type="search" placeholder="Número, título ou trecho da letra" aria-label="Buscar hino"
               autocomplete="off" autocorrect="off" spellcheck="false" enterkeyhint="search" value="${esc(consulta)}">
        <p class="dica" id="dica" aria-live="polite"></p>
      </div>
      <ul class="lista" id="resultados"></ul>
      <footer class="rodape"><a href="#/sobre">Sobre este site</a></footer>`;
    const q = document.getElementById('q');
    q.addEventListener('input', () => {
      consulta = q.value;
      mostrarResultados();
    });
    q.addEventListener('keydown', e => {
      if (e.key !== 'Enter') return;
      const primeiro = document.querySelector('#resultados a');
      if (primeiro) location.hash = primeiro.getAttribute('href');
    });
    mostrarResultados();
    // no computador já deixa o cursor na busca; no celular não, para o teclado não cobrir a lista
    if (matchMedia('(pointer: fine)').matches) q.focus();
  }

  function mostrarResultados() {
    const ul = document.getElementById('resultados');
    const dica = document.getElementById('dica');
    if (!consulta.trim()) {
      dica.textContent = `${HINOS.length} hinos`;
      ul.innerHTML = HINOS.map(h => itemLista(h, esc(h.t))).join('');
      return;
    }
    const res = buscar(consulta);
    const ps = palavras(consulta);
    dica.textContent = res.length ? `${res.length} resultado${res.length > 1 ? 's' : ''}` : '';
    if (!res.length) {
      ul.innerHTML = '<li class="vazio">Nenhum hino encontrado.</li>';
      return;
    }
    ul.innerHTML = res.slice(0, 100).map(({ it, nivel, linha }) => {
      const titulo = destacar(it.h.t, nivel === 2 ? ps : []);
      const trecho = nivel >= 3 && linha >= 0
        ? `<span class="trecho">${destacar(it.linhas[linha], ps)}</span>` : '';
      return itemLista(it.h, titulo + trecho);
    }).join('');
  }

  // ---------------------------------------------------------------- tela: hino
  /** Uma linha vira blocos [acorde em cima, texto embaixo]. Cada palavra é um bloco,
   *  para a linha poder quebrar entre palavras em telas estreitas. */
  function renderLinha(linha, desloc, bemol) {
    if (!Array.isArray(linha)) return `<div class="comentario">${esc(linha.com)}</div>`;
    const pedacos = [];
    for (const [acorde, texto] of linha) {
      const partes = texto.match(/\S+\s*|\s+/g) || [''];
      partes.forEach((t, i) => pedacos.push({ acorde: i === 0 ? acorde : '', texto: t }));
    }
    const html = pedacos.map((p, i) => {
      const prox = pedacos[i + 1];
      const meioDaPalavra = p.texto && !/\s$/.test(p.texto) && prox && /^\S/.test(prox.texto);
      let b = '<b></b>';
      if (p.acorde) {
        const anotacao = p.acorde[0] === '*';
        b = anotacao
          ? `<b class="anot">${esc(p.acorde.slice(1))}</b>`
          : `<b>${esc(T.transporAcorde(p.acorde, desloc, bemol))}</b>`;
      }
      return `<span class="s${meioDaPalavra ? ' mw' : ''}">${b}<span>${p.texto ? esc(p.texto) : ' '}</span></span>`;
    }).join('');
    const semAcordes = !linha.some(([a]) => a);
    return `<div class="l${semAcordes ? ' sem-acordes' : ''}">${html}</div>`;
  }

  /** Quando o acorde é mais largo que a sílaba no meio da palavra, mostra um hífen. */
  function hifenizar(raiz) {
    for (const s of raiz.querySelectorAll('.s.mw')) {
      s.classList.remove('hifen');
      const acorde = s.firstElementChild;
      const texto = s.lastElementChild;
      if (acorde.textContent && acorde.getBoundingClientRect().width > texto.getBoundingClientRect().width + 1) {
        s.classList.add('hifen');
      }
    }
  }

  function linkHino(h, sufixo, rotulo, classe) {
    const href = `#/hino/${encodeURIComponent(h.id)}${sufixo}`;
    return `<a class="botao ${classe}" href="${href}"><span>${rotulo}</span></a>`;
  }

  function telaHino(id, params) {
    const pos = POR_ID.get(id);
    if (pos === undefined) {
      app.innerHTML = '<p class="vazio">Hino não encontrado. <a href="#/">Voltar ao início</a></p>';
      return;
    }
    const h = HINOS[pos];
    // aberto a partir do repertório? então o tom vem (e é salvo) no item do repertório
    const iRep = params.has('rep') ? Number(params.get('rep')) : -1;
    const daLista = repertorio[iRep] && repertorio[iRep].id === id ? iRep : -1;
    let desloc = daLista >= 0 ? repertorio[daLista].d : (tonsUsados[id] || 0);

    document.title = `${h.n ? h.n + ' · ' : ''}${h.t} · Hinário`;
    const info = [h.k && `Tom original ${h.k}`, h.c, h.obs].filter(Boolean).join(' · ');

    let navegacao;
    let faixa = '';
    if (daLista >= 0) {
      const ant = repertorio[daLista - 1];
      const prox = repertorio[daLista + 1];
      const hAnt = ant && HINOS[POR_ID.get(ant.id)];
      const hProx = prox && HINOS[POR_ID.get(prox.id)];
      faixa = `<div class="faixa-rep"><span>Repertório · ${daLista + 1} de ${repertorio.length}</span>` +
        '<a href="#/repertorio">ver lista</a></div>';
      navegacao = (hAnt ? linkHino(hAnt, `?rep=${daLista - 1}`, `← ${esc(hAnt.n || hAnt.t)}`, '') : '<span></span>') +
        (hProx ? linkHino(hProx, `?rep=${daLista + 1}`, `${esc(hProx.n || hProx.t)} →`, '') : '<span></span>');
    } else {
      const hAnt = HINOS[pos - 1];
      const hProx = HINOS[pos + 1];
      navegacao = (hAnt ? linkHino(hAnt, '', `← ${esc(hAnt.n || hAnt.t)}`, '') : '<span></span>') +
        (hProx ? linkHino(hProx, '', `${esc(hProx.n || hProx.t)} →`, '') : '<span></span>');
    }

    const opcoes = T.opcoesDeTom(h.k)
      .map(o => `<option value="${o.desloc}">${esc(o.nome)}</option>`).join('');

    app.innerHTML = `
      <div class="cabeca">
        ${h.n ? `<div class="num">Hino ${esc(h.n)}</div>` : ''}
        <div class="linha-titulo">
          <h1>${esc(h.t)}</h1>
          <div class="fonte">
            <button class="botao discreto" id="fonte-menos" aria-label="Diminuir a letra">A−</button>
            <button class="botao discreto" id="fonte-mais" aria-label="Aumentar a letra">A+</button>
          </div>
        </div>
        <div class="info">${esc(info)}</div>
        ${faixa}
      </div>
      <div class="controles">
        <div class="tom" role="group" aria-label="Tom">
          <button class="botao" id="menos" aria-label="Meio tom abaixo">−</button>
          <select id="tom" aria-label="Tom">${opcoes}</select>
          <button class="botao" id="mais" aria-label="Meio tom acima">+</button>
        </div>
        <button class="botao discreto original" id="original" hidden
                aria-label="Voltar ao tom original (${esc(h.k)})" title="Voltar ao tom original">↺<span class="tom-original"> ${esc(h.k)}</span></button>
        <button class="botao botao-rep" id="botao-rep"></button>
      </div>
      <article class="letra" id="letra"></article>
      <nav class="navegacao" aria-label="Outros hinos">${navegacao}</nav>`;

    const letra = document.getElementById('letra');
    const seletor = document.getElementById('tom');
    const botaoOriginal = document.getElementById('original');
    const botaoRep = document.getElementById('botao-rep');

    function desenhar() {
      const destino = T.nomeTom(h.k, desloc);
      const bemol = T.usaBemol(destino);
      letra.innerHTML = h.e.map(e =>
        `<section class="estrofe${e.coro ? ' coro' : ''}">${e.l.map(l => renderLinha(l, desloc, bemol)).join('')}</section>`
      ).join('');
      seletor.value = String(desloc);
      botaoOriginal.hidden = desloc === 0;
      hifenizar(letra);
      atualizarBotaoRep();
    }

    function mudarTom(novo) {
      desloc = T.normalizarDesloc(novo);
      if (daLista >= 0) {
        repertorio[daLista].d = desloc;
        salvarRepertorio();
      } else {
        if (desloc) tonsUsados[id] = desloc;
        else delete tonsUsados[id];
        guardado.gravar('tons', tonsUsados);
      }
      desenhar();
    }

    function atualizarBotaoRep() {
      const naLista = repertorio.some(r => r.id === id);
      const descricao = naLista
        ? 'No repertório (tocar para remover)'
        : `Adicionar ao repertório em ${T.nomeTom(h.k, desloc)}`;
      botaoRep.textContent = naLista ? '✓ Repertório' : '+ Repertório';
      botaoRep.title = descricao;
      botaoRep.setAttribute('aria-label', descricao);
      botaoRep.setAttribute('aria-pressed', String(naLista));
    }

    document.getElementById('menos').onclick = () => mudarTom(desloc - 1);
    document.getElementById('mais').onclick = () => mudarTom(desloc + 1);
    seletor.onchange = () => mudarTom(Number(seletor.value));
    botaoOriginal.onclick = () => mudarTom(0);
    document.getElementById('fonte-menos').onclick = () => mudarFonte(-1);
    document.getElementById('fonte-mais').onclick = () => mudarFonte(+1);
    botaoRep.onclick = () => {
      if (repertorio.some(r => r.id === id)) {
        repertorio = repertorio.filter(r => r.id !== id);
        salvarRepertorio();
        // o índice ?rep= deixou de valer: volta para a lista
        if (daLista >= 0) { location.hash = '#/repertorio'; return; }
      } else {
        repertorio.push({ id, d: desloc });
        salvarRepertorio();
      }
      atualizarBotaoRep();
    };

    function mudarFonte(passo) {
      fonte = Math.min(30, Math.max(14, fonte + passo));
      guardado.gravar('fonte', fonte);
      aplicarFonte();
      hifenizar(letra);
    }

    desenhar();
  }

  // ---------------------------------------------------------------- tela sempre ligada
  // Com um hino aberto, a tela não apaga sozinha (Wake Lock API). O navegador solta a trava
  // quando a aba fica oculta, então ela é pedida de novo ao voltar. Sem suporte (navegador
  // antigo, arquivo aberto do disco), nada acontece.
  let trava = null;

  async function manterTelaLigada(ligar) {
    if (!ligar) {
      if (trava) trava.release().catch(() => {});
      trava = null;
      return;
    }
    if (trava || !('wakeLock' in navigator) || document.visibilityState !== 'visible') return;
    try {
      trava = await navigator.wakeLock.request('screen');
      trava.addEventListener('release', () => { trava = null; });
    } catch (e) { /* recusado (economia de bateria, sem permissão): segue normal */ }
  }

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && telaAtual === 'hino') manterTelaLigada(true);
  });

  // ---------------------------------------------------------------- tela: repertório
  function telaRepertorio() {
    document.title = 'Repertório · Hinário';
    if (!repertorio.length) {
      app.innerHTML = `
        <h1 class="titulo-pagina">Repertório</h1>
        <p class="vazio">Nenhum hino no repertório ainda. Abra um hino, escolha o tom e toque em
        “Adicionar ao repertório”.</p>`;
      return;
    }
    const itens = repertorio.map((r, i) => {
      const h = HINOS[POR_ID.get(r.id)];
      const tom = T.nomeTom(h.k, r.d);
      return `
        <li>
          <a class="abrir" href="#/hino/${encodeURIComponent(r.id)}?rep=${i}">
            <strong>${h.n ? esc(h.n) + ' · ' : ''}${esc(h.t)}</strong>
            <small>Tom <span class="tom-rep">${esc(tom)}</span>${r.d ? ' · original ' + esc(h.k) : ''}</small>
          </a>
          <button class="botao discreto" data-acao="subir" data-i="${i}" aria-label="Subir" ${i === 0 ? 'disabled' : ''}>↑</button>
          <button class="botao discreto" data-acao="descer" data-i="${i}" aria-label="Descer" ${i === repertorio.length - 1 ? 'disabled' : ''}>↓</button>
          <button class="botao discreto" data-acao="remover" data-i="${i}" aria-label="Remover">✕</button>
        </li>`;
    }).join('');
    app.innerHTML = `
      <h1 class="titulo-pagina">Repertório</h1>
      <p class="dica">Salvo neste aparelho. Toque num hino para abrir no tom escolhido.</p>
      <ol class="rep" id="lista-rep">${itens}</ol>
      <button class="botao" id="limpar">Limpar repertório</button>`;

    document.getElementById('lista-rep').onclick = e => {
      const botao = e.target.closest('button[data-acao]');
      if (!botao) return;
      const i = Number(botao.dataset.i);
      const acao = botao.dataset.acao;
      if (acao === 'remover') repertorio.splice(i, 1);
      else {
        const j = acao === 'subir' ? i - 1 : i + 1;
        [repertorio[i], repertorio[j]] = [repertorio[j], repertorio[i]];
      }
      salvarRepertorio();
      telaRepertorio();
    };
    document.getElementById('limpar').onclick = () => {
      if (!confirm('Tirar todos os hinos do repertório?')) return;
      repertorio = [];
      salvarRepertorio();
      telaRepertorio();
    };
  }

  // ---------------------------------------------------------------- tela: sobre
  function telaSobre() {
    document.title = 'Sobre · Hinário';
    app.innerHTML = `
      <article class="sobre">
        <h1 class="titulo-pagina">Sobre este site</h1>
        <p>Este <strong>não é um site oficial</strong> da Igreja Presbiteriana do Brasil (IPB).</p>
        <p>As letras e cifras foram tiradas de um PDF do Hinário Novo Cântico cifrado, amplamente
        disponível na internet.</p>
        <p>A intenção é ajudar quem toca e canta: encontrar um hino rapidamente, pelo número, título
        ou trecho da letra, mudar o tom com um toque e montar o repertório do culto.</p>
        <p>Os direitos das letras e músicas pertencem aos seus autores e detentores.</p>
        <p>Encontrou um erro numa cifra ou letra? O projeto é aberto e as correções são bem-vindas:
        <a href="https://github.com/ASdOliveira/hinario_cifrado" target="_blank" rel="noopener">github.com/ASdOliveira/hinario_cifrado</a>.</p>
        <p><a href="#/">← Voltar aos hinos</a></p>
      </article>`;
  }

  // ---------------------------------------------------------------- rotas
  let telaAtual = null;
  let rolagemInicio = 0;   // ao voltar de um hino, a lista volta para onde estava

  function rota() {
    if (!HINOS.length) {
      app.innerHTML = '<p class="aviso">Os hinos não foram carregados. Rode <code>python tools/build.py</code>.</p>';
      return;
    }
    if (telaAtual === 'inicio') rolagemInicio = window.scrollY;
    const [caminho, consultaUrl] = (location.hash.slice(1) || '/').split('?');
    const params = new URLSearchParams(consultaUrl || '');
    const partes = caminho.split('/').filter(Boolean);
    if (partes[0] === 'hino' && partes[1]) {
      telaAtual = 'hino';
      telaHino(decodeURIComponent(partes[1]), params);
      window.scrollTo(0, 0);
    } else if (partes[0] === 'repertorio') {
      telaAtual = 'repertorio';
      telaRepertorio();
      window.scrollTo(0, 0);
    } else if (partes[0] === 'sobre') {
      telaAtual = 'sobre';
      telaSobre();
      window.scrollTo(0, 0);
    } else {
      telaAtual = 'inicio';
      telaInicio();
      window.scrollTo(0, rolagemInicio);
    }
    manterTelaLigada(telaAtual === 'hino');
  }

  let quadro = 0;
  window.addEventListener('resize', () => {
    cancelAnimationFrame(quadro);
    quadro = requestAnimationFrame(() => {
      const letra = document.getElementById('letra');
      if (letra) hifenizar(letra);
    });
  });
  window.addEventListener('hashchange', rota);

  aplicarFonte();
  atualizarContador();
  rota();
})();
