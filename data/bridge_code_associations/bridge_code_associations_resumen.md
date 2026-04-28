# Bridge-code associations auditadas

Cohorte: casos de odisea filtrados por catalogo auditado principal (`KEEP + MAP_TO_SPECIFIC_ORPHA`).

Tabla principal: unidad del test a nivel paciente. Filtro de soporte: pacientes unicos con el par directo RD-code--bridge.
Tabla de sensibilidad: unidad del test a nivel caso/evento. El Panel D de la figura principal usa la tabla primaria a nivel paciente como volcano plot.

Metodo: Fisher exact bilateral sobre tabla 2x2 por par RD-code--bridge; q-valores por Benjamini-Hochberg.
OR e IC95% reportados con correccion de Haldane-Anscombe para evitar intervalos infinitos cuando hay celdas cero.

En la tabla principal, el soporte (`pair_patients`) exige que el bridge sea el diagnostico inmediatamente previo al codigo RD.
El OR a nivel paciente contrasta pacientes con el codigo RD y pacientes con el bridge code en cualquier evento auditado de odisea.

## Resumen

- Casos auditados con bridge code: 16,300
- Pacientes auditados con bridge code: 11,566
- Asociaciones principales con soporte >= 10 pacientes: 143
- Asociaciones principales con q < 0.05: 141
- Asociaciones principales same-code: 60
- Asociaciones principales no same-code con q < 0.05: 81
- Asociaciones de sensibilidad por evento con soporte >= 10 pacientes: 143
- Asociaciones de sensibilidad por evento con q < 0.05: 140

## Top asociaciones significativas, nivel paciente

| epof_codigo   | bridge_code   |   pair_patients |   pair_cases |   odds_ratio |   ci95_low |    ci95_high |   p_value_fisher |   q_value_bh |
|:--------------|:--------------|----------------:|-------------:|-------------:|-----------:|-------------:|-----------------:|-------------:|
| J84.1         | J84.1         |             332 |          425 |  398.4       |     208.3  |  761.9       |       0          |   0          |
| D69.3         | D69.3         |             262 |          420 |  286.1       |     198.3  |  412.9       |       0          |   0          |
| Q28.2         | Q28.2         |             191 |          264 | 3070         |    1189    | 7922         |       4.007e-312 |   1.91e-310  |
| G70.0         | G70.0         |             163 |          365 | 9989         |    2807    |    3.554e+04 |       5.839e-309 |   2.088e-307 |
| Q17.2         | Q17.2         |              88 |          105 |    2.078e+04 |    3990    |    1.082e+05 |       8.658e-193 |   2.476e-191 |
| I47.2         | I47.2         |             123 |          162 | 1176         |     404.3  | 3420         |       1.149e-177 |   2.738e-176 |
| Q25.1         | Q25.1         |              87 |          110 | 1943         |     851.9  | 4432         |       1.867e-170 |   3.814e-169 |
| D69.0         | D69.0         |              71 |           84 | 2965         |    1346    | 6533         |       3.89e-150  |   6.954e-149 |
| K74.6         | K74.6         |              97 |          135 |  203.3       |     112.7  |  366.7       |       7.177e-138 |   1.14e-136  |
| N04.8         | N04.8         |              64 |           74 |  820.1       |     312.5  | 2152         |       2.641e-106 |   3.777e-105 |
| D69.4         | D69.4         |              32 |           40 |  139.7       |      92.37 |  211.3       |       1.84e-96   |   2.392e-95  |
| D69.4         | D69.3         |              84 |           91 |   47.27      |      34.51 |   64.74      |       5.337e-96  |   6.36e-95   |
| D57.0         | D57.0         |              40 |           63 | 2214         |     811.1  | 6044         |       6.699e-96  |   7.261e-95  |
| D69.3         | D69.4         |              88 |          100 |   80.5       |      51.06 |  126.9       |       7.147e-96  |   7.261e-95  |
| G61.0         | G61.0         |              47 |           53 | 1156         |     468.7  | 2851         |       7.616e-96  |   7.261e-95  |
| I73.8         | I73.8         |              60 |           68 | 4126         |     254.8  |    6.683e+04 |       1.677e-94  |   1.499e-93  |
| M33.0         | M33.0         |              38 |          111 |    1.073e+04 |    2013    |    5.722e+04 |       1.244e-90  |   1.047e-89  |
| E84.9         | E84.0         |              39 |           47 | 1586         |     704.5  | 3571         |       1.313e-85  |   1.043e-84  |
| K75.4         | K75.4         |              45 |           54 |  251.2       |     137.8  |  457.7       |       4.665e-81  |   3.511e-80  |
| C40.2         | Z51.1         |              52 |           64 |  161         |     103    |  251.5       |       3.024e-80  |   2.162e-79  |
| M33.2         | M33.2         |              31 |           99 | 1991         |     715.7  | 5538         |       3.136e-75  |   2.136e-74  |
| N04.8         | N04.9         |              51 |           51 |  179.9       |     100.6  |  321.6       |       4.172e-75  |   2.712e-74  |
| I73.8         | E11.5         |              63 |           65 |   77.67      |      48.75 |  123.8       |       1.595e-72  |   9.917e-72  |
| Q78.0         | Q78.0         |              28 |           48 |    2.302e+04 |    1372    |    3.863e+05 |       4.1e-69    |   2.443e-68  |
| Q27.3         | Q27.3         |              26 |           37 | 5583         |    1052    |    2.963e+04 |       9.556e-67  |   5.466e-66  |
| C40.2         | C40.2         |              31 |           43 | 9825         |     595.6  |    1.621e+05 |       2.638e-66  |   1.451e-65  |
| G72.4         | G72.4         |              25 |           31 |  753.5       |     346.7  | 1638         |       5.746e-62  |   3.043e-61  |
| K22.0         | K22.0         |              26 |           26 | 3166         |     833.4  |    1.203e+04 |       2.133e-59  |   1.09e-58   |
| E76.2         | E76.2         |              21 |          481 |    2.304e+04 |    1359    |    3.905e+05 |       7.662e-59  |   3.778e-58  |
| Q28.8         | Q28.8         |              21 |           32 | 4182         |    1244    |    1.405e+04 |       4.869e-57  |   2.321e-56  |

## Archivos

- `bridge_code_associations_auditadas_soporte10.csv`: tabla principal a nivel paciente
- `bridge_code_associations_auditadas_paciente_soporte10.csv`: alias explicito de la tabla principal
- `bridge_code_associations_auditadas_paciente_q005.csv`: tabla principal filtrada a q < 0.05
- `bridge_code_associations_auditadas_q005.csv`: alias de la tabla principal filtrada
- `bridge_code_associations_auditadas_no_same_soporte10.csv`: tabla principal excluyendo pares same-code
- `bridge_code_associations_auditadas_no_same_q005.csv`: tabla no same-code filtrada a q < 0.05
- `bridge_code_associations_auditadas_evento_soporte10.csv`: sensibilidad a nivel caso/evento
- `bridge_code_associations_auditadas_evento_q005.csv`: sensibilidad por evento filtrada a q < 0.05
