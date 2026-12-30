# 0011 - DENSITY_achtelg

- **Carta(s):** *DENSITY
- **Fase:** Fase 0 — validador estrito + *DENSITY
- **Deck de origem:** `achtelg.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D20R
- **Descrição original do deck:** Structure: cube. Test objective: gravity load.
- **O que exercita:** Cubo sob gravidade (*DLOAD GRAV). Também traz *HEADING, *NODE PRINT e *EL PRINT.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *DENSITY: ignorada hoje (D1: recusada até implementar); D7 em implementação
- **Critério de aceite da fase (fase):** Testes de recusa de tudo o que não é entendido, antes do solve (código 2, carta, parâmetro e linha). Com *DENSITY aceito (D7), as DEMO-RODAGEN-01/02 voltam a rodar e batem com a referência CCX congelada pelas fórmulas C4/C5/C6 .
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `achtelg.inp`
- `achtelg.dat.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0011_BCs.png](0011_BCs.png).
