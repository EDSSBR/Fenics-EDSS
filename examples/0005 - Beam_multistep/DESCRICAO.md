# 0005 – BEAM_MULTISTEP (beam_multistep.inp)

**O que é o exemplo**
- Mesma viga de 2 elementos C3D8 em aço, análise estática linear com dois `*STEP`.
- Engaste pela `*NSET` Fixos.
- Passo 1: `*CLOAD` de −30 na direção z só no nó 9. Passo 2: −60 na direção z nos nós 9 e 12.
- Cada passo pede `*NODE FILE` U; a imagem de resultado usa o último incremento do passo 2.

**Por que faz parte do projeto**
- Exemplo-base da v1.0 para vários steps no mesmo deck.
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0005_BCs.png)

Resultado final do CCX: ![Resultado CCX](0005_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
