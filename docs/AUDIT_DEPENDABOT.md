# Sarbato · Audit Dependabot din 27 decembrie 2026

La verificare, GitHub raporta 97 de alerte deschise pe `main` la `4025c73`. Cele 68 de avize GHSA distincte afectau 26 de pachete. Același aviz poate apărea atât pentru manifest, cât și pentru lockfile sau pentru mai multe aplicații. În [PR #24](https://github.com/andreigheo/sarbato/pull/24), actualizările din `8229852` acoperă deja toate intervalele raportate.

| Severitate | Alerte pe main | Alerte cu versiuni încă afectate în PR |
| ---------- | -------------: | -------------------------------------: |
| Critică    |             10 |                                      0 |
| Ridicată   |             34 |                                      0 |
| Medie      |             49 |                                      0 |
| Redusă     |              4 |                                      0 |

## Prioritatea critică

- Next.js 16.5.3 acoperă alertele 57–60 și 83–86. Cele patru avize afectau versiuni din seria 16 până la 16.4.0 inclusiv, în funcție de aviz.
- Vite 7.3.8 rezolvă alerta 124, iar proxy-addr 2.0.8 rezolvă alerta 65.

## Metodă și rezultate

Am citit alertele prin API-ul GitHub pentru repository, cu filtrul `state=open`. Pentru fiecare alertă am comparat `security_vulnerability.vulnerable_version_range` cu toate versiunile pachetului din secțiunea `packages` a fiecărui `pnpm-lock.yaml`, prin semver. Toate cele 97 de intervale au avut cel puțin o potrivire pe baza de comparație și niciuna pe ramura PR. Pentru cele 29 de alerte pe manifeste am verificat suplimentar că versiunea declarată în fiecare proiect corespunde versiunii din lockfile.

| Pachet                                | Versiuni verificate în PR | Numerele alertelor GitHub                                                                |
| ------------------------------------- | ------------------------- | ---------------------------------------------------------------------------------------- |
| `@opentelemetry/instrumentation-http` | 0.303.0                   | 101                                                                                      |
| `@vitest/mocker`                      | 4.1.12                    | 29                                                                                       |
| `@xmldom/xmldom`                      | 0.8.15                    | 23, 32, 33, 34, 35, 36, 37, 38, 39, 40                                                   |
| `baseline-browser-mapping`            | 2.11.0                    | 54                                                                                       |
| `body-parser`                         | 2.4.0                     | 76                                                                                       |
| `cron-parser`                         | 5.10.7                    | 127                                                                                      |
| `cross-spawn`                         | 7.1.1                     | 116, 123                                                                                 |
| `effect`                              | 3.22.1                    | 104                                                                                      |
| `fast-uri`                            | 3.1.9                     | 63, 73, 87, 88, 89                                                                       |
| `glob`                                | 14.0.6, 7.2.3             | 113, 122                                                                                 |
| `js-yaml`                             | 4.3.2, 5.4.1              | 61, 64                                                                                   |
| `mammoth`                             | 1.12.3                    | 125, 126                                                                                 |
| `minimatch`                           | 11.0.10, 3.1.5, 5.1.9     | 115                                                                                      |
| `multer`                              | 2.5.0                     | 28, 47, 48, 49, 62, 72                                                                   |
| `next`                                | 16.5.3                    | 57, 58, 59, 60, 81, 82, 83, 84, 85, 86, 102, 103, 105, 106, 107, 108, 109, 110, 111, 112 |
| `nodemailer`                          | 10.1.4                    | 30, 31, 41, 42, 43, 44, 45, 46, 74, 75, 77, 78, 79, 80, 96, 97, 98, 99                   |
| `protobufjs`                          | 7.6.6                     | 119, 120                                                                                 |
| `proxy-addr`                          | 2.0.8                     | 65                                                                                       |
| `qs`                                  | 6.16.1                    | 24, 27                                                                                   |
| `sharp`                               | 0.35.6                    | 55, 56                                                                                   |
| `source-map-js`                       | 1.2.2                     | 67                                                                                       |
| `terser`                              | 5.51.3                    | 114                                                                                      |
| `unzipper`                            | 0.12.5                    | 121                                                                                      |
| `vite`                                | 7.3.8                     | 69, 70, 71, 124                                                                          |
| `vitest`                              | 4.1.12                    | 50, 51, 52, 53                                                                           |
| `zod`                                 | 4.6.7                     | 91, 92, 93, 94, 95                                                                       |

## Verificări înainte de integrare

- Rulați `pnpm audit --audit-level low`, apoi `pnpm audit --prod --audit-level low` pentru dependențele de producție. Ambele verificări au raportat zero vulnerabilități cunoscute la data auditului.
- Rulați `node --test scripts/dependency-policy.test.mjs` și `pnpm security:gate`. Validarea blochează rezultate pozitive la oricare dintre cele patru niveluri și rapoarte cu numărători lipsă sau invalide. Inventarul local a inclus 1.169 de componente și scanarea de secrete a raportat zero rezultate.
- În GitHub Actions, verificarea aplicației se oprea la descărcarea imaginii MinIO din Docker Hub. Pentru serviciul temporar de test, workflow-ul folosește acum pachetul Linux din conda-forge utilizat local, verifică suma SHA-256 înainte de extragere și așteaptă disponibilitatea serviciului pe interfața locală. Configurația de producție rămâne neschimbată.

[Dependabot urmărește ramura implicită](https://docs.github.com/en/code-security/concepts/supply-chain-security/dependabot-alerts). După integrare, verificați [alertele deschise](https://github.com/andreigheo/sarbato/security/dependabot) pentru a confirma reevaluarea. Nicio alertă nu a fost închisă manual. Rezultatul descrie dependențele npm și avizele disponibile la momentul verificării.

## Regresie locală

Au trecut 5 teste ale politicii de audit, 435 de teste unitare ale aplicației, 42 de teste de integrare și 287 de scenarii Playwright în Chromium. Verificarea completă Prettier a trecut după reformatarea celor opt fișiere semnalate. Pachetul MinIO descărcat de scriptul CI a trecut controlul SHA-256, iar o instanță separată a răspuns cu HTTP 200 la verificarea de disponibilitate.
