# Fase 11c — elementos axissimétricos CAX

Branch local fase11c, base fase11b 82bf706 (F0–F11a e estática 2D CPS/CPE). Sem push e sem merge. A árvore principal continua em dev. A fase11b está sendo rebaseada em outro worktree; esta branch será rebaseada sobre esse resultado depois.

## Escopo implementado

- Elementos nativos CAX3, CAX4, CAX4R, CAX6, CAX8 e CAX8R, somente *STATIC linear.
- Coordenadas: x = r, y = z; eixo de simetria x = 0. Raio negativo e z não nulo são recusados.
- *BOUNDARY e *CLOAD nos DOFs 1–2; *DLOAD P1–P4 nas arestas, GRAV e CENTRIF (eixo de rotação = eixo y por x = 0).
- Saídas: {base}_cax.vtu (U, RF, S, E, von Mises), {base}_nodal.csv e {base}_elements.csv. S = (S11 = σ_rr, S22 = σ_zz, S33 = σ_θθ, S12 = σ_rz, 0, 0). A tensão é a média nos pontos de integração ponderada por r·detJ.
- Código: src/fc_cax.py; leitura da conectividade CAX em src/inp_parser.py; recusas em src/inp_capabilities.py; despacho em src/run_from_inp.py.

## Formulação

Integração com 2·π·r e deformação circunferencial ε_θθ = u_r/r, com a matriz elástica isotrópica 3D nas componentes [rr, zz, θθ, rz]. Quadratura igual à dos elementos planos: T3 1 ponto, T6 3 pontos, Q4 2×2, Q8 3×3, Q8R 2×2.

CAX4R: o Q4 de 1 ponto sem estabilização tem modos de hourglass (o caso de CLOAD sintético ficou singular). Foi reproduzida a expansão do CCX: setor C3D8R de 2 graus, deformação média com hourglass de Flanagan–Belytschko (shape8hr.f), e os MPCs axissimétricos de gen3dfrom2d.f (lado a −α: u_x = cos α·u_r, u_z = −sin α·u_r; lado a +α: u_z = +sin α·u_r; u_y igual nos dois lados). A rigidez do setor é multiplicada por 180 para corresponder à volta completa. Massa e cargas do CAX4R vêm do elemento nativo.

## Convenção de carga do CCX 2.23 (conferida no fonte)

- elements.f: ao ler um elemento CAX, iaxial = 180.
- solidsections.f: com iaxial = 180, a "espessura" do CAX é 8·atan(1)/180 = 2 graus, qualquer que seja o valor da linha de dados de *SOLID SECTION. gen3dfrom2d.f gera o setor entre −1° e +1°.
- cloads.f: com iaxial = 180, cada *CLOAD é dividido por 180 antes de ser aplicado ao setor.
- *DLOAD não é dividido (dloads.f não testa iaxial).

Conclusão: o valor de *CLOAD é a força total na volta de 360° (não por radiano). Como a formulação nativa integra a volta completa (2·π·r), o *CLOAD é aplicado com o valor do deck, sem escala. Pressão, GRAV e CENTRIF são aplicados como escritos. O valor da linha de dados de *SOLID SECTION é ignorado para CAX, como no CCX.

Verificação: ax6 sem NLGEOM (*CLOAD 83,2,1) bate com o CCX em 1,1e-5; os casos sintéticos com *CLOAD radial batem entre 1,4e-4 e 9,4e-3.

## Validação

Analítico — cilindro de parede espessa de Lamé, a = 1, b = 2, pressão interna 100, E = 210000, ν = 0,3, faces z = 0 e z = 1 com u_z = 0 (deformação plana, ε_z = 0). u_r(a) = 9,079365e-4, u_r(b) = 5,777778e-4. Erro relativo máximo de u_r nas superfícies interna e externa:

| Elemento | malha 4×2 | malha 16×8 |
|---|---|---|
| CAX3 | 1,83e-2 | 3,27e-3 |
| CAX4 | 9,96e-3 | 6,46e-4 |
| CAX4R | 1,05e-3 | 1,04e-4 |
| CAX6 | 9,67e-4 | 2,35e-5 |
| CAX8 | 6,28e-5 | 2,64e-7 |
| CAX8R | 1,2e-14 | 7,5e-14 |

No CAX8R 16×8, S22 = σ_zz = 20,000000 = 2·ν·A, como exige a deformação plana; S33 = σ_θθ entre 158,7 (elemento interno) e 67,7 (externo), contra 166,7 e 66,7 nas superfícies.

Disco girante: o deck oficial axial.inp (CAX8R, CENTRIF) e os casos sintéticos com CENTRIF foram comparados com o CCX (abaixo).

Contra o CCX 2.23 no mesmo deck, erro relativo máximo de U:

| Elemento | Pressão interna 4×2 / 16×8 | CLOAD radial 4×2 / 16×8 | CENTRIF 4×2 / 16×8 |
|---|---|---|---|
| CAX3 | 2,45e-4 / 2,45e-4 | 1,65e-4 / 1,67e-4 | 4,39e-4 / 4,37e-4 |
| CAX4 | 2,44e-4 / 2,45e-4 | 1,76e-4 / 1,71e-4 | 4,36e-4 / 4,37e-4 |
| CAX4R | 6,53e-5 / 3,23e-4 | 9,42e-3 / 4,06e-3 | 4,01e-4 / 6,32e-4 |
| CAX6 | 1,52e-4 / 1,52e-4 | 1,50e-4 / 1,53e-4 | 1,52e-4 / 1,53e-4 |
| CAX8 | 1,52e-4 / 1,52e-4 | 1,49e-4 / 1,52e-4 | 1,52e-4 / 1,52e-4 |
| CAX8R | 1,52e-4 / 1,52e-4 | 1,44e-4 / 1,53e-4 | 1,52e-4 / 1,52e-4 |

