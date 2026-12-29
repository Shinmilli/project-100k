# Project 100K — starter MVP

## 1. Setup

```bash
cd /home/sumin/project-100k
source .venv/bin/activate
```

Unzip/copy these files into this folder, then install:

```bash
python -m pip install -r requirements.txt
cp .env.example .env
```

Open `.env` in your editor and fill in the values locally. Never paste API keys into chat or commit `.env`.

## 2. Environment values

- `OPENAI_API_KEY`: create an API key in OpenAI Platform.
- `OPENAI_MODEL`: defaults to `gpt-4.1-mini`; change it to a model available to your API project if needed.
- `SUPABASE_URL`: Supabase project URL.
- `SUPABASE_SERVICE_ROLE_KEY`: backend-only service role key. Never use it in frontend code or share it.

## 3. Run locally

```bash
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/health` and `http://127.0.0.1:8000/docs`.

## 4. First CEO test

Use the interactive API docs at `http://127.0.0.1:8000/docs`, select `POST /api/ceo/analyze`, and send a test payload:

```json
{
  "problem": "Small independent tutors spend too much time turning lesson notes into clear progress updates for parents.",
  "target_customer": "Independent tutors in Korea who teach 5–30 students"
}
```

This is a hypothesis test only. The endpoint does not browse the web, contact customers, spend money, or publish anything.

## 5. Supabase schema

In Supabase Dashboard → SQL Editor, run `migrations/001_initial.sql`.

## Safety defaults

- Keep `.env` private.
- Do not commit API keys.
- No autonomous purchases, paid ads, customer outreach, or production deployments.
- Keep early experiments human-reviewed.
- Check API usage and billing in OpenAI Platform. ChatGPT subscription and API billing are separate.
