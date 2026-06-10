import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export const API = import.meta.env.VITE_API_BASE || '/api'
export const API_BASE = API

export function getAuthToken(): string {
  return localStorage.getItem('_auth_token') || ''
}
export function setAuthToken(token: string) {
  if (token) localStorage.setItem('_auth_token', token)
  else localStorage.removeItem('_auth_token')
}

function authHeaders(): Record<string, string> {
  const token = getAuthToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

function notifyBackendStatus(type: 'backend-unavailable' | 'backend-restored', detail?: Record<string, unknown>) {
  if (typeof window === 'undefined') return
  window.dispatchEvent(new CustomEvent(type, { detail: detail || {} }))
}

function buildBackendUnavailableError(path: string) {
  return new Error(`后端连接失败：${path} 暂时不可用。桌面前端还在，但本地服务未响应；系统会自动尝试恢复，你也可以重启启动器。`)
}

async function safeReadErrorText(res: Response) {
  try {
    const text = await res.text()
    return text || `请求失败 (${res.status})`
  } catch {
    return `请求失败 (${res.status})`
  }
}

export async function apiFetch(path: string, opts?: RequestInit) {
  let res: Response
  try {
    res = await fetch(API + path, {
      ...opts,
      headers: { 'Content-Type': 'application/json', ...authHeaders(), ...(opts?.headers || {}) },
    })
  } catch {
    notifyBackendStatus('backend-unavailable', { path })
    throw buildBackendUnavailableError(path)
  }
  notifyBackendStatus('backend-restored', { path })
  if (res.status === 401 && !path.startsWith('/auth/')) {
    setAuthToken('')
    window.location.reload()
    throw new Error('Unauthorized')
  }
  if (!res.ok) throw new Error(await safeReadErrorText(res))
  return res.json()
}

export async function apiDownload(path: string, opts?: RequestInit) {
  let res: Response
  try {
    res = await fetch(API + path, {
      ...opts,
      headers: {
        ...(opts?.body ? { 'Content-Type': 'application/json' } : {}),
        ...authHeaders(),
        ...(opts?.headers || {}),
      },
    })
  } catch {
    notifyBackendStatus('backend-unavailable', { path })
    throw buildBackendUnavailableError(path)
  }
  notifyBackendStatus('backend-restored', { path })
  if (res.status === 401) {
    setAuthToken('')
    window.location.reload()
    throw new Error('Unauthorized')
  }
  if (!res.ok) throw new Error(await safeReadErrorText(res))
  const blob = await res.blob()
  const disposition = res.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename\*=UTF-8''([^;]+)|filename="?([^"]+)"?/)
  const filename = decodeURIComponent(match?.[1] || match?.[2] || 'download')
  return { blob, filename }
}

export function triggerBrowserDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
