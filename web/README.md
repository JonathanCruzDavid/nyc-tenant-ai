# NYC Tenant AI: web app

Next.js 16 frontend for the API in `../tenant_ai/api.py`. One page: ask a question, watch the answer stream in, and check each citation against the quoted statute text.

```powershell
copy .env.example .env.local   # NEXT_PUBLIC_API_URL = where the API runs
npm install
npm run dev                    # http://localhost:3000
```

Run the API alongside it from the repo root: `uvicorn tenant_ai.api:app --reload`. The API only accepts requests from origins listed in `ALLOWED_ORIGINS` (default `http://localhost:3000`).

`NEXT_PUBLIC_API_URL` is inlined at build time, so set it in the hosting provider's environment before building. It's a public URL, not a secret.
