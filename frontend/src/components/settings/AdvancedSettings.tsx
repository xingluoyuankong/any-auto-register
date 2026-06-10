import { useEffect, useState } from 'react'
import { apiFetch } from '@/lib/utils'
import { cn } from '@/lib/utils'
import { Button } from '@/components/ui/button'
import { RefreshCw, CheckCircle, XCircle, ExternalLink, Power, MonitorCog, Link2 } from 'lucide-react'
import { getPlatforms, invalidatePlatformsCache } from '@/lib/app-data'
import type { ChoiceOption } from '@/lib/config-options'
import { Save } from 'lucide-react'

type DesktopRuntimeBridge = {
  isDesktop?: boolean
  getRuntimeInfo?: () => Promise<{
    ok?: boolean
    frontendUrl?: string
    frontendLoopbackUrl?: string
    requestedPort?: number
    actualPort?: number
    portConflict?: boolean
    portConflictMessage?: string
  }>
  openFrontend?: () => Promise<{ ok?: boolean; message?: string; url?: string }>
  restartFrontend?: () => Promise<{ ok?: boolean; message?: string }>
  restartBackend?: () => Promise<{ ok?: boolean; message?: string }>
  restartRuntime?: () => Promise<{ ok?: boolean; message?: string }>
  stopBackend?: () => Promise<{ ok?: boolean; message?: string }>
}

function getDesktopRuntime(): DesktopRuntimeBridge | null {
  if (typeof window === 'undefined') return null
  return (window as Window & { desktopRuntime?: DesktopRuntimeBridge }).desktopRuntime || null
}

