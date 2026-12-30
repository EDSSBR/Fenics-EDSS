# 0004 – BEAM_MULTIMAT (beam_multimat.inp)

**O que é o exemplo**
- Mesma viga de 2 elementos C3D8, análise estática linear.
- ELSET Esquerda em aço (210000; 0,3) e ELSET Direita em alumínio (70000; 0,33).
- Engaste pela `*NSET` Fixos. Carga `*CLOAD` de −50 na direção z nos nós 9 e 12.

**Por que faz parte do projeto**
- Exemplo-base da v1.0 para vários materiais elásticos no mesmo deck (`*ELSET` + dois `*SOLID SECTION`).
- Fase do plano Fenics-EDSS: exemplos-base da v1.0 (estática linear, térmica e hyperelastic com C3D4/C3D8/C3D10 e as 19 cartas).
- Comparação: não há `.dat.ref` nesta pasta; a referência é a rodada do CCX 2.23 feita aqui.

**Unidades:** o deck não indica o sistema de unidades; o `exemplo-fenics_2Gb.yaml` da pasta usa mm–N–MPa–t–s.

Os arquivos `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml` são configurações genéricas de solver do FemEDSS, iguais em todas as pastas 0001–0010.

![BCs](0004_BCs.png)

Resultado final do CCX: ![Resultado CCX](0004_RESULTADO_CCX.png)

Resultado do Fenics-EDSS: não há arquivo de resultado do Fenics-EDSS para este exemplo no repositório, então não foi gerada a imagem correspondente.
