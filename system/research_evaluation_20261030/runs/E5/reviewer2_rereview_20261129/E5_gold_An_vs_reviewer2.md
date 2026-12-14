# E5 gold: An vs reviewer2 (reviewer2 independent re-review v6 final, 2026-11-29)

reviewer2 field = wrong if *_ok = 0 or he edited that cell in place (edited: {}).

| item | An: not ok | reviewer2: not ok | both | agreement | kappa |
|---|---|---|---|---|---|
| answer not Correct | 20 | 27 | 20 | 0.883 | 0.759 |
4-label: An {'correct': 40, 'partial': 20} | reviewer2 {'Correct': 33, 'Partial': 27}; exact match 53/60
| field subject | 1 | 0 | 0 | 0.983 | 0.000 |
| field attribute | 1 | 1 | 1 | 1.000 | 1.000 |
| field value | 1 | 4 | 1 | 0.950 | 0.384 |
| field unit | 2 | 1 | 1 | 0.983 | 0.659 |
| field condition | 1 | 2 | 1 | 0.983 | 0.659 |
| field region | 0 | 0 | 0 | 1.000 | 1.000 |
| any field (per question) | 4 | 7 | 3 | 0.917 | 0.503 |
| needs_mc | 6 | 0 | 0 | 0.900 | 0.000 |
| needs_mlh | 1 | 0 | 0 | 0.983 | 0.000 |
| needs_fn | 5 | 0 | 0 | 0.917 | 0.000 |
| needs_none | 48 | 60 | 48 | 0.800 | 0.000 |

Field disagreements:

- E5_001: An - | reviewer2 ['value'] | reviewer2 note: value: 200
- E5_018: An - | reviewer2 ['value'] | reviewer2 note: value: ± 0.1
- E5_024: An ['unit'] | reviewer2 - | reviewer2 note: 
- E5_030: An ['condition', 'subject'] | reviewer2 ['condition'] | reviewer2 note: condition: 30 < θ ≤ 35
- E5_047: An - | reviewer2 ['value'] | reviewer2 note: value: ± 0.08
- E5_057: An - | reviewer2 ['condition'] | reviewer2 note: condition: ≤ 40% velocity and payload

Answer disagreements:

- E5_042: An correct -> '' | reviewer2 Partial -> '650 mm'
- E5_043: An correct -> '' | reviewer2 Partial -> '30 kg'
- E5_044: An correct -> '' | reviewer2 Partial -> '±148º'
- E5_046: An correct -> '' | reviewer2 Partial -> '12 kg'
- E5_047: An correct -> '' | reviewer2 Partial -> '± 0.08 mm'
- E5_048: An correct -> '' | reviewer2 Partial -> '1,440 mm'
- E5_049: An correct -> '' | reviewer2 Partial -> '1.5 kVA'
