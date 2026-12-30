# 0009 – BEAM_SIMPLE_SUPPORTED

**O que é o exemplo**
- A pasta não contém deck `.inp`, malha (`.msh`), script `.py` nem resultado. Só há `exemplo-fenics_2Gb.yaml` e `exemplo-calculix_2Gb.yaml`.
- Esses dois YAML são configurações genéricas de solver do FemEDSS (FEniCS com solver lu, unidades mm–N–MPa–t–s; CalculiX na imagem ubuntu-calculix:condaforge-2.23) e são idênticos aos das pastas 0001–0008. Eles não descrevem geometria, BCs nem cargas.
- Pelo nome da pasta, o exemplo seria "beam simple supported", mas não há arquivo que confirme o modelo.

**Por que faz parte do projeto**
- Pasta reservada na sequência dos exemplos-base da v1.0, ainda sem modelo. Não há carta para validar enquanto o deck não existir.

**Unidades:** não se aplica (sem deck).

![BCs](0009_BCs.png)

Resultado final do CCX: ![Resultado CCX](0009_RESULTADO_CCX.png)