Decks oficiais:

| Deck | Elemento | Referência | Erro relativo de U | Classe |
|---|---|---|---|---|
| axial | CAX8R, CENTRIF | .dat.ref | 1,52e-4 | ver classificação abaixo |
| ax6 | CAX6, CLOAD, NLGEOM | — | — | RECUSADO (NLGEOM) |
| ax6 sem NLGEOM (deck modificado) | CAX6, CLOAD | CCX 2.23 no deck modificado / .dat.ref do original | 1,09e-5 / 1,66e-5 | — |

Critério D9: até 5% contra a expansão do CCX. O classificador usa 5% para CAX, como para CPS/CPE e cascas e vigas nativas. As diferenças de ~1,5e-4 são sistemáticas e vêm do setor de 2 graus do CCX.

## Classificação dos 20 decks CAX

APROVADO 1, RECUSADO 19, FALHA 0, ACEITO SILENCIOSO 0.

| Deck | Classe | Motivo |
|---|---|---|
| axial (CAX8R, CENTRIF) | APROVADO | U contra o .dat.ref: 1,52e-4 |
| ax6 (CAX6) | RECUSADO | L133: *STEP, NLGEOM |
| ax6ht (CAX6) | RECUSADO | NLGEOM em passo térmico; *INITIAL CONDITIONS, TYPE=TEMPERATURE |
| axrad (CAX8) | RECUSADO | *HEAT TRANSFER transiente sem DIRECT; *RADIATE |
| axrad2 (CAX8R) | RECUSADO | *TIME POINTS, *CONTROLS, *VIEWFACTOR |
| axiplane (CAX8, CPS8) | RECUSADO | malha com tipos misturados CAX8/CPS8; NLGEOM |
| bolt (CPS8R, CAX8R) | RECUSADO | malha com tipos misturados; contato |
| artery1–artery5 (CAX8) | RECUSADO | *FLUID CONSTANTS, *FLUID SECTION (CFD, D3) |
| gaspres (CAX8) | RECUSADO | *FLUID CONSTANTS, rede de fluido |
| mass3 (CAX8R, MASS) | RECUSADO | *MASS; tipos misturados |
| pret2 (CAX8) | RECUSADO | *PRE-TENSION SECTION |
| ring1, ring2 (CAX8) | RECUSADO | contato; *TEMPERATURE com NLGEOM |
| ring3, ring4 (CAX8) | RECUSADO | *FRICTION; *COUPLED TEMPERATURE-DISPLACEMENT |
| thread (CAX8) | RECUSADO | *PRE-TENSION SECTION; contato |

Pacote oficial inteiro (638 decks), comparado com a classificação da F11a final (fcf236b, base da 82bf706): 78 APROVADO, 560 RECUSADO, 0 FALHA, 0 ACEITO SILENCIOSO. Nenhum deck antes aprovado regrediu; axial passou de RECUSADO a APROVADO. A classificação da integração da F11b (official-final, 79 aprovados) inclui rot1 e rot2, aprovados pelo commit f8ee43c, que não está na 82bf706; nesta base eles continuam recusados como em fcf236b, e voltam a ser aprovados no rebase sobre a F11b integrada.

## Testes

tests/test_phase11c_cax.py, pela CLI: axial contra o .dat.ref, ax6 recusado por NLGEOM, ax6 sem NLGEOM contra o .dat.ref, Lamé em CAX8R e CAX4, S33/σ_zz de Lamé, e recusas D1 (NLGEOM, FREQUENCY, contato, expansão, raio negativo, DOF 3) com exit 2, solver_run falso e sem VTU. Junto com tests/test_phase11b_plane2d.py: 40 passaram (o teste da F11b que exigia a recusa de CAX passou a exigir exit 0).

Suíte completa (--basetemp /home/valdir/mike-tmp/f11c-work/pytest-tmp): 479 passaram, 2 falharam. As duas falhas são tests/test_phase11a_suite.py::test_node_omitted_coordinate_refused, que espera a recusa de coordenada omitida em *NODE; a F11b passou a ler coordenada omitida como zero, como o CCX. As mesmas 2 falhas ocorrem na base 82bf706 (conferido em cópia exportada), portanto não vêm da F11c.

Regressão 0001–0008 contra /home/valdir/mike-tmp/mdf24/reg: os 8 exemplos com exit 0 e VTU/VTK/CSV idênticos byte a byte.

## Fora do escopo, recusado com exit 2 (D1)

NLGEOM; *FREQUENCY e demais procedimentos não estáticos; contato, TIE e CLEARANCE; térmica, *TEMPERATURE, *EXPANSION e *INITIAL CONDITIONS, TYPE=TEMPERATURE; *EQUATION, *MPC, *RIGID BODY, molas; material não isotrópico e hiperelástico; mistura de CAX com outros tipos; OFFSET; DSLOAD; DLOAD fora de P1–P4/GRAV/CENTRIF; CENTRIF com eixo diferente de y por x = 0; GRAV com componente fora do plano r–z; DOF fora de 1–2; raio negativo; z não nulo.

## Falta

- *FREQUENCY axissimétrico (não incluído nesta entrega).
- Tensões por ponto de integração no formato do .dat do CCX (a saída atual é a média por elemento).
