# S3-KF-13 staging UI readiness

The safety banner and viewer gate are integrated into the React dish screen.

- `SAFE` mounts the 3D viewer.
- `CAUTION` waits for acknowledgement before mounting the viewer.
- `DANGER` and unavailable safety data never mount it.
- The banner exposes an accessible live role and `data-safety-result` for staging inspection.
- The calorie check is read-only. Intake changes only after the customer confirms consumption.

Use the frontend test and build commands in `frontend/` before staging. The real-browser Network check and two-profile Guardian and calorie flow still need to be run against staging before marking the physical staging evidence complete.

The current backend app exposes `/rules`, `/allergy/check`, and intake endpoints, but not the frontend's `/api/v1/profile/me`, `/api/v1/profile/complete`, or `/api/v1/menu` routes. Local frontend behavior for those routes uses MSW fixtures. Staging two-profile verification requires the corresponding backend integration or a confirmed staging API contract.
