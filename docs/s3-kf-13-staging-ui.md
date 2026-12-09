# S3-KF-13 staging UI readiness

The frontend safety gate is in `frontend/src/features/dish-ar/safetyModelGate.ts`.

- SAFE and CAUTION may create the 3D viewer and request a model.
- DANGER must not create the viewer or request a model.

The accessible banner is in `frontend/src/ui/SafetyBanner.tsx`. It exposes the verdict through `role`, `aria-live`, and `data-safety-result` for staging verification.
