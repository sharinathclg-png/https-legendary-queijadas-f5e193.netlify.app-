-- Run this in Supabase → SQL Editor → New Query → Click RUN

create table if not exists public.food_logs (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid references auth.users(id) on delete cascade not null,
  name        text not null,
  calories    numeric default 0,
  protein     numeric default 0,
  carbs       numeric default 0,
  fat         numeric default 0,
  sugar       numeric default 0,
  salt        numeric default 0,
  logged_at   timestamptz default now(),
  created_at  timestamptz default now()
);

create table if not exists public.chat_history (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid references auth.users(id) on delete cascade not null,
  role        text check (role in ('user', 'model')) not null,
  text        text not null,
  created_at  timestamptz default now()
);

alter table public.food_logs    enable row level security;
alter table public.chat_history enable row level security;

create policy "Users can view own food logs"    on public.food_logs for select using (auth.uid() = user_id);
create policy "Users can insert own food logs"  on public.food_logs for insert with check (auth.uid() = user_id);
create policy "Users can delete own food logs"  on public.food_logs for delete using (auth.uid() = user_id);

create policy "Users can view own chat"   on public.chat_history for select using (auth.uid() = user_id);
create policy "Users can insert own chat" on public.chat_history for insert with check (auth.uid() = user_id);
create policy "Users can delete own chat" on public.chat_history for delete using (auth.uid() = user_id);
