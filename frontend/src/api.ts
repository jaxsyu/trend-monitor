export type Watch = {
  id: number
  keyword: string
  enabled: boolean
  created_at: string
}

export type Domain = {
  id: number
  name: string
  query_scope: string
  interval_minutes: number
  enabled: boolean
  last_run_at: string | null
  created_at: string
}

export type FeedItem = {
  id: number
  source: string
  author?: string
  url: string
  title: string
  summary_zh: string
  relevance_score: number
  keyword_mentioned?: boolean
  relation_zh?: string
  flags: string[]
  published_at: string | null
  created_at: string
  watch_keyword: string | null
  domain_name: string | null
}

export type Notification = {
  id: number
  kind: string
  title: string
  body: string
  url: string
  read: boolean
  created_at: string
}

export type JobRun = {
  id: number
  job_type: string
  status: string
  message: string
  meta_json: string
  started_at: string
  finished_at: string | null
}

export type Health = {
  status: string
  watch_interval_minutes: number
  last_watch_job: JobRun | null
  last_domain_job: JobRun | null
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || res.statusText)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => req<Health>('/api/v1/health'),
  watches: () => req<Watch[]>('/api/v1/watches'),
  createWatch: (keyword: string) =>
    req<Watch>('/api/v1/watches', { method: 'POST', body: JSON.stringify({ keyword }) }),
  deleteWatch: (id: number) => req<{ ok: boolean }>(`/api/v1/watches/${id}`, { method: 'DELETE' }),
  domains: () => req<Domain[]>('/api/v1/domains'),
  createDomain: (body: { name: string; query_scope: string; interval_minutes: number }) =>
    req<Domain>('/api/v1/domains', { method: 'POST', body: JSON.stringify(body) }),
  deleteDomain: (id: number) => req<{ ok: boolean }>(`/api/v1/domains/${id}`, { method: 'DELETE' }),
  feed: () => req<{ items: FeedItem[]; total: number }>('/api/v1/feed?page=1&page_size=50'),
  notifications: () => req<Notification[]>('/api/v1/notifications'),
  markRead: (id: number) =>
    req<Notification>(`/api/v1/notifications/${id}/read`, { method: 'PATCH' }),
  markAllRead: () => req<{ ok: boolean }>('/api/v1/notifications/read-all', { method: 'POST' }),
  jobs: () => req<JobRun[]>('/api/v1/jobs'),
  runJobs: (job_type: 'all' | 'watch' | 'domain' = 'all', token?: string) =>
    req<{ ok: boolean }>('/api/v1/jobs/run', {
      method: 'POST',
      body: JSON.stringify({ job_type, token: token || null }),
    }),
}