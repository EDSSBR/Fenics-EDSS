# 0003 – BEAM_HYPER (beam_hyper.inp)

**O que é o exemplo**
- Viga de 2 elementos C3D8, comprimento 100, seção 20 × 20, análise estática com `*STATIC, NLGEOM`.
- ELSET Esquerda em aço (`*ELASTIC` 210000; 0,3); ELSET Direita em borracha `*HYPERELASTIC, NEO HOOKE` com C10 = 1,0 e D1 = 0,1.
- Engaste pela `*NSET` Fixos. Carga `*CLOAD` de −100 na direção z nos nós 9 e 12, aplicada em incrementos de 0,1.

**Por que faz parte do projeto**
- Exemplo-base da v1.0 para hyperelastic: `*HYPERELASTIC, NEO HOOKE` e não linearidade geométrica (NLGEOM).
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0003_BCs.png)

Resultado final do CCX: ![Resultado CCX](0003_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