function DesktopRuntimePanel() {
  const runtime = getDesktopRuntime()
  const desktopAvailable = Boolean(runtime?.isDesktop)
  const [runtimeInfo, setRuntimeInfo] = useState<{
    frontendUrl?: string
    frontendLoopbackUrl?: string
    requestedPort?: number
    actualPort?: number
    portConflict?: boolean
    portConflictMessage?: string
  } | null>(null)
  const [openingFrontend, setOpeningFrontend] = useState(false)
  const [restartingRuntime, setRestartingRuntime] = useState(false)
  const [restartingFrontend, setRestartingFrontend] = useState(false)
  const [restartingBackend, setRestartingBackend] = useState(false)
  const [stoppingBackend, setStoppingBackend] = useState(false)
  const [message, setMessage] = useState(
    desktopAvailable
      ? '当前为桌面版环境，可直接重载前端界面或重启本地后端。'
      : '当前不是桌面版环境；前端可刷新当前页面，后端重启按钮不可用。'
  )
  const [messageIsError, setMessageIsError] = useState(false)

  useEffect(() => {
    let cancelled = false
    if (!runtime?.getRuntimeInfo) return
    runtime.getRuntimeInfo()
      .then((result) => {
        if (cancelled || !result?.ok) return
        setRuntimeInfo({
          frontendUrl: result.frontendUrl,
          frontendLoopbackUrl: result.frontendLoopbackUrl,
          requestedPort: result.requestedPort,
          actualPort: result.actualPort,
          portConflict: result.portConflict,
          portConflictMessage: result.portConflictMessage,
        })
      })
      .catch(() => {})
    return () => {
      cancelled = true
    }
  }, [runtime])

  const handleOpenFrontend = async () => {
    setMessageIsError(false)
    setOpeningFrontend(true)
    try {
      if (runtime?.openFrontend) {
        const result = await runtime.openFrontend()
        if (result?.ok === false) {
          throw new Error(result.message || '打开前端控制界面失败')
        }
        setMessage(result?.message || `已打开前端控制界面：${runtimeInfo?.frontendUrl || window.location.origin}`)
      } else {
        const url = runtimeInfo?.frontendUrl || window.location.origin
        window.open(url, '_blank', 'noopener,noreferrer')
        setMessage(`已打开前端控制界面：${url}`)
      }
    } catch (error: any) {
      setMessageIsError(true)
      setMessage(error?.message || '打开前端控制界面失败')
    } finally {
      setOpeningFrontend(false)
    }
  }

  const handleRestartRuntime = async () => {
    if (!runtime?.restartRuntime) {
      setMessageIsError(true)
      setMessage('当前环境不支持整程序重启，请在 Electron 桌面版中使用。')
      return
    }
    setMessageIsError(false)
    setRestartingRuntime(true)
    try {
      const result = await runtime.restartRuntime()
      if (result?.ok === false) {
        throw new Error(result.message || '程序重启失败')
      }
      setMessage(result?.message || '已发送程序重启指令；前端控制界面和桌面 UI 将一起恢复。')
      window.setTimeout(() => setRestartingRuntime(false), 1800)
    } catch (error: any) {
      setMessageIsError(true)
      setMessage(error?.message || '程序重启失败')
      setRestartingRuntime(false)
    }
  }

  const handleRestartFrontend = async () => {
    setMessageIsError(false)
    setRestartingFrontend(true)
    try {
      if (runtime?.restartFrontend) {
        const result = await runtime.restartFrontend()
        if (result?.ok === false) {
          throw new Error(result.message || '桌面前端重启失败')
        }
        setMessage(result?.message || '已发送前端重载指令。')
        window.setTimeout(() => setRestartingFrontend(false), 1200)
        return
      }
      setMessage('当前环境不支持 Electron 桌面重载，正在刷新当前页面。')
      window.location.reload()
    } catch (error: any) {
      setMessageIsError(true)
      setMessage(error?.message || '桌面前端重启失败')
      setRestartingFrontend(false)
    }
  }

  const handleRestartBackend = async () => {
    if (!runtime?.restartBackend) {
      setMessageIsError(true)
      setMessage('当前环境不支持桌面后端重启，请在 Electron 桌面版中使用。')
      return
    }
    setMessageIsError(false)
    setRestartingBackend(true)
    try {
      const result = await runtime.restartBackend()
      if (result?.ok === false) {
        throw new Error(result.message || '桌面后端重启失败')
      }
      setMessage(result?.message || '已发送后端重启指令；桌面界面会保持打开，恢复后自动重新连接。')
      window.setTimeout(() => setRestartingBackend(false), 1500)
    } catch (error: any) {
      setMessageIsError(true)
      setMessage(error?.message || '桌面后端重启失败')
      setRestartingBackend(false)
    }
  }

  const handleStopBackend = async () => {
    if (!runtime?.stopBackend) {
      setMessageIsError(true)
      setMessage('当前环境不支持桌面后端关闭/清理，请在 Electron 桌面版中使用。')
      return
    }
    setMessageIsError(false)
    setStoppingBackend(true)
    try {
      const result = await runtime.stopBackend()
      if (result?.ok === false) {
        throw new Error(result.message || '桌面后端关闭/清理失败')
      }
      setMessage(result?.message || '后端已关闭并清理完成；桌面界面保持打开。')
      window.setTimeout(() => setStoppingBackend(false), 1200)
    } catch (error: any) {
      setMessageIsError(true)
      setMessage(error?.message || '桌面后端关闭/清理失败')
      setStoppingBackend(false)
    }
  }

  return (
    <section>
      <h2 className="text-base font-semibold text-[var(--text-primary)]">桌面运行控制</h2>
      <p className="mt-1 text-sm text-[var(--text-muted)]">
        统一控制桌面 UI、本地后端和浏览器前端控制界面。启动或重启后，会同时恢复桌面端与前端控制页。
      </p>
      <div className="mt-4 grid gap-3 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
                <Link2 className="h-4 w-4 text-[var(--accent)]" />
                前端控制界面
              </div>
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                浏览器控制页和桌面 UI 共用同一个本地服务地址。
              </p>
            </div>
            <Button variant="outline" size="sm" onClick={handleOpenFrontend} disabled={openingFrontend}>
              <ExternalLink className="mr-1.5 h-3.5 w-3.5" />
              {openingFrontend ? '打开中...' : '打开前端'}
            </Button>
          </div>
          <div className="mt-3 rounded-lg border border-[var(--border)] bg-[var(--bg-pane)]/65 px-3 py-2">
            <div className="text-[11px] tracking-[0.16em] text-[var(--text-muted)]">FRONTEND URL</div>
            <div className="mt-1 break-all font-mono text-sm text-[var(--text-primary)]">
              {runtimeInfo?.frontendUrl || window.location.origin}
            </div>
            {runtimeInfo?.frontendLoopbackUrl && runtimeInfo.frontendLoopbackUrl !== runtimeInfo.frontendUrl && (
              <div className="mt-1 break-all font-mono text-xs text-[var(--text-muted)]">
                {runtimeInfo.frontendLoopbackUrl}
              </div>
            )}
          </div>
          {runtimeInfo?.portConflict && (
            <div className="mt-3 rounded-lg border border-amber-500/20 bg-amber-500/8 px-3 py-2 text-xs text-amber-100">
              {runtimeInfo.portConflictMessage || `请求端口 ${runtimeInfo.requestedPort} 已占用，当前已切换到 ${runtimeInfo.actualPort}。`}
            </div>
          )}
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-4">
          <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
            <MonitorCog className="h-4 w-4 text-[var(--accent)]" />
            联动启动
          </div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            一次操作同时恢复本地后端、桌面 UI 和浏览器前端控制界面。
          </p>
          <Button
            variant="outline"
            size="sm"
            onClick={handleRestartRuntime}
            disabled={!desktopAvailable || restartingRuntime || restartingBackend || stoppingBackend}
            className="mt-4 w-full justify-center border-[var(--accent-edge)] bg-[var(--accent-soft)] text-[var(--text-primary)] hover:bg-[var(--accent-soft)]/80"
          >
            <Power className="mr-1.5 h-3.5 w-3.5" />
            {restartingRuntime ? '正在重启程序...' : '重启程序'}
          </Button>
        </div>
      </div>
      <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] divide-y divide-[var(--border)]/50">
        <div className="flex flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
              重启前端
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              立即重载当前桌面界面，不影响本地账号数据与后端进程。
            </p>
          </div>
          <Button variant="outline" size="sm" onClick={handleRestartFrontend} disabled={restartingFrontend}>
            <RefreshCw className={cn('mr-1.5 h-3.5 w-3.5', restartingFrontend && 'animate-spin')} />
            {restartingFrontend ? '正在重载...' : '重启前端'}
          </Button>
        </div>
        <div className="flex flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
              重启后端
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              主动重启本地后端；桌面界面保持打开，恢复成功后自动重新连接。
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={handleRestartBackend}
            disabled={!desktopAvailable || restartingBackend || stoppingBackend}
          >
            <RefreshCw className={cn('mr-1.5 h-3.5 w-3.5', restartingBackend && 'animate-spin')} />
            {restartingBackend ? '正在重启...' : '重启后端'}
          </Button>
        </div>
        <div className="flex flex-col gap-3 px-4 py-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-medium text-[var(--text-primary)]">
              关闭并清理后端
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              关闭当前本地后端进程并清理残留端口占用；桌面界面保持打开，后续可手动重新启动。
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={handleStopBackend}
            disabled={!desktopAvailable || restartingBackend || stoppingBackend}
            className="border-amber-500/30 text-amber-200 hover:bg-amber-500/10 hover:text-amber-100"
          >
            <RefreshCw className={cn('mr-1.5 h-3.5 w-3.5', stoppingBackend && 'animate-spin')} />
            {stoppingBackend ? '正在清理...' : '关闭/清理后端'}
          </Button>
        </div>
      </div>
      <div className={cn('mt-3 text-xs', messageIsError ? 'text-red-300' : 'text-[var(--text-muted)]')}>
        {message}
      </div>
    </section>
  )
}

