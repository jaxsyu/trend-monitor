import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { api, type FeedItem, type Notification } from './api'

type Tab = 'radar' | 'outpost' | 'alerts'

function AuthBar({ score }: { score: number }) {
  const pct = Math.round(score * 100)
  const color = score >= 0.75 ? 'bg-teal-300' : score >= 0.5 ? 'bg-amber-300' : 'bg-pink-400'
  return (
    <div className="mt-2">
      <div className="flex items-center justify-between text-[11px] text-emerald-200/70 font-mono">
        <span>AUTH 可信度</span>
        <span>{pct}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-emerald-950/80 mt-1 overflow-hidden">
        <div className={`h-full ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function FeedCard({ item }: { item: FeedItem }) {
  return (
    <article className="relative border border-teal-400/15 bg-[var(--radar-panel)] backdrop-blur-md rounded-xl p-4 shadow-[0_0_0_1px_rgba(94,234,212,0.05)]">
      <div className="flex flex-wrap gap-2 items-center mb-2">
        <span className="text-[10px] uppercase tracking-widest font-mono text-teal-300/90 border border-teal-300/30 px-2 py-0.5 rounded-full">
          {item.source}
        </span>
        {item.watch_keyword && (
          <span className="text-[10px] font-mono text-pink-300/90">#{item.watch_keyword}</span>
        )}
        {item.domain_name && (
          <span className="text-[10px] font-mono text-emerald-300/80">@{item.domain_name}</span>
        )}
      </div>
      <h3 className="font-display text-lg leading-snug text-emerald-50">{item.title}</h3>
      {item.summary_zh && <p className="text-sm text-emerald-100/80 mt-2">{item.summary_zh}</p>}
      <AuthBar score={item.authenticity_score} />
      <a
        href={item.url}
        target="_blank"
        rel="noreferrer"
        className="inline-block mt-3 text-xs font-mono text-teal-300 hover:text-teal-200"
      >
        查看源信号 →
      </a>
    </article>
  )
}

function NotificationCard({
  note,
  onRead,
}: {
  note: Notification
  onRead: (id: number) => void
}) {
  return (
    <article
      className={`border rounded-xl p-4 ${note.read ? 'border-white/5 bg-black/20 opacity-70' : 'border-pink-400/30 bg-pink-950/20'}`}
    >
      <div className="flex justify-between gap-3">
        <div>
          <p className="text-[10px] font-mono uppercase tracking-wider text-pink-200/80">{note.kind}</p>
          <h3 className="font-display text-base text-emerald-50 mt-1">{note.title}</h3>
          <p className="text-sm text-emerald-100/75 mt-2 whitespace-pre-wrap">{note.body}</p>
          {note.url && (
            <a className="text-xs font-mono text-teal-300 mt-2 inline-block" href={note.url} target="_blank" rel="noreferrer">
              打开链接
            </a>
          )}
        </div>
        {!note.read && (
          <button
            onClick={() => onRead(note.id)}
            className="shrink-0 h-8 px-3 rounded-lg border border-teal-300/30 text-xs font-mono text-teal-200 hover:bg-teal-300/10"
          >
            已读
          </button>
        )}
      </div>
    </article>
  )
}

export default function App() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('radar')
  const [kw, setKw] = useState('')
  const [domainName, setDomainName] = useState('')
  const [domainScope, setDomainScope] = useState('')
  const [jobToken, setJobToken] = useState('')

  const health = useQuery({ queryKey: ['health'], queryFn: api.health, refetchInterval: 60_000 })
  const watches = useQuery({ queryKey: ['watches'], queryFn: api.watches })
  const domains = useQuery({ queryKey: ['domains'], queryFn: api.domains })
  const feed = useQuery({ queryKey: ['feed'], queryFn: api.feed, refetchInterval: 30_000 })
  const notifications = useQuery({ queryKey: ['notifications'], queryFn: api.notifications, refetchInterval: 15_000 })
  const jobs = useQuery({ queryKey: ['jobs'], queryFn: api.jobs, refetchInterval: 30_000 })

  const unreadCount = useMemo(
    () => (notifications.data || []).filter((n) => !n.read).length,
    [notifications.data],
  )

  useEffect(() => {
    const es = new EventSource('/api/v1/notifications/stream')
    es.onmessage = () => {
      qc.invalidateQueries({ queryKey: ['notifications'] })
      qc.invalidateQueries({ queryKey: ['feed'] })
    }
    return () => es.close()
  }, [qc])

  const createWatch = useMutation({
    mutationFn: () => api.createWatch(kw.trim()),
    onSuccess: () => {
      setKw('')
      qc.invalidateQueries({ queryKey: ['watches'] })
    },
  })

  const createDomain = useMutation({
    mutationFn: () =>
      api.createDomain({
        name: domainName.trim(),
        query_scope: domainScope.trim(),
        interval_minutes: 120,
      }),
    onSuccess: () => {
      setDomainName('')
      setDomainScope('')
      qc.invalidateQueries({ queryKey: ['domains'] })
    },
  })

  const runJobs = useMutation({
    mutationFn: () => api.runJobs('all', jobToken || undefined),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['jobs'] })
      qc.invalidateQueries({ queryKey: ['feed'] })
      qc.invalidateQueries({ queryKey: ['notifications'] })
      qc.invalidateQueries({ queryKey: ['health'] })
    },
  })

  const markRead = useMutation({
    mutationFn: (id: number) => api.markRead(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['notifications'] }),
  })

  return (
    <div className="relative z-10 min-h-screen">
      <header className="sticky top-0 z-20 border-b border-teal-400/10 bg-[#0a0f0d]/80 backdrop-blur-xl">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between gap-4">
          <div>
            <p className="text-[10px] font-mono tracking-[0.35em] text-teal-300/70">TREND MONITOR</p>
            <h1 className="font-display text-2xl md:text-3xl text-emerald-50">信号雷达 · 情报台</h1>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setTab('alerts')}
              className="relative rounded-full border border-pink-300/30 px-3 py-2 text-xs font-mono text-pink-100 hover:bg-pink-400/10"
            >
              通知
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-5 h-5 px-1 rounded-full bg-pink-400 text-black text-[10px] font-bold grid place-items-center">
                  {unreadCount}
                </span>
              )}
            </button>
          </div>
        </div>
        <nav className="max-w-6xl mx-auto px-4 pb-3 flex gap-2">
          {(
            [
              ['radar', '雷达台'],
              ['outpost', '哨所配置'],
              ['alerts', '通知中心'],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setTab(id)}
              className={`px-3 py-1.5 rounded-lg text-sm font-mono border ${
                tab === id
                  ? 'border-teal-300/50 bg-teal-300/10 text-teal-100'
                  : 'border-white/10 text-emerald-200/70 hover:border-teal-300/20'
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-6 grid lg:grid-cols-[260px_1fr] gap-6">
        <aside className="space-y-4">
          <section className="border border-teal-400/15 rounded-xl p-4 bg-[var(--radar-panel)]">
            <h2 className="font-display text-sm text-teal-100">运行状态</h2>
            <p className="text-xs font-mono text-emerald-200/70 mt-2">
              关键词轮询：每 {health.data?.watch_interval_minutes ?? '—'} 分钟
            </p>
            <p className="text-xs font-mono text-emerald-200/60 mt-1">
              最近任务：{health.data?.last_watch_job?.status ?? '—'}
            </p>
            <button
              onClick={() => runJobs.mutate()}
              disabled={runJobs.isPending}
              className="mt-3 w-full rounded-lg bg-teal-300 text-black text-sm font-semibold py-2 hover:bg-teal-200 disabled:opacity-60"
            >
              {runJobs.isPending ? '扫描中…' : '立即扫描'}
            </button>
            <input
              value={jobToken}
              onChange={(e) => setJobToken(e.target.value)}
              placeholder="JOB_TRIGGER_TOKEN（可选）"
              className="mt-2 w-full bg-black/30 border border-white/10 rounded-lg px-2 py-1.5 text-xs font-mono"
            />
          </section>

          <section className="border border-teal-400/15 rounded-xl p-4 bg-[var(--radar-panel)]">
            <h2 className="font-display text-sm text-teal-100">监控哨所</h2>
            <ul className="mt-2 space-y-1 text-xs font-mono text-emerald-100/80 max-h-40 overflow-auto">
              {(watches.data || []).map((w) => (
                <li key={w.id}>#{w.keyword}</li>
              ))}
              {(domains.data || []).map((d) => (
                <li key={d.id}>@{d.name}</li>
              ))}
            </ul>
          </section>
        </aside>

        <section>
          {tab === 'radar' && (
            <div className="space-y-4">
              <div className="flex items-end justify-between gap-3">
                <h2 className="font-display text-xl text-emerald-50">实时情报流</h2>
                <span className="text-xs font-mono text-emerald-200/60">
                  共 {feed.data?.total ?? 0} 条已鉴别信号
                </span>
              </div>
              <div className="space-y-3">
                {(feed.data?.items || []).map((item) => (
                  <FeedCard key={item.id} item={item} />
                ))}
                {(feed.data?.items || []).length === 0 && (
                  <p className="text-sm text-emerald-200/60 border border-dashed border-teal-300/20 rounded-xl p-6">
                    尚无命中。请在「哨所配置」添加关键词，或点击「立即扫描」。
                  </p>
                )}
              </div>
            </div>
          )}

          {tab === 'outpost' && (
            <div className="space-y-6">
              <div className="border border-teal-400/15 rounded-xl p-4 bg-[var(--radar-panel)]">
                <h2 className="font-display text-lg">关键词监控</h2>
                <div className="mt-3 flex flex-col sm:flex-row gap-2">
                  <input
                    value={kw}
                    onChange={(e) => setKw(e.target.value)}
                    placeholder="例如：DeepSeek、Claude 4"
                    className="flex-1 bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm"
                  />
                  <button
                    onClick={() => createWatch.mutate()}
                    disabled={!kw.trim() || createWatch.isPending}
                    className="rounded-lg bg-teal-300 text-black px-4 py-2 text-sm font-semibold disabled:opacity-50"
                  >
                    添加
                  </button>
                </div>
              </div>

              <div className="border border-teal-400/15 rounded-xl p-4 bg-[var(--radar-panel)]">
                <h2 className="font-display text-lg">领域热点</h2>
                <div className="mt-3 grid gap-2">
                  <input
                    value={domainName}
                    onChange={(e) => setDomainName(e.target.value)}
                    placeholder="显示名称，例如：AI 编程"
                    className="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm"
                  />
                  <input
                    value={domainScope}
                    onChange={(e) => setDomainScope(e.target.value)}
                    placeholder="检索范围，例如：AI coding agents IDE"
                    className="bg-black/30 border border-white/10 rounded-lg px-3 py-2 text-sm"
                  />
                  <button
                    onClick={() => createDomain.mutate()}
                    disabled={!domainName.trim() || !domainScope.trim() || createDomain.isPending}
                    className="rounded-lg border border-teal-300/40 text-teal-100 px-4 py-2 text-sm font-mono hover:bg-teal-300/10 disabled:opacity-50"
                  >
                    添加领域（默认 2 小时简报）
                  </button>
                </div>
              </div>

              <div className="border border-white/10 rounded-xl p-4 bg-black/20">
                <h2 className="font-display text-lg">任务日志</h2>
                <ul className="mt-3 space-y-2 max-h-64 overflow-auto">
                  {(jobs.data || []).map((j) => (
                    <li key={j.id} className="text-xs font-mono text-emerald-100/75 border-b border-white/5 pb-2">
                      #{j.id} {j.job_type} · {j.status} · {j.message}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {tab === 'alerts' && (
            <div className="space-y-3">
              <AlertsToolbar
                unreadCount={unreadCount}
                onReadAll={() => api.markAllRead().then(() => qc.invalidateQueries({ queryKey: ['notifications'] }))}
              />
              {(notifications.data || []).map((n) => (
                <NotificationCard key={n.id} note={n} onRead={(id) => markRead.mutate(id)} />
              ))}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

function AlertsToolbar({ unreadCount, onReadAll }: { unreadCount: number; onReadAll: () => void }) {
  return (
    <div className="flex items-center justify-between">
      <h2 className="font-display text-xl">通知中心</h2>
      {unreadCount > 0 && (
        <button onClick={onReadAll} className="text-xs font-mono text-teal-300 hover:text-teal-200">
          全部标为已读
        </button>
      )}
    </div>
  )
}