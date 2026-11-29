
# Backend CI

## What the workflow runs

The `backend-tests` GitHub Actions workflow runs the backend test suite automatically:

- On pull requests.
- On pushes to the `main` branch.

The workflow uses the `pytest` job on an Ubuntu runner. It:

1. Checks out the repository.
2. Sets up Python 3.12.
3. Installs dependencies from `backend/requirements.txt`.
4. Runs the complete backend test suite using `python -m pytest -q` from the `backend` directory.

A successful run means the backend tests passed. A failing run blocks the check from passing.

## CI test secret

The workflow supplies a fake `JWT_SECRET` value for CI tests only:

`ci-only-secret-at-least-32-characters-long`

This value is not a production secret. It allows tests that require JWT configuration to run in GitHub Actions.

## Making pytest a required check

Once the backend workflow has been merged into `main` and has completed successfully on `main` at least once, configure branch protection:

1. Open the repository's **Settings**.
2. Go to **Branches**.
3. Open or create the branch protection rule for `main`.
4. Enable **Require status checks to pass before merging**.
5. Search for and select the `pytest` status check.
6. Save the rule.

**Important:** Do not enable this setting before the workflow is merged into `main` and has run successfully there. Otherwise, GitHub may not offer the expected status check for selection.

## Placeholder workflow

The existing placeholder workflow is still present. It will be removed after the backend `pytest` check has been configured as a required status check.