function SolverPanel() {
  const [solverRunning, setSolverRunning] = useState<boolean | null>(null)

  const checkSolver = async () => {
    try {
      const d = await apiFetch('/solver/status')
      setSolverRunning(d.running)
    } catch {
      setSolverRunning(false)
    }
  }

  const restartSolver = async () => {
    await apiFetch('/solver/restart', { method: 'POST' })
    setSolverRunning(null)
    setTimeout(checkSolver, 4000)
  }

  useEffect(() => {
    checkSolver()
  }, [])

  const solverLabel = solverRunning === null ? '检测中' : solverRunning ? '运行中' : '未运行'

  return (
    <section>
      <h2 className="text-base font-semibold text-[var(--text-primary)]">Turnstile 求解器</h2>
      <p className="mt-1 text-sm text-[var(--text-muted)]">本地 Turnstile 验证码求解服务状态。</p>
      <div className="mt-4 flex items-center gap-4">
        <div className="flex items-center gap-2">
          {solverRunning === null ? (
            <RefreshCw className="h-4 w-4 animate-spin text-[var(--text-muted)]" />
          ) : solverRunning ? (
            <CheckCircle className="h-4 w-4 text-emerald-400" />
          ) : (
            <XCircle className="h-4 w-4 text-red-400" />
          )}
          <span
            className={cn(
              'text-sm font-medium',
              solverRunning ? 'text-emerald-400' : 'text-[var(--text-secondary)]'
            )}
          >
            {solverLabel}
          </span>
        </div>
        <Button variant="outline" size="sm" onClick={restartSolver}>
          <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
          重启 Solver
        </Button>
      </div>
    </section>
  )
}

