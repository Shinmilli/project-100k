# Project 100K — Market Research MVP

This update adds a first usable market-research cycle to the existing FastAPI project.

## What it does

1. Reads public Hacker News search results, public Reddit Atom feeds, and Korean Google News RSS results.
2. Can preview collected records without using OpenAI or writing to Supabase.
3. Uses one OpenAI call to rank up to three candidate problems using the supplied evidence.
4. Saves candidates to the existing `opportunities` table and execution records to `agent_runs`.
5. Exposes results through FastAPI endpoints.

It reuses the `opportunities` and `agent_runs` tables created by `migrations/001_initial.sql`; no additional migration is needed. Run that initial migration in Supabase before using the research endpoints.

## Endpoints

- `GET /health` — service/configuration status.
- `POST /api/research/preview` — collect public signals only; no AI call and no DB write.
- `POST /api/research/run` — collect, evaluate, and save up to three opportunities; uses one AI call.
- `GET /api/research/opportunities` — read saved market-research opportunities.
- `GET /api/research/runs` — read market-research execution records.

## Cost guard

The market-research agent is capped at no more than two AI calls per UTC day, even when `MAX_DAILY_AI_CALLS` is configured higher. Each run uses one model request. The counter is based on `agent_runs` and is a single-process MVP guard, not a transactional global quota; concurrent requests or a failed DB write can still create edge cases. Keep this API local and do not expose it publicly yet.

## Evidence limitations

- Hacker News and Reddit signals are anecdotal and skew toward English-speaking/technology users.
- Google News RSS is trend/context data, not direct customer testimony.
- This first version is not a representative market survey and cannot prove willingness to pay.
- The AI must cite only collected signal references. Review source links before acting on a recommendation.
- Collection is read-only. It does not message users, publish content, spend money, or deploy products.

## Running

Activate the existing virtual environment, then:

```bash
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

If a research endpoint reports `PGRST205` / a table missing from the schema cache, run `migrations/001_initial.sql` in Supabase Dashboard → SQL Editor. If the tables already exist, refresh PostgREST's schema cache with `NOTIFY pgrst, 'reload schema';` in the SQL Editor, then retry.

First test `POST /api/research/preview`. Only after source collection looks reasonable, run `POST /api/research/run` once. It calls OpenAI and incurs API usage charges.
