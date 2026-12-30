# 0020 - SPRING_FREQUENCY_spring3

- **Carta(s):** *SPRING, *FREQUENCY
- **Fase:** Fase 2 — vínculos lineares; Fase 5 — modal e flambagem
- **Deck de origem:** `spring3.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D8, SPRINGA
- **Descrição original do deck:** Structure: spring + mass. Test objective: static calculation of a spring-mass system frequency calculation of a spring-mass system
- **O que exercita:** Mola + massa, estático e frequências. Compartilha com *FREQUENCY. Compartilha o deck com *SPRING (segundo passo, *FREQUENCY).
- **Status atual da(s) carta(s) no Fenics-EDSS:** *SPRING: recusada; *FREQUENCY: recusada
- **Critério de aceite da fase (fase):** Mesmo deck no CCX 2.23: U e RF pela precisão de impressão / C4–C5–C6; equilíbrio global; reação correta no nó dependente. Frequências até 0,5% contra o CCX 2.23 e contra a solução analítica de viga; flambagem até 1–2% contra Euler e contra o CCX.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `spring3.inp`
- `spring3.dat.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0020_BCs.png](0020_BCs.png).
