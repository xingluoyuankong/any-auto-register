import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import { getPlatforms } from '@/lib/app-data'
import { getAuthToken, setAuthToken, API, cn } from '@/lib/utils'
import Dashboard from '@/pages/Dashboard'
import Accounts from '@/pages/Accounts'
import Register from '@/pages/Register'
import Proxies from '@/pages/Proxies'
import SettingsPage from '@/pages/SettingsPage'
import TaskHistory from '@/pages/TaskHistory'
import UpdateBanner from '@/components/UpdateBanner'
import {
  ChevronRight,
  History,
  LayoutDashboard,
  Moon,
  Settings as SettingsIcon,
  Sun,
  Monitor,
  Users,
  PanelLeftClose,
  PanelLeft,
  AlertTriangle,
  Wrench,
} from 'lucide-react'

/* ------------------------------------------------------------------ */
/*  Sidebar                                                            */
/* ------------------------------------------------------------------ */

type NavItem = { path: string; label: string; icon: any; exact?: boolean }

const NAV_ITEMS: NavItem[] = [
  { path: '/', label: '总览', icon: LayoutDashboard, exact: true },
  { path: '/history', label: '任务', icon: History },
]

function Sidebar({
  theme,
  toggleTheme,
  collapsed,
  setCollapsed,
}: {
  theme: string
  toggleTheme: () => void
  collapsed: boolean
  setCollapsed: (v: boolean) => void
}) {
  const location = useLocation()
  const navigate = useNavigate()
  const [platforms, setPlatforms] = useState<{ key: string; label: string }[]>([])
  const [accountsOpen, setAccountsOpen] = useState(location.pathname.startsWith('/accounts'))

  useEffect(() => {
    getPlatforms()
      .then((data) => setPlatforms((data || []).map((p: any) => ({ key: p.name, label: p.display_name }))))
      .catch(() => setPlatforms([]))
  }, [])

  useEffect(() => {
    if (location.pathname.startsWith('/accounts')) setAccountsOpen(true)
  }, [location.pathname])

  const isAccounts = location.pathname.startsWith('/accounts')
  const isSettings = location.pathname === '/settings'

  const navLinkClass = (active: boolean) =>
    cn(
      'group flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors',
      active
        ? 'bg-[var(--accent-soft)] text-[var(--text-primary)]'
        : 'text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]',
      collapsed && 'justify-center px-0'
    )

  const iconClass = (active: boolean) =>
    cn('h-[18px] w-[18px] shrink-0', active ? 'text-[var(--accent)]' : 'text-[var(--text-muted)] group-hover:text-[var(--text-secondary)]')

  return (
    <aside
      className={cn(
        'flex h-screen flex-col border-r border-[var(--border)] bg-[var(--bg-surface)] transition-[width] duration-200',
        collapsed ? 'w-16' : 'w-[220px]'
      )}
    >
      {/* Header */}
      <div className={cn('flex h-12 shrink-0 items-center border-b border-[var(--border)] px-3', collapsed && 'justify-center')}>
        {!collapsed && (
          <div className="flex items-center gap-2.5 min-w-0 flex-1">
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[var(--accent)] text-[11px] font-bold text-white">
              A
            </div>
            <span className="truncate text-sm font-semibold text-[var(--text-primary)]">Auto Register</span>
          </div>
        )}
        {collapsed && (
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-[var(--accent)] text-[11px] font-bold text-white">
            A
          </div>
        )}
      </div>

      {/* Nav */}
      <nav className="flex-1 overflow-y-auto px-2 py-3 space-y-0.5">
        {NAV_ITEMS.map(({ path, label, icon: Icon, exact }) => {
          const active = exact ? location.pathname === path : location.pathname.startsWith(path)
          return (
            <NavLink key={path} to={path} end={exact} className={navLinkClass(active)} title={collapsed ? label : undefined}>
              <Icon className={iconClass(active)} />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          )
        })}

        {/* Accounts with sub-items */}
        <div>
          <button
            onClick={() => {
              if (collapsed) {
                navigate('/accounts')
              } else {
                setAccountsOpen(!accountsOpen)
              }
            }}
            className={cn(navLinkClass(isAccounts), 'w-full')}
            title={collapsed ? '账号' : undefined}
          >
            <Users className={iconClass(isAccounts)} />
            {!collapsed && (
              <>
                <span className="flex-1 text-left">账号</span>
                <ChevronRight className={cn('h-3 w-3 text-[var(--text-muted)] transition-transform duration-150', accountsOpen && 'rotate-90')} />
              </>
            )}
          </button>
          {!collapsed && accountsOpen && (
            <div className="ml-[21px] mt-0.5 space-y-px border-l border-[var(--border)] pl-3">
              {platforms.map((p) => (
                <NavLink
                  key={p.key}
                  to={`/accounts/${p.key}`}
                  className={({ isActive }) =>
                    cn(
                      'block rounded-md px-2.5 py-1.5 text-[13px] transition-colors',
                      isActive
                        ? 'text-[var(--text-primary)] font-medium bg-[var(--bg-hover)]'
                        : 'text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]'
                    )
                  }
                >
                  {p.label}
                </NavLink>
              ))}
            </div>
          )}
        </div>

        {/* Divider */}
        {!collapsed && <div className="!my-2 mx-1 border-t border-[var(--border)]" />}

        {/* Settings with sub-items */}
        <div>
          <button
            onClick={() => {
              if (collapsed) {
                navigate('/settings')
              } else {
                navigate('/settings')
              }
            }}
            className={cn(navLinkClass(isSettings), 'w-full')}
            title={collapsed ? '设置' : undefined}
          >
            <SettingsIcon className={iconClass(isSettings)} />
            {!collapsed && <span>设置</span>}
          </button>
          {!collapsed && isSettings && (
            <div className="ml-[21px] mt-0.5 space-y-px border-l border-[var(--border)] pl-3">
              {[
                { label: '通用', hash: 'general' },
                { label: '注册策略', hash: 'register' },
                { label: '邮箱服务', hash: 'mailbox' },
                { label: '验证服务', hash: 'captcha' },
                { label: '接码服务', hash: 'sms' },
                { label: '代理资源', hash: 'proxies' },
                { label: 'ChatGPT', hash: 'chatgpt' },
                { label: '高级', hash: 'advanced' },
                { label: '关于', hash: 'about' },
              ].map((item) => {
                const params = new URLSearchParams(location.search)
                const currentTab = params.get('tab') || 'general'
                const active = currentTab === item.hash
                return (
                  <NavLink
                    key={item.hash}
                    to={`/settings?tab=${item.hash}`}
                    className={cn(
                      'relative block rounded-md px-2.5 py-1.5 text-[13px] transition-colors',
                      active
                        ? 'text-[var(--accent)] font-medium bg-[var(--accent-soft)]'
                        : 'text-[var(--text-muted)] hover:text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]'
                    )}
                  >
                    {active && <span className="absolute -left-[13.5px] top-1/2 -translate-y-1/2 h-4 w-[2px] rounded-full bg-[var(--accent)]" />}
                    {item.label}
                  </NavLink>
                )
              })}
            </div>
          )}
        </div>
      </nav>

      {/* Footer */}
      <div className="shrink-0 border-t border-[var(--border)] px-2 py-1.5 flex items-center gap-1">
        <button
          onClick={toggleTheme}
          className={cn(
            'flex items-center justify-center rounded-md p-2 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-secondary)]',
          )}
          title={theme === 'light' ? '切换到深色' : theme === 'dark' ? '切换到浅色' : '跟随系统'}
        >
          {theme === 'light' ? <Moon className="h-4 w-4" /> : theme === 'system' ? <Monitor className="h-4 w-4" /> : <Sun className="h-4 w-4" />}
        </button>
        {!collapsed && (
          <span className="flex-1 text-[12px] text-[var(--text-muted)]">
            {theme === 'light' ? '浅色' : theme === 'dark' ? '深色' : '系统'}
          </span>
        )}
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="flex items-center justify-center rounded-md p-2 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-secondary)]"
          title={collapsed ? '展开侧栏' : '收起侧栏'}
        >
          {collapsed ? <PanelLeft className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
        </button>
      </div>
    </aside>
  )
}

/* ------------------------------------------------------------------ */
/*  Shell                                                              */
/* ------------------------------------------------------------------ */

function Shell({
  theme,
  setTheme,
  toggleTheme,
}: {
  theme: string
  setTheme: (t: string) => void
  toggleTheme: () => void
}) {
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar-collapsed') === 'true')
  const [portNotice, setPortNotice] = useState<{ visible: boolean; text: string }>({
    visible: false,
    text: '',
  })
  const [backendNotice, setBackendNotice] = useState<{ visible: boolean; text: string; reason: 'manual_stop' | 'manual_restart' | 'auto' }>({
    visible: false,
    text: '后端连接中断，正在自动恢复...',
    reason: 'auto',
  })

  useEffect(() => {
    localStorage.setItem('sidebar-collapsed', String(collapsed))
  }, [collapsed])

  useEffect(() => {
    const applyPortConflict = (detail: { requestedPort?: number; actualPort?: number; message?: string } = {}) => {
      const requestedPort = Number(detail.requestedPort || 8000)
      const actualPort = Number(detail.actualPort || requestedPort)
      const message = detail.message || `${requestedPort} 端口已被别的服务占用，桌面端已自动切换到 ${actualPort}。`
      if (!message) return
      setPortNotice({ visible: true, text: message })
    }

    const existingPortConflict = (window as any).__ACCOUNT_MANAGER_PORT_CONFLICT__
    if (existingPortConflict) {
      applyPortConflict(existingPortConflict)
    }

    const onPortConflict = (event: Event) => {
      applyPortConflict((event as CustomEvent<{ requestedPort?: number; actualPort?: number; message?: string }>).detail || {})
    }
    const onUnavailable = (event: Event) => {
      const detail = (event as CustomEvent<{ path?: string; reason?: string; message?: string }>).detail || {}
      const path = detail.path ? `（${detail.path}）` : ''
      if (detail.reason === 'manual_stop') {
        setBackendNotice({
          visible: true,
          text: detail.message || '后端已关闭并完成清理；桌面界面保持打开，可在设置中重新启动后端。',
          reason: 'manual_stop',
        })
        return
      }
      if (detail.reason === 'manual_restart') {
        setBackendNotice({
          visible: true,
          text: '后端正在手动重启，桌面界面保持打开；恢复前账号动作会失败。',
          reason: 'manual_restart',
        })
        return
      }
      setBackendNotice({
        visible: true,
        text: `后端连接中断${path}，正在自动恢复；恢复前账号动作会失败。`,
        reason: 'auto',
      })
    }
    const onRestored = () => {
      setBackendNotice(current => current.visible
        ? { visible: false, text: current.text, reason: current.reason }
        : current)
    }
    window.addEventListener('runtime-port-conflict', onPortConflict as EventListener)
    window.addEventListener('backend-unavailable', onUnavailable as EventListener)
    window.addEventListener('backend-restored', onRestored)
    return () => {
      window.removeEventListener('runtime-port-conflict', onPortConflict as EventListener)
      window.removeEventListener('backend-unavailable', onUnavailable as EventListener)
      window.removeEventListener('backend-restored', onRestored)
    }
  }, [])

  const backendNoticeTitle = backendNotice.reason === 'manual_stop'
    ? '后端已关闭'
    : backendNotice.reason === 'manual_restart'
      ? '后端正在重启'
      : '后端连接异常'

  const backendNoticeActionLabel = backendNotice.reason === 'manual_stop'
    ? '前往设置重启后端'
    : '打开设置'

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--bg-base)]">
      <Sidebar theme={theme} toggleTheme={toggleTheme} collapsed={collapsed} setCollapsed={setCollapsed} />
      <main className="flex-1 overflow-y-auto">
        <div className="mx-auto max-w-6xl px-6 py-6 lg:px-8">
          {portNotice.visible && (
            <div className="mb-4 flex items-center gap-3 rounded-xl border border-sky-500/30 bg-sky-500/10 px-4 py-3 text-sm text-sky-100 shadow-sm">
              <span className="inline-flex h-2.5 w-2.5 shrink-0 rounded-full bg-sky-400" />
              <span>{portNotice.text}</span>
            </div>
          )}
          {backendNotice.visible && (
            <div className="mb-5 rounded-2xl border-2 border-amber-400/40 bg-gradient-to-r from-amber-500/18 to-orange-500/14 px-5 py-4 text-amber-50 shadow-[0_12px_40px_rgba(245,158,11,0.16)]">
              <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
                <div className="flex items-start gap-3">
                  <div className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-400/18 ring-1 ring-amber-300/30">
                    {backendNotice.reason === 'manual_stop' ? (
                      <Wrench className="h-5 w-5 text-amber-200" />
                    ) : (
                      <AlertTriangle className="h-5 w-5 text-amber-200" />
                    )}
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="inline-flex h-2.5 w-2.5 shrink-0 rounded-full bg-amber-300 animate-pulse" />
                      <p className="text-sm font-semibold tracking-wide text-amber-50">{backendNoticeTitle}</p>
                    </div>
                    <p className="mt-1 text-sm leading-6 text-amber-50/95">{backendNotice.text}</p>
                    <p className="mt-2 text-xs text-amber-100/80">
                      {backendNotice.reason === 'manual_stop'
                        ? '当前桌面界面仍可继续操作；需要恢复账号功能时，请到设置页重新启动后端。'
                        : '后端恢复前，账号切换、注册、检测等动作会失败。'}
                    </p>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <button
                    type="button"
                    onClick={() => navigate('/settings')}
                    className="rounded-xl border border-amber-200/25 bg-amber-50/10 px-4 py-2 text-sm font-medium text-amber-50 transition-colors hover:bg-amber-50/16"
                  >
                    {backendNoticeActionLabel}
                  </button>
                </div>
              </div>
            </div>
          )}
          <UpdateBanner />
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/accounts" element={<Accounts />} />
            <Route path="/accounts/:platform" element={<Accounts />} />
            <Route path="/register" element={<Register />} />
            <Route path="/history" element={<TaskHistory />} />
            <Route path="/proxies" element={<Proxies />} />
            <Route path="/settings" element={<SettingsPage theme={theme} setTheme={setTheme} />} />
          </Routes>
        </div>
      </main>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  Login                                                              */
