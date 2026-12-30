# 0028 - ORIENTATION_c3d6

- **Carta(s):** *ORIENTATION
- **Fase:** Fase 4 — materiais e sistemas de coordenadas
- **Deck de origem:** `c3d6.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D6
- **Descrição original do deck:** Structure: beam under tension. Test objective: C3D6 wedge element.
- **O que exercita:** Orientação retangular em prisma C3D6, com *SOLID SECTION, ORIENTATION=.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *ORIENTATION: recusada
- **Critério de aceite da fase (fase):** Mesmo deck no CCX 2.23 (U, tensões, RF); barra ortotrópica tracionada contra a solução uniaxial; *NODE, SYSTEM=C equivalente às coordenadas cartesianas.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t. A densidade informada (0.00073315) sugere unidade de massa diferente de tonelada. O módulo E (29000000.) sugere psi (sistema imperial).
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.

## Arquivos

- `c3d6.inp`
- `c3d6.dat.ref`
- `README.md`

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0028_BCs.png](0028_BCs.png).
