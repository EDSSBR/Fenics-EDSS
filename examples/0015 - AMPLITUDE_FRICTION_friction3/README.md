# 0015 - AMPLITUDE_FRICTION_friction3

- **Carta(s):** *AMPLITUDE, *FRICTION
- **Fase:** Fase 1 — estática completa; Fase 9 — contato
- **Deck de origem:** `friction3.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D8
- **Descrição original do deck:** Structure: two blocks. Test objective: slipping friction contact. use of the iterative scaling solver for asymmetric matrices
- **O que exercita:** Contato com atrito e carga por amplitude; deck C3D8 pequeno. Compartilha o deck com *AMPLITUDE.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *AMPLITUDE: recusada; *FRICTION: recusada
- **Critério de aceite da fase (fase):** Mesmo deck no CCX 2.23: U, tensões e RF pela precisão de impressão / C4–C5–C6. Para GRAV e CENTRIF, conferir também a resultante (peso ou força centrífuga integrada). Pressão e área de contato, U e RF contra o CCX 2.23, com equilíbrio global obrigatório; Hertz cilindro–plano como benchmark analítico.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck não traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `friction3.inp`
- `friction3.dat.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0015_BCs.png](0015_BCs.png).
