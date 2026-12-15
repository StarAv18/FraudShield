# Hosted fixture demo: Render + Neon
The existing GitHub Pages build stays browser-only. The Render service runs the
Next.js and FastAPI demo together; only Next.js listens on Render's public port.
This is a synthetic-data sandbox using fixed scoring rules, not a trained model
or a payment processor. Never enter real customer or financial information.

1. Create a **dedicated** Neon PostgreSQL project or database for FraudShield,
   preferably in AWS Singapore for this Blueprint. Do not reuse application
   tables or a role with access to another project's data.
2. In Neon's connection dialog, select that database and turn **Connection pooling**
   off. Set the resulting direct URL only as Render's secret `DATABASE_URL`.
   Never paste it into an issue, commit, README, chat or shell history. The service
   normalizes the PostgreSQL driver and verifies the Neon TLS certificate.
3. Deploy the root Render Blueprint using the Free web service plan. It provisions
   no Render database. Render generates the independent server-side `ANALYST_KEY`;
   authorised demo operators can retrieve it from the Render dashboard to use the
   review form. Do not publish that key.
4. The service migrates the dedicated database at startup. Verify
   `/api/health/ready`, open the dashboard, submit one sample purchase, confirm
   it persists after reload, then verify review and policy sandbox using sample
   data. The health endpoint is not proof of those workflows on its own.
5. Add the live URL to the root README only after verification. The static Pages
   demo does not rely on this service and remains shareable during a cold start
   or outage. Render Free and Neon Free usage limits still apply.

## Model Lab deployment

The public [Pages experiment](https://starav18.github.io/FraudShield/#model) and the Render build include the same browser worker. On an existing Render service with manual deployment enabled, deploy the newest main commit and check /api/health/ready and /#model. The new feature sends no dataset or model to Neon and needs no schema change. Keep the existing dedicated DATABASE_URL and ANALYST_KEY bindings. The repository blueprint alone cannot establish the state of an existing deployment.
