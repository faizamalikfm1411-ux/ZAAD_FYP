# ZAAD local integration

This candidate combines the canonical backend, intake and ARIA integration, taste memory dependency, fallback engine and message catalog, marker settings and the menu experience from PR #81. It includes unmerged work for testing. Team approval is still pending.

## Run locally

Use two PowerShell terminals from the repository root. Use only synthetic accounts. The demo uses FastAPI and temporary mongomock storage. Restarting the backend clears accounts and intake. The demo disables external LLM and persistent memory. Never deploy the demo entry point.

```powershell
cd backend
python -m pip install -r requirements.txt
python -m scripts.team_demo
```

```powershell
cd frontend
npm ci
npm run dev -- --mode team --port 5173 --strictPort
```

Open http://localhost:5173 and create a test account. Browse the menu or enter ZAAD-TABLE-01. Open pizza, finish onboarding, select no known allergy and set a 2000 calorie goal. Check calories and confirm once. Expect 1280 remaining. Return to the menu to ask ARIA. Sign out and register a second test account with dairy allergy. Pizza should be blocked and the burger should require acknowledgement. For a programmatic check run `python -m scripts.check_team_demo` from backend while the server is running.

## Integration boundaries

- Hamna: PR #81 supplies the React flow. The competing feat/frontend-dev screen tree replaces the same routes and safety components. Port its design screen by screen after agreeing which UI to retain. The normal dev command still uses mocks.
- Sara: burger and pizza use repository GLBs. The other synthetic dishes have no models. Verify camera tracking and matching printed card on HTTPS with a physical device. The printed QR still needs the final table payload.
- Faiza: validate staging auth, CORS, database indexes and persistent intake. Events, seed loader and fallback logging branches still need reconciliation with the canonical stores.
- Khansa: verify Guardian and ARIA with staging profiles. The optional fingerprint reader is connected. Persistent memory updates, recommendation endpoints and use of the bilingual file by the fallback engine still need integration. The local smoke test checks ARIA replies, not their recommendation quality.

Before deploying, configure the real API URL, marker URLs and explicit CORS origins, use app.main:app with managed secrets, and repeat the two-profile test with staging data. Do not use team mode for deployment.
