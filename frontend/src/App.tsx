import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { api, type Domain, type FeedItem, type Notification, type Watch } from './api'
import { BackgroundGradient } from './components/aceternity/BackgroundGradient'
import { CardSpotlight } from './components/aceternity/CardSpotlight'
import { MovingBorderButton } from './components/aceternity/MovingBorderButton'
import { Spotlight } from './components/aceternity/Spotlight'
import { cn } from './lib/utils'

type Tab = 'radar' | 'outpost' | 'alerts'

const SOURCE_LABELS: Record<string, string> = {
  x: 'X / Twitter',
  rss: 'RSS',
  web_search: '网页搜索',
  search_news: '新闻搜索',
  search_weibo: '微博',
  search_bilibili: '哔哩哔哩',
  bilibili: '哔哩哔哩',
}

function sourceLabel(source: string) {
  return SOURCE_LABELS[source] ?? source
}

function formatPublished(iso: string | null | undefined) {
  if (!iso) return '时间未标注（检索结果）'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '时间未标注'
  return d.toLocaleString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

const TABS: { id: Tab; label: string; hint: string }[] = [
  { id: 'radar', label: '热点流', hint: '先看这里' },
  { id: 'outpost', label: '监控管理', hint: '关键词与领域' },
  { id: 'alerts', label: '通知', hint: '第一时间提醒' },
]

function RelevanceBar({ score }: { score: number }) {
  const pct = Math.round(score * 100)
  const tone =
    score >= 0.75 ? 'from-cyan-400 to-cyan-300' : score >= 0.5 ? 'from-amber-400 to-amber-300' : 'from-rose-400 to-rose-300'
  return (
    <div className="mt-3">
      <div className="flex items-center justify-between text-[11px] text-slate-400 font-mono">
        <span>相关性</span>
        <span className="text-slate-300">{pct}%</span>
      </div>
      <div className="h-1 mt-1.5 rounded-full bg-slate-800 overflow-hidden">
        <div className={cn('h-full rounded-full bg-gradient-to-r', tone)} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

function FeedCard({ item }: { item: FeedItem }) {
  return (
    <CardSpotlight className="p-4 md:p-5">
      <div className="flex flex-wrap gap-2 items-center">
        <span className="text-[10px] uppercase tracking-wider font-mono text-cyan-400/90 bg-cyan-400/10 px-2 py-0.5 rounded-md">
          {sourceLabel(item.source)}
        </span>
        {item.watch_keyword && (
          <span className="text-[11px] text-violet-300 font-medium">#{item.watch_keyword}</span>
        )}
        {item.domain_name && <span className="text-[11px] text-slate-400">@{item.domain_name}</span>}
        {item.author && item.source === 'x' && (
          <span className="text-[11px] text-emerald-300/90">@{item.author.replace(/^@/, '')}</span>
        )}
        {item.keyword_mentioned !== undefined && (
          <span
            className={cn(
              'text-[10px] font-mono px-2 py-0.5 rounded',
              item.keyword_mentioned ? 'bg-violet-400/15 text-violet-300' : 'bg-slate-700/50 text-slate-400',
            )}
          >
            {item.keyword_mentioned ? '含关键词字面' : '关联命中'}
          </span>
        )}
      </div>
      <p className="text-[11px] text-slate-500 font-mono mt-2">{formatPublished(item.published_at)}</p>
      <h3 className="font-display text-lg md:text-xl font-semibold text-slate-50 mt-1 leading-snug">{item.title}</h3>
      {item.summary_zh && <p className="text-sm text-slate-400 mt-2 leading-relaxed">{item.summary_zh}</p>}
      {item.relation_zh && (
        <p className="text-sm text-slate-300/90 mt-2 leading-relaxed border-l-2 border-cyan-500/30 pl-3">
          {item.relation_zh}
        </p>
      )}
      <RelevanceBar score={item.relevance_score} />
      <a
        href={item.url}
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-1 mt-4 text-xs font-medium text-cyan-400 hover:text-cyan-300 transition-colors"
      >
        打开原文继续深挖 →
      </a>
    </CardSpotlight>
  )
}

function NotificationCard({ note, onRead }: { note: Notification; onRead: (id: number) => void }) {
  return (
    <CardSpotlight
      className={cn('p-4', note.read ? 'opacity-75' : 'border-cyan-500/20 shadow-[0_0_24px_-12px_rgba(34,211,238,0.35)]')}
    >
      <div className="flex justify-between gap-3">
        <div className="min-w-0">
          {!note.read && (
            <span className="inline-block text-[10px] font-mono text-cyan-300 bg-cyan-400/10 px-2 py-0.5 rounded mb-2">
              新
            </span>
          )}
          <p className="text-[10px] font-mono uppercase tracking-wider text-slate-500">{note.kind}</p>
          <h3 className="font-display font-semibold text-slate-100 mt-1">{note.title}</h3>
          <p className="text-sm text-slate-400 mt-2 whitespace-pre-wrap leading-relaxed">{note.body}</p>
          {note.url && (
            <a
              className="text-xs text-cyan-400 mt-2 inline-block hover:text-cyan-300"
              href={note.url}
              target="_blank"
              rel="noreferrer"
            >
              查看链接
            </a>
          )}
        </div>
        {!note.read && (
          <button
            type="button"
            onClick={() => onRead(note.id)}
            className="shrink-0 h-9 px-3 rounded-lg border border-white/10 text-xs text-slate-300 hover:bg-white/5 hover:border-cyan-500/30 transition-colors"
          >
            标为已读
          </button>
        )}
      </div>
    </CardSpotlight>
  )
}

function ManageRow({
  label,
  meta,
  onDelete,
  deleting,
}: {
  label: string
  meta?: string
  onDelete: () => void
  deleting: boolean
}) {
  return (
    <li className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-slate-900/40 px-3 py-2">
      <div className="min-w-0 flex-1">
        <p className="text-sm text-slate-100 truncate">{label}</p>
        {meta && <p className="text-[11px] text-slate-500 truncate mt-0.5">{meta}</p>}
      </div>
      <button
        type="button"
        onClick={onDelete}
        disabled={deleting}
        className="shrink-0 text-xs px-2.5 py-1.5 rounded-md text-rose-300/90 border border-rose-500/20 hover:bg-rose-500/10 disabled:opacity-40 transition-colors"
        aria-label={`删除 ${label}`}
      >
        删除
      </button>
    </li>
  )
}

export default function App() {
  const qc = useQueryClient()
  const [tab, setTab] = useState<Tab>('radar')
  const [kw, setKw] = useState('')
  const [domainName, setDomainName] = useState('')
  const [domainScope, setDomainScope] = useState('')
  const [jobToken, setJobToken] = useState('')
  const [showTokenField, setShowTokenField] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [deletingWatchId, setDeletingWatchId] = useState<number | null>(null)
  const [deletingDomainId, setDeletingDomainId] = useState<number | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<
    { type: 'watch'; id: number; label: string } | { type: 'domain'; id: number; label: string } | null
  >(null)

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

  const invalidateMonitor = () => {
    qc.invalidateQueries({ queryKey: ['watches'] })
    qc.invalidateQueries({ queryKey: ['domains'] })
  }

  const createWatch = useMutation({
    mutationFn: () => api.createWatch(kw.trim()),
    onSuccess: () => {
      setKw('')
      invalidateMonitor()
    },
  })

  const deleteWatch = useMutation({
    mutationFn: (id: number) => api.deleteWatch(id),
    onMutate: (id) => setDeletingWatchId(id),
    onSuccess: () => {
      setActionError(null)
      invalidateMonitor()
    },
    onError: (err: Error) => setActionError(err.message || '删除关键词失败'),
    onSettled: () => setDeletingWatchId(null),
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
      invalidateMonitor()
    },
  })

  const deleteDomain = useMutation({
    mutationFn: (id: number) => api.deleteDomain(id),
    onMutate: (id) => setDeletingDomainId(id),
    onSuccess: () => {
      setActionError(null)
      invalidateMonitor()
    },
    onError: (err: Error) => setActionError(err.message || '删除领域失败'),
    onSettled: () => setDeletingDomainId(null),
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
    <div className="relative min-h-screen">
      <Spotlight />
      <div className="relative z-10">
        <header className="sticky top-0 z-20 border-b border-white/[0.06] bg-neutral-950/75 backdrop-blur-xl">
          <div className="max-w-6xl mx-auto px-4 py-4 flex flex-wrap items-start justify-between gap-4">
            <div>
              <p className="text-[11px] font-mono text-cyan-500/80 tracking-wide">为创作者抢时间</p>
              <h1 className="font-display text-2xl md:text-3xl font-bold text-white tracking-tight">
                实时热点雷达
              </h1>
              <p className="text-sm text-slate-400 mt-1 max-w-md">
                少刷噪音，多抓值得分享的变更——发现、鉴别、通知，一条龙。
              </p>
            </div>
            <button
              type="button"
              onClick={() => setTab('alerts')}
              className="relative mt-1 rounded-xl border border-white/10 bg-slate-900/80 px-4 py-2.5 text-sm text-slate-200 hover:border-cyan-500/30 transition-colors min-h-[44px]"
            >
              通知
              {unreadCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 min-w-5 h-5 px-1 rounded-full bg-cyan-400 text-neutral-950 text-[10px] font-bold grid place-items-center">
                  {unreadCount}
                </span>
              )}
            </button>
          </div>
          <nav className="max-w-6xl mx-auto px-4 pb-3 flex flex-wrap gap-2" aria-label="主导航">
            {TABS.map(({ id, label, hint }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={cn(
                  'min-h-[44px] px-4 py-2 rounded-xl text-sm transition-colors border text-left',
                  tab === id
                    ? 'border-cyan-500/40 bg-cyan-500/10 text-cyan-50'
                    : 'border-transparent bg-slate-900/50 text-slate-400 hover:text-slate-200 hover:bg-slate-800/60',
                )}
              >
                <span className="font-medium">{label}</span>
                <span className="hidden sm:inline text-slate-500 text-xs ml-2">· {hint}</span>
              </button>
            ))}
          </nav>
        </header>

        <main className="max-w-6xl mx-auto px-4 py-6 lg:py-8 grid lg:grid-cols-[minmax(0,280px)_1fr] gap-6 lg:gap-8">
          <aside className="space-y-4 lg:sticky lg:top-36 lg:self-start">
            <BackgroundGradient animate className="bg-neutral-950/90 p-4 border border-white/[0.06]">
              <h2 className="font-display text-sm font-semibold text-slate-100">扫描状态</h2>
              <dl className="mt-3 space-y-2 text-xs text-slate-400">
                <div className="flex justify-between gap-2">
                  <dt>关键词轮询</dt>
                  <dd className="font-mono text-slate-300">每 {health.data?.watch_interval_minutes ?? '—'} 分钟</dd>
                </div>
                <div className="flex justify-between gap-2">
                  <dt>上次任务</dt>
                  <dd className="font-mono text-slate-300">{health.data?.last_watch_job?.status ?? '—'}</dd>
                </div>
              </dl>
              <div className="mt-4 space-y-2">
                <MovingBorderButton onClick={() => runJobs.mutate()} disabled={runJobs.isPending}>
                  {runJobs.isPending ? '正在拉取信号…' : '立即扫描全网信号'}
                </MovingBorderButton>
                <button
                  type="button"
                  onClick={() => setShowTokenField((v) => !v)}
                  className="w-full text-[11px] text-slate-500 hover:text-slate-400 py-1"
                >
                  {showTokenField ? '收起口令' : '后端开了扫描口令？点这里填写'}
                </button>
                {showTokenField && (
                  <div className="space-y-1">
                    <input
                      value={jobToken}
                      onChange={(e) => setJobToken(e.target.value)}
                      placeholder="手动扫描口令（.env 未配置可留空）"
                      className="w-full rounded-lg bg-slate-900 border border-white/10 px-3 py-2 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-cyan-500/40"
                    />
                    <p className="text-[10px] leading-relaxed text-slate-500">
                      若在服务端设置了 <span className="font-mono text-slate-400">JOB_TRIGGER_TOKEN</span>
                      ，手动扫描时需填写同一口令，防止他人误触发。
                    </p>
                  </div>
                )}
              </div>
            </BackgroundGradient>

            <section className="rounded-xl border border-white/[0.06] bg-slate-900/40 p-4">
              <h2 className="text-xs font-mono uppercase tracking-wider text-slate-500">当前监控</h2>
              <ul className="mt-2 space-y-1 text-sm text-slate-300 max-h-36 overflow-y-auto">
                {(watches.data || []).length === 0 && (domains.data || []).length === 0 && (
                  <li className="text-xs text-slate-500 py-2">还没有监控项</li>
                )}
                {(watches.data || []).map((w: Watch) => (
                  <li key={w.id} className="truncate">
                    <span className="text-violet-400">#</span>
                    {w.keyword}
                  </li>
                ))}
                {(domains.data || []).map((d: Domain) => (
                  <li key={d.id} className="truncate">
                    <span className="text-cyan-500">@</span>
                    {d.name}
                  </li>
                ))}
              </ul>
            </section>
          </aside>

          <section className="min-w-0">
            {tab === 'radar' && (
              <div className="space-y-4">
                <RadarFeedHeader unread={unreadCount} total={feed.data?.total ?? 0} />
                <div className="space-y-3">
                  {(feed.data?.items || []).map((item) => (
                    <FeedCard key={item.id} item={item} />
                  ))}
                  {(feed.data?.items || []).length === 0 && (
                    <CardSpotlight className="p-8 text-center">
                      <p className="font-display text-lg text-slate-200">目前还没有命中</p>
                      <p className="text-sm text-slate-500 mt-2">
                        去「监控管理」加几个你在跟的关键词，或点左侧「立即扫描」。
                      </p>
                    </CardSpotlight>
                  )}
                </div>
              </div>
            )}

            {tab === 'outpost' && (
              <div className="space-y-6">
                {actionError && (
                  <div className="rounded-lg border border-rose-500/30 bg-rose-950/30 px-3 py-2 text-xs text-rose-200">
                    {actionError}
                  </div>
                )}
                <CardSpotlight className="p-5">
                  <h2 className="font-display text-lg font-semibold text-white">关键词</h2>
                  <p className="text-xs text-slate-500 mt-1">模型名、产品名、你准备在内容里写的那个词。</p>
                  <div className="mt-4 flex flex-col sm:flex-row gap-2">
                    <input
                      value={kw}
                      onChange={(e) => setKw(e.target.value)}
                      placeholder="例如 DeepSeek、Claude、Cursor"
                      className="flex-1 rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                      onKeyDown={(e) => e.key === 'Enter' && kw.trim() && createWatch.mutate()}
                    />
                    <button
                      type="button"
                      onClick={() => createWatch.mutate()}
                      disabled={!kw.trim() || createWatch.isPending}
                      className="rounded-lg bg-cyan-500 text-neutral-950 font-semibold px-5 py-2.5 text-sm hover:bg-cyan-400 disabled:opacity-40 min-h-[44px]"
                    >
                      添加
                    </button>
                  </div>
                  <ul className="mt-4 space-y-2">
                    {(watches.data || []).map((w) => (
                      <ManageRow
                        key={w.id}
                        label={`# ${w.keyword}`}
                        onDelete={() => setConfirmDelete({ type: 'watch', id: w.id, label: w.keyword })}
                        deleting={deletingWatchId === w.id}
                      />
                    ))}
                    {(watches.data || []).length === 0 && (
                      <p className="text-xs text-slate-500">暂无关键词</p>
                    )}
                  </ul>
                </CardSpotlight>

                <CardSpotlight className="p-5">
                  <h2 className="font-display text-lg font-semibold text-white">领域热点</h2>
                  <p className="text-xs text-slate-500 mt-1">定期产出简报，帮你看一片战场而不是一个词。</p>
                  <div className="mt-4 grid gap-2 sm:grid-cols-2">
                    <input
                      value={domainName}
                      onChange={(e) => setDomainName(e.target.value)}
                      placeholder="名称，如 AI 编程"
                      className="rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                    />
                    <input
                      value={domainScope}
                      onChange={(e) => setDomainScope(e.target.value)}
                      placeholder="检索语义，如 AI coding agents"
                      className="sm:col-span-2 rounded-lg bg-slate-900/80 border border-white/10 px-3 py-2.5 text-sm focus:outline-none focus:border-cyan-500/40"
                    />
                    <button
                      type="button"
                      onClick={() => createDomain.mutate()}
                      disabled={!domainName.trim() || !domainScope.trim() || createDomain.isPending}
                      className="sm:col-span-2 rounded-lg border border-cyan-500/30 text-cyan-100 py-2.5 text-sm hover:bg-cyan-500/10 disabled:opacity-40 min-h-[44px]"
                    >
                      添加领域（默认每 2 小时简报）
                    </button>
                  </div>
                  <ul className="mt-4 space-y-2">
                    {(domains.data || []).map((d) => (
                      <ManageRow
                        key={d.id}
                        label={`@ ${d.name}`}
                        meta={d.query_scope}
                        onDelete={() => setConfirmDelete({ type: 'domain', id: d.id, label: d.name })}
                        deleting={deletingDomainId === d.id}
                      />
                    ))}
                    {(domains.data || []).length === 0 && (
                      <p className="text-xs text-slate-500">暂无领域</p>
                    )}
                  </ul>
                </CardSpotlight>

                <section className="rounded-xl border border-white/[0.06] bg-slate-900/30 p-4">
                  <h2 className="font-display text-sm font-semibold text-slate-200">任务日志</h2>
                  <ul className="mt-3 space-y-2 max-h-56 overflow-y-auto font-mono text-[11px] text-slate-500">
                    {(jobs.data || []).map((j) => (
                      <li key={j.id} className="border-b border-white/[0.04] pb-2 last:border-0">
                        <span className="text-slate-400">#{j.id}</span> {j.job_type} ·{' '}
                        <span className={j.status === 'success' ? 'text-emerald-500/90' : 'text-amber-500/90'}>
                          {j.status}
                        </span>
                      </li>
                    ))}
                  </ul>
                </section>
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
                {(notifications.data || []).length === 0 && (
                  <CardSpotlight className="p-8 text-center text-sm text-slate-500">暂无通知</CardSpotlight>
                )}
              </div>
            )}
          </section>
        </main>
      </div>

      {confirmDelete && (
        <div
          role="presentation"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm"
          onClick={() => setConfirmDelete(null)}
        >
          <CardSpotlight className="w-full max-w-sm p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-display font-semibold text-white">确认删除？</h3>
            <p className="text-sm text-slate-400 mt-2">
              {confirmDelete.type === 'watch' ? '关键词' : '领域'}「{confirmDelete.label}」将从监控列表移除，历史采集条目会保留。
            </p>
            <div className="mt-4 flex gap-2 justify-end">
              <button
                type="button"
                onClick={() => setConfirmDelete(null)}
                className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-white/5"
              >
                取消
              </button>
              <button
                type="button"
                onClick={() => {
                  const item = confirmDelete
                  setConfirmDelete(null)
                  if (item.type === 'watch') deleteWatch.mutate(item.id)
                  else deleteDomain.mutate(item.id)
                }}
                className="px-4 py-2 rounded-lg text-sm font-medium bg-rose-500/90 text-white hover:bg-rose-500"
              >
                删除
              </button>
            </div>
          </CardSpotlight>
        </div>
      )}
    </div>
  )
}

function RadarFeedHeader({ unread, total }: { unread: number; total: number }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-2">
      <div>
        <h2 className="font-display text-xl font-semibold text-white">值得跟进的热点</h2>
        <p className="text-xs text-slate-500 mt-0.5">
          {unread > 0 ? `有 ${unread} 条新通知等你处理` : '保持刷新，有料会弹上来'}
        </p>
      </div>
      <span className="text-xs font-mono text-slate-500">已鉴别 {total} 条</span>
    </div>
  )
}

function AlertsToolbar({ unreadCount, onReadAll }: { unreadCount: number; onReadAll: () => void }) {
  return (
    <div className="flex items-center justify-between gap-3">
      <h2 className="font-display text-xl font-semibold text-white">通知中心</h2>
      {unreadCount > 0 && (
        <button
          type="button"
          onClick={onReadAll}
          className="text-xs text-cyan-400 hover:text-cyan-300 min-h-[44px] px-2"
        >
          全部标为已读
        </button>
      )}
    </div>
  )
}