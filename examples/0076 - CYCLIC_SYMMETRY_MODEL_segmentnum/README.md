# 0076 - CYCLIC_SYMMETRY_MODEL_segmentnum

- **Carta(s):** *CYCLIC SYMMETRY MODEL, *SELECT CYCLIC SYMMETRY MODES
- **Fase:** Fase 11 — cobertura estrutural restante
- **Deck de origem:** `segmentnum.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D20
- **Descrição original do deck:** Structure: disk segment Test objective: cyclic symmetry element numbering gap
- **O que exercita:** Simetria cíclica de segmento de disco.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *CYCLIC SYMMETRY MODEL: recusada; *SELECT CYCLIC SYMMETRY MODES: recusada
- **Critério de aceite da fase (fase):** Cada deck da suíte oficial classificado como aprovado, recusado com erro explícito ou falha; nenhum aceite silencioso.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `segmentnum.inp`
- `segmentnum.dat.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0076_BCs.png](0076_BCs.png).
