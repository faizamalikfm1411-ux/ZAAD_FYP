Connected: POST /allergy/check uses the production dish/profile stores and authenticated user dependency.
Not connected: intake router remains unregistered because its store is in memory and loses data on restart.
Open decision: confirm whether the 30-day live-dish verification rule is the final agreed policy.
Render risk: shared/rules must be reachable when the service runs from backend; verify on the next deployment.
