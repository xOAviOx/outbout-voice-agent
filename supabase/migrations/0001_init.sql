-- Outbound lead-qualification voice agent — initial schema
-- Run this in the Supabase SQL editor, or via `supabase db push`.

create extension if not exists "pgcrypto";

create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  phone text not null,
  name text,
  room_name text,
  call_status text default 'pending',  -- pending | calling | completed | failed | no_answer | voicemail
  qualified boolean default false,
  score text,                           -- hot | warm | cold
  intent text,
  property_type text,
  budget text,
  location text,
  timeline text,
  financing text,
  callback_time text,
  consent boolean default false,
  summary text,
  transcript text,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create index if not exists leads_call_status_idx on leads (call_status);
create index if not exists leads_created_at_idx on leads (created_at desc);

-- Keep updated_at fresh on every write.
create or replace function set_updated_at()
returns trigger as $$
begin
  new.updated_at = now();
  return new;
end;
$$ language plpgsql;

drop trigger if exists leads_set_updated_at on leads;
create trigger leads_set_updated_at
  before update on leads
  for each row execute function set_updated_at();

-- Realtime: the dashboard subscribes to row changes so calls update live.
alter publication supabase_realtime add table leads;

-- Row Level Security.
-- The dashboard reads with the anon key; writes (dispatch + agent) use the
-- service role key, which bypasses RLS. We expose read-only access to anon so
-- the public client can render and subscribe to the table.
alter table leads enable row level security;

drop policy if exists "anon can read leads" on leads;
create policy "anon can read leads"
  on leads for select
  to anon
  using (true);

-- NOTE: no insert/update/delete policy for anon on purpose. All mutations go
-- through the Next.js API routes (service key) and the agent worker (service key).
