/* Transposição de acordes.
 *
 * Um deslocamento é um número de semitons de 0 a 11 em relação ao tom original.
 * A grafia (sustenido ou bemol) segue o tom de destino: em F, Bb, Eb... usa bemóis;
 * nos demais, sustenidos. Deslocamento 0 devolve os acordes exatamente como no hinário.
 */
(function (global) {
  'use strict';

  const SUSTENIDOS = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'];
  const BEMOIS = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B'];
  const INDICE = {
    'B#': 0, C: 0, 'C#': 1, Db: 1, D: 2, 'D#': 3, Eb: 3, E: 4, Fb: 4, 'E#': 5, F: 5,
    'F#': 6, Gb: 6, G: 7, 'G#': 8, Ab: 8, A: 9, 'A#': 10, Bb: 10, B: 11, Cb: 11,
  };
  // nome de cada tom no seletor, pelo índice da tônica
  const TONS_MAIORES = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];
  const TONS_MENORES = ['Cm', 'C#m', 'Dm', 'Ebm', 'Em', 'Fm', 'F#m', 'Gm', 'G#m', 'Am', 'Bbm', 'Bm'];
  const TONS_COM_BEMOL = new Set(['F', 'Bb', 'Eb', 'Ab', 'Db', 'Dm', 'Gm', 'Cm', 'Fm', 'Bbm', 'Ebm']);

  function partesTom(tom) {
    const m = /^([A-G][#b]?)(m?)$/.exec(tom || '');
    return m ? { tonica: m[1], menor: m[2] === 'm' } : null;
  }

  function normalizarDesloc(semitons) {
    return ((semitons % 12) + 12) % 12;
  }

  /** Nome do tom resultante: nomeTom('E', 2) -> 'F#'; nomeTom('Dm', 1) -> 'Ebm'. */
  function nomeTom(tomOriginal, semitons) {
    const p = partesTom(tomOriginal);
    if (!p) return tomOriginal;
    const i = normalizarDesloc(INDICE[p.tonica] + semitons);
    return (p.menor ? TONS_MENORES : TONS_MAIORES)[i];
  }

  function usaBemol(tomDestino) {
    return TONS_COM_BEMOL.has(tomDestino);
  }

  function transporNota(nota, semitons, bemol) {
    const i = INDICE[nota];
    if (i === undefined) return nota;
    return (bemol ? BEMOIS : SUSTENIDOS)[normalizarDesloc(i + semitons)];
  }

  /** Transpõe um acorde ('F#m7/C#', '(G', 'D)', 'E5+'). Anotações ('*2ª vez') não mudam. */
  function transporAcorde(acorde, semitons, bemol) {
    semitons = normalizarDesloc(semitons);
    if (!acorde || semitons === 0 || acorde[0] === '*') return acorde;
    return acorde.replace(/(^\(?|\/)([A-G][#b]?)/g,
      (_, antes, nota) => antes + transporNota(nota, semitons, bemol));
  }

  /** Os 12 tons possíveis para um hino, na ordem cromática a partir de C: [{desloc, nome}]. */
  function opcoesDeTom(tomOriginal) {
    const p = partesTom(tomOriginal);
    if (!p) return [{ desloc: 0, nome: tomOriginal }];
    const base = INDICE[p.tonica];
    const opcoes = [];
    for (let i = 0; i < 12; i++) {
      const desloc = normalizarDesloc(i - base);
      opcoes.push({ desloc, nome: nomeTom(tomOriginal, desloc) });
    }
    return opcoes;
  }

  global.Transpor = { nomeTom, usaBemol, transporAcorde, opcoesDeTom, normalizarDesloc };
})(typeof window !== 'undefined' ? window : globalThis);
