-- Project 100K minimal database schema.
-- Run in Supabase SQL Editor. Keep all tables private; do not expose service-role credentials.

create table if not exists public.opportunities (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  problem text not null,
  target_customer text not null,
  analysis jsonb not null,
  decision text not null check (decision in ('test', 'revise', 'reject'))
);

create table if not exists public.agent_runs (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  agent_name text not null,
  status text not null check (status in ('started', 'succeeded', 'failed')),
  input_summary text,
  output_summary text
);

alter table public.opportunities enable row level security;
alter table public.agent_runs enable row level security;

-- No anon/authenticated policies are created in this MVP.
-- Backend access uses the service-role key from .env only.