function PlatformCapsPanel() {
  const [platforms, setPlatforms] = useState<any[]>([])
  const [drafts, setDrafts] = useState<Record<string, any>>({})
  const [saving, setSaving] = useState<Record<string, boolean>>({})
  const [saved, setSaved] = useState<Record<string, boolean>>({})

  useEffect(() => {
    getPlatforms().then((list: any[]) => {
      setPlatforms(list)
      const init: Record<string, any> = {}
      list.forEach((p) => {
        init[p.name] = {
          supported_executors: [...p.supported_executors],
          supported_identity_modes: [...p.supported_identity_modes],
          supported_oauth_providers: [...p.supported_oauth_providers],
        }
      })
      setDrafts(init)
    })
  }, [])

  const toggle = (name: string, field: string, value: string) => {
    setDrafts((d) => {
      const arr: string[] = [...(d[name]?.[field] || [])]
      const idx = arr.indexOf(value)
      if (idx >= 0) arr.splice(idx, 1)
      else arr.push(value)
      return { ...d, [name]: { ...d[name], [field]: arr } }
    })
  }

  const save = async (name: string) => {
    setSaving((s) => ({ ...s, [name]: true }))
    try {
      await apiFetch(`/platforms/${name}/capabilities`, {
        method: 'PUT',
        body: JSON.stringify(drafts[name]),
      })
      invalidatePlatformsCache()
      setSaved((s) => ({ ...s, [name]: true }))
      setTimeout(() => setSaved((s) => ({ ...s, [name]: false })), 2000)
    } finally {
      setSaving((s) => ({ ...s, [name]: false }))
    }
  }

  const reset = async (name: string) => {
    await apiFetch(`/platforms/${name}/capabilities`, { method: 'DELETE' })
    invalidatePlatformsCache()
    const list = await getPlatforms({ force: true })
    const p = list.find((x: any) => x.name === name)
    if (p)
      setDrafts((d) => ({
        ...d,
        [name]: {
          supported_executors: [...p.supported_executors],
          supported_identity_modes: [...p.supported_identity_modes],
          supported_oauth_providers: [...p.supported_oauth_providers],
        },
      }))
  }

  return (
    <section>
      <h2 className="text-base font-semibold text-[var(--text-primary)]">平台能力</h2>
      <p className="mt-1 text-sm text-[var(--text-muted)]">
        自定义各平台支持的执行方式、注册身份和第三方入口。
      </p>
      <div className="mt-4 space-y-4">
        {platforms.map((p) => {
          const draft = drafts[p.name] || {}
          const executors: string[] = draft.supported_executors || []
          const modes: string[] = draft.supported_identity_modes || []
          const oauths: string[] = draft.supported_oauth_providers || []
          const executorOptions: ChoiceOption[] = p.supported_executor_options || []
          const identityOptions: ChoiceOption[] = p.supported_identity_mode_options || []
          const oauthOptions: ChoiceOption[] = p.supported_oauth_provider_options || []
          return (
            <div
              key={p.name}
              className="rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-5"
            >
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    {p.display_name}
                  </h3>
                  <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                    {p.name} v{p.version}
                  </p>
                </div>
                <button onClick={() => reset(p.name)} className="table-action-btn">
                  恢复默认
                </button>
              </div>
              <div className="space-y-3">
                <div>
                  <p className="mb-2 text-xs text-[var(--text-muted)]">执行方式</p>
                  <div className="flex flex-wrap gap-4">
                    {executorOptions.map((option) => (
                      <label
                        key={option.value}
                        className="flex cursor-pointer items-center gap-1.5 text-xs text-[var(--text-secondary)]"
                      >
                        <input
                          type="checkbox"
                          checked={executors.includes(option.value)}
                          onChange={() => toggle(p.name, 'supported_executors', option.value)}
                          className="checkbox-accent"
                        />
                        {option.label}
                      </label>
                    ))}
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-xs text-[var(--text-muted)]">注册身份</p>
                  <div className="flex gap-4">
                    {identityOptions.map((option) => (
                      <label
                        key={option.value}
                        className="flex cursor-pointer items-center gap-1.5 text-xs text-[var(--text-secondary)]"
                      >
                        <input
                          type="checkbox"
                          checked={modes.includes(option.value)}
                          onChange={() => toggle(p.name, 'supported_identity_modes', option.value)}
                          className="checkbox-accent"
                        />
                        {option.label}
                      </label>
                    ))}
                  </div>
                </div>
                <div>
                  <p className="mb-2 text-xs text-[var(--text-muted)]">第三方入口</p>
                  <div className="flex flex-wrap gap-4">
                    {oauthOptions.map((option) => (
                      <label
                        key={option.value}
                        className="flex cursor-pointer items-center gap-1.5 text-xs text-[var(--text-secondary)]"
                      >
                        <input
                          type="checkbox"
                          checked={oauths.includes(option.value)}
                          onChange={() =>
                            toggle(p.name, 'supported_oauth_providers', option.value)
                          }
                          className="checkbox-accent"
                        />
                        {option.label}
                      </label>
                    ))}
                  </div>
                </div>
              </div>
              <div className="mt-4">
                <Button size="sm" onClick={() => save(p.name)} disabled={saving[p.name]}>
                  <Save className="mr-1 h-3.5 w-3.5" />
                  {saved[p.name] ? '已保存 ✓' : saving[p.name] ? '保存中...' : '保存'}
                </Button>
              </div>
            </div>
          )
        })}
      </div>
    </section>
  )
}

export default function AdvancedSettings() {
  return (
    <div className="space-y-8">
      <DesktopRuntimePanel />
      <div className="border-t border-[var(--border)]" />
      <SolverPanel />
      <div className="border-t border-[var(--border)]" />
      <PlatformCapsPanel />
    </div>
  )
}
