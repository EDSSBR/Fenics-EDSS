# 0075 - USER_SECTION_freq_test

- **Carta(s):** *USER SECTION
- **Fase:** Fase 11 — cobertura estrutural restante
- **Deck de origem:** `freq_test.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** US3
- **Descrição original do deck:** freq analysis results ccx vs. abq ccx No.    f 1 0.3971608E+00 2 0.1575568E+01 3 0.2516759E+01 4 0.5304120E+01 5 0.7309380E+01 6 0.8332415E+01 7 0.9185346E+01 8 0.1082032E+02 9 0.1333986E+02 10 0.1564534E+02 abq No.    f 1  0.39720 2  1.5722 3  2.5122 4  5.2910 5  7.2713 6  8.4178 7  9.0121 8  10.782 9  13.211 10 15.493
- **O que exercita:** Seção de usuário.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *USER SECTION: recusada
- **Critério de aceite da fase (fase):** Cada deck da suíte oficial classificado como aprovado, recusado com erro explícito ou falha; nenhum aceite silencioso.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. O módulo E (2.1e+11) sugere Pa (SI m–N–kg–s).
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `freq_test.inp`
- `freq_test.dat.ref`
- `freq_test.frd.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0075_BCs.png](0075_BCs.png).