/* ------------------------------------------------------------------ */

function LoginScreen({ onLogin }: { onLogin: (token: string) => void }) {
  const [pw, setPw] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await fetch(API + '/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ password: pw }),
      })
      const data = await res.json()
      if (data.ok) {
        setAuthToken(data.token || '')
        onLogin(data.token || '')
      } else {
        setError(data.error || '密码错误')
      }
    } catch {
      setError('请求失败')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="flex h-screen items-center justify-center bg-[var(--bg-base)]">
      <form onSubmit={submit} className="w-80 space-y-4 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent)] text-sm font-bold text-white">A</div>
          <h1 className="text-base font-semibold text-[var(--text-primary)]">Any Auto Register</h1>
        </div>
        <p className="text-sm text-[var(--text-muted)]">请输入访问密码</p>
        <input
          type="password"
          value={pw}
          onChange={(e) => setPw(e.target.value)}
          placeholder="密码"
          autoFocus
          className="control-surface w-full"
        />
        {error && <p className="text-xs text-red-500">{error}</p>}
        <button
          type="submit"
          disabled={loading || !pw}
          className="w-full rounded-lg bg-[var(--accent)] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[var(--accent-hover)] disabled:opacity-50"
        >
          {loading ? '验证中...' : '登 录'}
        </button>
      </form>
    </div>
  )
}

