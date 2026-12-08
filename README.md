# ZAAD PWA (S1-HM-01)

Vite + React + TypeScript + Tailwind installable PWA.

## Commands
- `npm install`
- `npm run dev`
- `npm run build` (type-check + production build, generates sw.js and manifest)
- `npm run preview` (http://localhost:4173, install from the browser address bar)

## Structure (plan 7.1), under src/
- app: routes, guards, providers
- features: auth, onboarding, menu, dish-ar, allergy, calories, aria, voice, profile
- safety: allergen-engine, calorie-engine, fallback (pure TypeScript, no UI or network imports)
- data: shared rules JSON, en.json, ur.json
- ui: design system components
- lib: API client, ARIA client (3 s timeout), logger
