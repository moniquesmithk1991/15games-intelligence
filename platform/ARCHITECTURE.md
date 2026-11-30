# Permanent architecture
Public web shell -> FastAPI -> authenticated service layer (pending) -> PostgreSQL (pending).
Private research worker: historical ingestion, team identity, V11/V12 inference, calibration and odds snapshots. Keep models and datasets in private storage. No API requests on page load.
Planned tables: competitions, teams, aliases, fixtures, model_versions, prediction_snapshots, odds_snapshots, settlements, users, memberships. Predictions append-only, timestamped before kickoff; record model version and data cutoff. Settlement records separate from predictions. Missing odds must not be fabricated.
Admin routes must remain disabled until server-side authentication and authorization are tested. Billing disabled until independent prospective validation and compliance review. No secrets in public repository.
Deployment: choose managed Python hosting and private PostgreSQL before production. Existing GitHub Pages cannot execute Python. CI and integration tests required before merge.
