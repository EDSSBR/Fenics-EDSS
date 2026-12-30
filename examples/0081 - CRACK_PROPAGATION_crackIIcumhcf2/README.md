# 0081 - CRACK_PROPAGATION_crackIIcumhcf2

- **Carta(s):** *CRACK PROPAGATION, *HCF
- **Fase:** Fase 11 — cobertura estrutural restante
- **Deck de origem:** `crackIIcumhcf2.inp`, suíte oficial de testes do CalculiX 2.23 (`ccx_2.23.test.tar.bz2`, sha256 `be2259fd9a7b990d0453b30708e1b05f2cd4b6df4a90fa96f0e4abd1ae7beaa0`)
- **Versão de referência do CCX:** 2.23 (imagem `ubuntu-calculix:condaforge-2.23`)
- **Elementos:** C3D20, S3
- **Descrição original do deck:** Structure: corner crack specimen. Test objective: hcf crack propagation;
- **O que exercita:** Propagação de trinca e HCF. As duas cartas compartilham este deck.
- **Status atual da(s) carta(s) no Fenics-EDSS:** *CRACK PROPAGATION: recusada; *HCF: recusada
- **Critério de aceite da fase (fase):** Cada deck da suíte oficial classificado como aprovado, recusado com erro explícito ou falha; nenhum aceite silencioso.
- **Tolerâncias de aceite (decisão do Valdir, 30/12/2026, 09:49–09:50):**
  - Mesma malha, mesma formulação e BCs exatas contra o CCX: frequência até 0,5%, flambagem até 1–2%, deslocamento até 1%.
  - Elementos ou formulação diferentes, e comparação com solução analítica ou benchmark: até 5%.
  - A precisão de impressão do CCX continua como teste interno de regressão da estática linear (rodas e exemplos).
  - Se o erro já estiver abaixo de 1%, no máximo 4 tentativas de ajuste para chegar à precisão de impressão do CCX; se não chegar, aceita-se o resultado, registra-se a diferença e segue-se.
- **Unidades:** O deck não indica o sistema de unidades. Pela D8, sem indicação explícita o Fenics-EDSS assume mm–N–t.
- **D7:** `*DENSITY` está sendo implementado; deck sem `*DENSITY` usa a densidade da água, 1,0e-9 t/mm³, com aviso. Este deck traz `*DENSITY`.
- **D8:** o Fenics-EDSS trabalha sempre em mm–N–t; converte quando a unidade é explícita e recusa quando é ambígua.
- **Observação:** o `.dat.ref` deste deck está vazio na suíte; a referência útil é o `.frd.ref`.

## Arquivos grandes (> 2 MB)

Os arquivos deste exemplo ficam fora do repositório, na Nitro, em:

`/mnt/MAIN/001_EDSS/ZZ_GOOGLE_ONLY/GIT_HUB/FemEDSS/Fenics-EDSS/0081 - CRACK_PROPAGATION_crackIIcumhcf2/`

| Arquivo | Bytes | SHA-256 |
|---|---:|---|
| `crackIIcumhcf2.inp` | 985455 | `3fd1c75a8405ec7063d838cafa90c7e157be589a499f6454cf2bf8f33c2d14d6` |
| `masterII.frd` | 2610788 | `ef107c38b7138e077457be64114a1ff74b44f8f45941e7d174b76c1a830d733a` |
| `masterhcf.frd` | 9609088 | `dd745362dbc1531c5e9ce4d38f75021913d6a9ec7ac5a6cd07a0b1a754c85df4` |
| `crackIIcumhcf2.dat.ref` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `crackIIcumhcf2.frd.ref` | 3306325 | `9afaff910bfcd51486c56a33398b1987f1f4ac92b7a8f82743774054fa256d5e` |

Deck e referências copiados sem alteração da suíte oficial. Nenhum resultado foi recalculado nesta preparação.

Descrição do exemplo e imagem das BCs: [DESCRICAO.md](DESCRICAO.md) e [0081_BCs.png](0081_BCs.png).
