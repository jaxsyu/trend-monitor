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

export type Engagement = {
  views?: number | null
  likes?: number | null
  retweets?: number | null
  replies?: number | null
  danmaku?: number | null
  favorites?: number | null
  coins?: number | null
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
  fetched_at?: string | null
  engagement?: Engagement | null
  is_official?: boolean
  created_at: string
  watch_keyword: string | null
  domain_name: string | null
}

export type FeedPage = {
  items: FeedItem[]
  total: number
  page: number
  page_size: number
}

export type FeedSort =
  | 'fetched_desc'
  | 'fetched_asc'
  | 'published_desc'
  | 'published_asc'
  | 'relevance_desc'
  | 'relevance_asc'

export type FeedQuery = {
  page?: number
  page_size?: number
  source?: string
  watch_keyword?: string
  today_only?: boolean
  min_relevance?: number
  sort?: FeedSort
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

export type NotificationPage = {
  items: Notification[]
  total: number
  page: number
  page_size: number
}

export type NotificationQuery = {
  page?: number
  page_size?: number
  read_filter?: 'all' | 'unread' | 'read'
}

export type DashboardStats = {
  feed_total: number
  feed_today: number
  watches_enabled: number
  watches_total: number
  notifications_unread: number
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

function qs(params: Record<string, string | number | boolean | undefined>) {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === '') continue
    sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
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
  stats: () => req<DashboardStats>('/api/v1/stats'),
  watches: () => req<Watch[]>('/api/v1/watches'),
  createWatch: (keyword: string) =>
    req<Watch>('/api/v1/watches', { method: 'POST', body: JSON.stringify({ keyword }) }),
  patchWatch: (id: number, body: { enabled?: boolean }) =>
    req<Watch>(`/api/v1/watches/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteWatch: (id: number) => req<{ ok: boolean }>(`/api/v1/watches/${id}`, { method: 'DELETE' }),
  domains: () => req<Domain[]>('/api/v1/domains'),
  createDomain: (body: { name: string; query_scope: string; interval_minutes: number }) =>
    req<Domain>('/api/v1/domains', { method: 'POST', body: JSON.stringify(body) }),
  deleteDomain: (id: number) => req<{ ok: boolean }>(`/api/v1/domains/${id}`, { method: 'DELETE' }),
  feed: (query: FeedQuery = {}) =>
    req<FeedPage>(
      `/api/v1/feed${qs({
        page: query.page ?? 1,
        page_size: query.page_size ?? 20,
        source: query.source,
        watch_keyword: query.watch_keyword,
        today_only: query.today_only || undefined,
        min_relevance: query.min_relevance,
        sort: query.sort ?? 'fetched_desc',
      })}`,
    ),
  deleteFeedItem: (id: number) => req<{ ok: boolean }>(`/api/v1/feed/${id}`, { method: 'DELETE' }),
  clearFeed: () => req<{ ok: boolean; count: number }>('/api/v1/feed', { method: 'DELETE' }),
  notifications: (query: NotificationQuery = {}) =>
    req<NotificationPage>(
      `/api/v1/notifications${qs({
        page: query.page ?? 1,
        page_size: query.page_size ?? 20,
        read_filter: query.read_filter ?? 'all',
      })}`,
    ),
  markRead: (id: number) =>
    req<Notification>(`/api/v1/notifications/${id}/read`, { method: 'PATCH' }),
  markAllRead: () => req<{ ok: boolean }>('/api/v1/notifications/read-all', { method: 'POST' }),
  deleteNotification: (id: number) =>
    req<{ ok: boolean }>(`/api/v1/notifications/${id}`, { method: 'DELETE' }),
  clearNotifications: () =>
    req<{ ok: boolean; count: number }>('/api/v1/notifications', { method: 'DELETE' }),
  jobs: () => req<JobRun[]>('/api/v1/jobs'),
  runJobs: (job_type: 'all' | 'watch' | 'domain' = 'all', token?: string) =>
    req<{ ok: boolean }>('/api/v1/jobs/run', {
      method: 'POST',
      body: JSON.stringify({ job_type, token: token || null }),
    }),
}