/* ------------------------------------------------------------------ */
/*  App root                                                           */
/* ------------------------------------------------------------------ */

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'dark')
  const [authState, setAuthState] = useState<'loading' | 'open' | 'locked' | 'authed'>('loading')

  useEffect(() => {
    const applyTheme = () => {
      let effective = theme
      if (theme === 'system') {
        effective = window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
      }
      document.documentElement.classList.toggle('light', effective === 'light')
    }
    applyTheme()
    localStorage.setItem('theme', theme)
    const mq = window.matchMedia('(prefers-color-scheme: light)')
    const handler = () => { if (theme === 'system') applyTheme() }
    mq.addEventListener('change', handler)
    return () => mq.removeEventListener('change', handler)
  }, [theme])

  useEffect(() => {
    fetch(API + '/auth/check')
      .then((r) => r.json())
      .then((data) => {
        if (!data.required) setAuthState('open')
        else if (getAuthToken()) setAuthState('authed')
        else setAuthState('locked')
      })
      .catch(() => setAuthState('open'))
  }, [])

  const toggleTheme = () =>
    setTheme((c) => (c === 'dark' ? 'light' : c === 'light' ? 'system' : 'dark'))

  if (authState === 'loading') {
    return <div className="flex h-screen items-center justify-center bg-[var(--bg-base)] text-[var(--text-muted)] text-sm">加载中...</div>
  }
  if (authState === 'locked') {
    return <LoginScreen onLogin={() => setAuthState('authed')} />
  }

  return (
    <BrowserRouter>
      <Shell theme={theme} setTheme={setTheme} toggleTheme={toggleTheme} />
    </BrowserRouter>
  )
}
