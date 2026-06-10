const { app, BrowserWindow, dialog, shell, ipcMain } = require('electron')
const { spawn, execSync } = require('child_process')
const path = require('path')
const http = require('http')
let autoUpdater = null
function getAutoUpdater() {
  if (!autoUpdater) {
    autoUpdater = require('electron-updater').autoUpdater
  }
  return autoUpdater
}

const REQUESTED_PORT = Number(process.env.ACCOUNT_MANAGER_REQUESTED_PORT || 8000)
const PORT = Number(process.env.ACCOUNT_MANAGER_PORT || process.env.PORT || REQUESTED_PORT)
const PORT_CONFLICT_DETECTED = String(process.env.ACCOUNT_MANAGER_PORT_CONFLICT || '0') === '1' || PORT !== REQUESTED_PORT
const PORT_CONFLICT_MESSAGE = String(process.env.ACCOUNT_MANAGER_PORT_CONFLICT_MESSAGE || '').trim()
const isDev = !app.isPackaged
const BACKEND_MONITOR_INTERVAL_MS = Number(process.env.ACCOUNT_MANAGER_BACKEND_MONITOR_INTERVAL_MS || 5000)
const BACKEND_MONITOR_TIMEOUT_MS = Number(process.env.ACCOUNT_MANAGER_BACKEND_MONITOR_TIMEOUT_MS || 2500)
const BACKEND_MONITOR_FAILURE_LIMIT = Math.max(1, Number(process.env.ACCOUNT_MANAGER_BACKEND_MONITOR_FAILURE_LIMIT || 3))

let backendProcess = null
let lastBackendError = ''
let mainWindow = null
let splashWindow = null
let backendMonitor = null
let backendHealthCheckInFlight = false
let backendRestarting = false
let isAppQuitting = false
let backendConsecutiveFailures = 0
let backendUiRecoveryTimer = null
let showingBackendStatusPage = false
let rendererPortConflictNotified = false
let backendManuallyStopped = false
let frontendBrowserOpenedOnce = false

process.on('uncaughtException', (err) => {
  console.error('[main] 未捕获异常:', err && err.stack ? err.stack : err)
})

process.on('unhandledRejection', (reason) => {
  console.error('[main] 未处理 Promise 拒绝:', reason)
})

function getBackendCommand() {
  if (isDev) {
    const repoRoot = path.resolve(__dirname, '..')
    const pythonExe = process.platform === 'win32'
      ? path.join(repoRoot, '.venv', 'Scripts', 'python.exe')
      : path.join(repoRoot, '.venv', 'bin', 'python3')

    return {
      command: pythonExe,
      args: ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', String(PORT)],
      cwd: repoRoot,
    }
  }

  // 生产模式：PyInstaller 打包的可执行文件放在 resources/backend/
  const ext = process.platform === 'win32' ? '.exe' : ''
  return {
    command: path.join(process.resourcesPath, 'backend', 'backend', `backend${ext}`),
    args: [],
    cwd: path.join(process.resourcesPath, 'backend', 'backend'),
  }
}

function checkBackendHealth(timeout = 1500) {
  return new Promise((resolve) => {
    const req = http.get(`http://localhost:${PORT}/api/health`, (res) => {
      res.resume()
      resolve(res.statusCode < 500)
    })
    req.on('error', () => resolve(false))
    req.setTimeout(timeout, () => {
      req.destroy()
      resolve(false)
    })
  })
}

function notifyRenderer(eventName, detail = {}) {
  if (!mainWindow || mainWindow.isDestroyed()) return Promise.resolve()
  const payload = JSON.stringify(detail)
  return mainWindow.webContents.executeJavaScript(
    `window.dispatchEvent(new CustomEvent(${JSON.stringify(eventName)}, { detail: ${payload} }));`,
    true,
  ).catch(() => {})
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function clearBackendMonitor() {
  if (backendMonitor) {
    clearInterval(backendMonitor)
    backendMonitor = null
  }
}

function clearBackendUiRecoveryTimer() {
  if (backendUiRecoveryTimer) {
    clearInterval(backendUiRecoveryTimer)
    backendUiRecoveryTimer = null
  }
}

function getAppUrl() {
  return `http://localhost:${PORT}`
}

function getFrontendUrls() {
  return {
    localhost: `http://localhost:${PORT}`,
    loopback: `http://127.0.0.1:${PORT}`,
  }
}

function logFrontendRuntime(context = 'runtime') {
  const urls = getFrontendUrls()
  console.log(`[runtime] ${context} desktop-ui=electron frontend.localhost=${urls.localhost} frontend.loopback=${urls.loopback}`)
}

async function openFrontendInBrowser(reason = 'manual_open') {
  const url = getAppUrl()
  console.log(`[runtime] open-frontend reason=${reason} url=${url}`)
  await shell.openExternal(url)
  frontendBrowserOpenedOnce = true
  return { ok: true, message: `已打开前端控制界面：${url}`, url }
}

function getPortConflictDetail() {
  if (!PORT_CONFLICT_DETECTED) return null
  return {
    requestedPort: REQUESTED_PORT,
    actualPort: PORT,
    message: PORT_CONFLICT_MESSAGE || `${REQUESTED_PORT} 端口已被别的服务占用，桌面端已自动切换到 ${PORT}。`,
  }
}

function notifyRendererPortConflict() {
  const detail = getPortConflictDetail()
  if (!detail || !mainWindow || mainWindow.isDestroyed() || rendererPortConflictNotified) return
  const payload = JSON.stringify(detail)
  mainWindow.webContents.executeJavaScript(
    `window.__ACCOUNT_MANAGER_PORT_CONFLICT__ = ${payload}; window.dispatchEvent(new CustomEvent('runtime-port-conflict', { detail: ${payload} }));`,
    true,
  ).then(() => {
    rendererPortConflictNotified = true
  }).catch(() => {})
}

function buildBackendStatusPage(title, message, detail = '') {
  const html = `
    <html>
      <head>
        <meta charset="utf-8" />
        <title>${title}</title>
        <style>
          body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; background: #0f1724; color: #f3f7ff; display: flex; align-items: center; justify-content: center; min-height: 100vh; }
          .card { width: min(560px, calc(100vw - 48px)); border: 1px solid rgba(255,255,255,0.08); background: rgba(20, 28, 43, 0.96); border-radius: 18px; box-shadow: 0 24px 64px rgba(0,0,0,0.35); padding: 28px; }
          h1 { font-size: 20px; margin: 0 0 10px; }
          p { margin: 0 0 8px; color: #b5c0d4; line-height: 1.6; }
          .detail { margin-top: 12px; padding: 12px 14px; border-radius: 12px; background: rgba(245, 158, 11, 0.08); color: #f8d7a1; font-size: 13px; white-space: pre-wrap; word-break: break-word; }
          .actions { display: flex; gap: 12px; margin-top: 18px; }
          button, a { appearance: none; border: 0; border-radius: 10px; padding: 10px 14px; font-size: 14px; cursor: pointer; text-decoration: none; }
          button { background: #7fb2ff; color: #08111f; font-weight: 600; }
          a { background: rgba(255,255,255,0.08); color: #f3f7ff; }
          .tip { margin-top: 14px; font-size: 12px; color: #7f8ca3; }
        </style>
      </head>
      <body>
        <div class="card">
          <h1>${title}</h1>
          <p>${message}</p>
          <p>当前桌面窗口已打开，但本地后端尚未就绪；系统会继续自动恢复。</p>
          ${PORT_CONFLICT_DETECTED ? `<p>检测到 ${REQUESTED_PORT} 端口已被其他服务占用，当前已自动切换到 ${PORT}。</p>` : ''}
          ${detail ? `<div class="detail">${detail}</div>` : ''}
          <div class="actions">
            <button onclick="location.href='${getAppUrl()}'">立即重试</button>
            <a href="${getAppUrl()}" target="_self">重新连接后端</a>
          </div>
          <div class="tip">提示：如果该页面持续不消失，请重启启动器或检查 ${PORT} 端口是否被占用。</div>
        </div>
      </body>
    </html>`
  return `data:text/html;charset=utf-8,${encodeURIComponent(html)}`
}

function loadBackendStatusPage(title, message, detail = '') {
  if (!mainWindow || mainWindow.isDestroyed()) return
  showingBackendStatusPage = true
  mainWindow.loadURL(buildBackendStatusPage(title, message, detail)).catch(() => {})
}

function loadMainApp() {
  if (!mainWindow || mainWindow.isDestroyed()) return
  showingBackendStatusPage = false
  rendererPortConflictNotified = false
  mainWindow.loadURL(getAppUrl()).catch(() => {})
}

function scheduleBackendUiRecovery() {
  if (backendUiRecoveryTimer || !mainWindow || mainWindow.isDestroyed()) return
  backendUiRecoveryTimer = setInterval(async () => {
    const healthy = await checkBackendHealth(1000)
    if (!healthy) return
    clearBackendUiRecoveryTimer()
    loadMainApp()
  }, 1500)
}

function killExistingBackendByPort() {
  try {
    if (process.platform === 'win32') {
      const output = execSync(`netstat -ano | findstr :${PORT}`, { stdio: ['ignore', 'pipe', 'ignore'] }).toString()
      const pids = [...new Set(
        output
          .split(/\r?\n/)
          .map((line) => line.trim())
          .filter((line) => line && line.includes(`:${PORT}`) && (line.includes('LISTENING') || line.includes('ESTABLISHED') || line.includes('TIME_WAIT') || line.includes('FIN_WAIT')))
          .map((line) => line.split(/\s+/).pop())
          .filter((pid) => pid && pid !== '0')
      )]
      for (const pid of pids) {
        try {
          execSync(`taskkill /PID ${pid} /T /F`, { stdio: 'ignore' })
          console.log(`[backend] 已清理旧后端 PID=${pid}`)
        } catch (_) {}
      }
    }
  } catch (_) {}
}

function stopBackend() {
  clearBackendMonitor()
  clearBackendUiRecoveryTimer()
  if (backendProcess) {
    if (process.platform === 'win32') {
      try {
        execSync(`taskkill /pid ${backendProcess.pid} /T /F`, { stdio: 'ignore' })
      } catch (_) {
        try {
          backendProcess.kill()
        } catch (_) {}
      }
    } else {
      try {
        backendProcess.kill()
      } catch (_) {}
    }
  }
  killExistingBackendByPort()
  backendProcess = null
}

function stopBackendAndCleanup() {
  backendManuallyStopped = true
  stopBackend()
  lastBackendError = '后端已由桌面端手动关闭并清理'
  backendConsecutiveFailures = 0
}

function startBackend() {
  backendManuallyStopped = false
  const backend = getBackendCommand()
  console.log('[backend] 启动新的后端:', backend.command, backend.args.join(' '))

  lastBackendError = ''
  backendConsecutiveFailures = 0
  backendProcess = spawn(backend.command, backend.args, {
    cwd: backend.cwd,
    env: { ...process.env, PORT: String(PORT) },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  })

  backendProcess.stdout.on('data', (d) => console.log('[backend]', d.toString().trim()))
  backendProcess.stderr.on('data', (d) => {
    const msg = d.toString().trim()
    if (msg) {
      lastBackendError = msg
      console.error('[backend]', msg)
    }
  })
  backendProcess.on('error', (err) => {
    lastBackendError = err.message
    console.error('[backend] 启动失败:', err.message)
  })

  backendProcess.on('exit', (code) => {
    console.warn('[backend] 进程退出，code:', code)
    if (!lastBackendError) {
      lastBackendError = `后端进程退出，代码: ${code}`
    }
    if (backendManuallyStopped) {
      console.log('[backend] 当前为手动关闭状态，跳过自动恢复')
      return
    }
    if (!isAppQuitting && mainWindow && !backendRestarting) {
      restartBackendWithRecovery(`backend_exit_${code ?? 'unknown'}`)
    }
  })
}

async function restartBackendWithRecovery(reason = 'backend_unavailable') {
  if (backendRestarting || isAppQuitting) return
  backendRestarting = true
  backendConsecutiveFailures = 0
  backendManuallyStopped = false
  console.warn('[backend] 检测到后端失联，开始自动恢复:', reason)
  await notifyRenderer('backend-unavailable', { reason })
  try {
    stopBackend()
    await delay(1200)
    startBackend()
    await waitForBackend(45)
    startBackendMonitor()
    await notifyRenderer('backend-restored', { reason })
    if (mainWindow && !mainWindow.isDestroyed()) {
      clearBackendUiRecoveryTimer()
      if (showingBackendStatusPage) {
        loadMainApp()
      }
    }
    logFrontendRuntime(`backend-restored:${reason}`)
    console.log('[backend] 后端自动恢复成功')
  } catch (err) {
    const message = err && err.message ? err.message : String(err)
    lastBackendError = message
    console.error('[backend] 自动恢复失败:', message)
    await notifyRenderer('backend-unavailable', { reason, message })
  } finally {
    backendRestarting = false
  }
}

function startBackendMonitor() {
  clearBackendMonitor()
  backendMonitor = setInterval(async () => {
    if (backendRestarting || isAppQuitting || backendHealthCheckInFlight) return
    backendHealthCheckInFlight = true
    try {
      const healthy = await checkBackendHealth(BACKEND_MONITOR_TIMEOUT_MS)
      if (healthy) {
        backendConsecutiveFailures = 0
        return
      }
      backendConsecutiveFailures += 1
      console.warn('[backend] 健康检查失败:', backendConsecutiveFailures, '/', BACKEND_MONITOR_FAILURE_LIMIT)
      if (backendConsecutiveFailures >= BACKEND_MONITOR_FAILURE_LIMIT) {
        await restartBackendWithRecovery(`healthcheck_failed_${backendConsecutiveFailures}`)
      }
    } finally {
      backendHealthCheckInFlight = false
    }
  }, BACKEND_MONITOR_INTERVAL_MS)
}

function waitForBackend(retries = 180, onProgress = null) {
  const total = retries
  return new Promise((resolve, reject) => {
    let backendExited = false

    // Watch for backend process exit to fail fast
    if (backendProcess) {
      backendProcess.on('exit', () => {
        backendExited = true
      })
    }

    const attempt = (n) => {
      // If backend process already exited, don't keep retrying
      if (backendProcess && backendExited) {
        reject(new Error(lastBackendError || '后端进程已退出，请检查日志'))
        return
      }

      if (onProgress) {
        onProgress(total - n, total)
      }

      checkBackendHealth().then((ok) => {
        if (ok) resolve()
        else if (n > 0) setTimeout(() => attempt(n - 1), 1000)
        else reject(new Error(lastBackendError || '后端启动超时（180秒），请检查防火墙或端口占用'))
      })
    }
    attempt(retries)
  })
}

function setupIpcHandlers() {
  ipcMain.handle('desktop:get-runtime-info', async () => {
    const urls = getFrontendUrls()
    return {
      ok: true,
      isDesktop: true,
      frontendUrl: urls.localhost,
      frontendLoopbackUrl: urls.loopback,
      requestedPort: REQUESTED_PORT,
      actualPort: PORT,
      portConflict: PORT_CONFLICT_DETECTED,
      portConflictMessage: PORT_CONFLICT_MESSAGE || '',
      backendRestarting,
      backendManuallyStopped,
    }
  })

  ipcMain.handle('desktop:open-frontend', async () => {
    try {
      return await openFrontendInBrowser('ipc_open')
    } catch (err) {
      return { ok: false, message: err && err.message ? err.message : String(err) }
    }
  })

  ipcMain.handle('desktop:restart-frontend', async () => {
    if (!mainWindow || mainWindow.isDestroyed()) {
      return { ok: false, message: '主窗口不可用，无法重载桌面前端。' }
    }
    setTimeout(() => {
      if (!mainWindow || mainWindow.isDestroyed()) return
      if (showingBackendStatusPage) {
        loadMainApp()
      } else {
        mainWindow.webContents.reloadIgnoringCache()
      }
    }, 80)
    return { ok: true, message: '已发送前端重载指令。' }
  })

  ipcMain.handle('desktop:restart-backend', async () => {
    if (backendRestarting) {
      return { ok: false, message: '后端正在重启中，请稍候。' }
    }
    setTimeout(() => {
      restartBackendWithRecovery('manual_restart').catch((err) => {
        console.error('[backend] 手动重启失败:', err && err.message ? err.message : err)
      })
    }, 80)
    return { ok: true, message: '已发送后端重启指令；桌面界面会保持打开，恢复后自动重新连接。' }
  })

  ipcMain.handle('desktop:restart-runtime', async () => {
    if (backendRestarting) {
      return { ok: false, message: '程序正在重启中，请稍候。' }
    }
    setTimeout(() => {
      restartBackendWithRecovery('manual_runtime_restart').then(async () => {
        if (mainWindow && !mainWindow.isDestroyed()) {
          if (showingBackendStatusPage) loadMainApp()
          else mainWindow.webContents.reloadIgnoringCache()
        }
        try {
          await openFrontendInBrowser('runtime_restart')
        } catch (err) {
          console.error('[runtime] 打开前端控制界面失败:', err && err.message ? err.message : err)
        }
      }).catch((err) => {
        console.error('[runtime] 手动重启程序失败:', err && err.message ? err.message : err)
      })
    }, 80)
    return { ok: true, message: `已发送程序重启指令；桌面 UI 与前端控制界面将一起恢复，地址：${getAppUrl()}` }
  })

  ipcMain.handle('desktop:stop-backend', async () => {
    if (backendRestarting) {
      return { ok: false, message: '后端正在重启中，请稍候后再执行关闭/清理。' }
    }
    stopBackendAndCleanup()
    await notifyRenderer('backend-unavailable', {
      reason: 'manual_stop',
      message: '后端已关闭并完成端口清理；桌面界面保持打开，可随时重新启动后端。',
    })
    return { ok: true, message: '后端已关闭并清理完成；桌面界面保持打开。' }
  })
}

function createSplash() {
  splashWindow = new BrowserWindow({
    width: 360,
    height: 200,
    frame: false,
    transparent: true,
    resizable: false,
    alwaysOnTop: true,
    webPreferences: { contextIsolation: true },
  })

  const html = `
    <html>
    <head><meta charset="utf-8"><style>
      body { margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:rgba(17,23,35,0.95); color:#f3f7ff; display:flex; flex-direction:column; align-items:center; justify-content:center; height:100vh; -webkit-app-region:drag; border-radius:16px; }
      h1 { font-size:16px; font-weight:600; margin:0 0 8px; }
      p { font-size:12px; color:#6c7a92; margin:0 0 16px; }
      .bar { width:200px; height:4px; background:rgba(127,178,255,0.15); border-radius:2px; overflow:hidden; }
      .bar-inner { height:100%; background:linear-gradient(90deg,#7fb2ff,#8de3ff); border-radius:2px; transition:width 0.3s; }
    </style></head>
    <body>
      <h1>Account Manager</h1>
      <p id="msg">正在启动后端服务...</p>
      <div class="bar"><div class="bar-inner" id="progress" style="width:0%"></div></div>
    </body>
    </html>`

  splashWindow.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(html))
}

function updateSplashProgress(current, total) {
  if (!splashWindow || splashWindow.isDestroyed()) return
  const pct = Math.min(Math.round((current / total) * 100), 99)
  splashWindow.webContents.executeJavaScript(
    `document.getElementById('progress').style.width='${pct}%';` +
    `document.getElementById('msg').textContent='正在启动后端服务... (${current}s)';`
  ).catch(() => {})
}

function closeSplash() {
  if (splashWindow && !splashWindow.isDestroyed()) {
    splashWindow.close()
    splashWindow = null
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 800,
    title: 'Account Manager',
    show: false,
    webPreferences: {
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js'),
    },
  })

  loadMainApp()
  mainWindow.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    console.error('[main] 页面加载失败:', { errorCode, errorDescription, validatedURL })
    if (validatedURL && validatedURL.startsWith('data:text/html')) return
    loadBackendStatusPage('后端尚未就绪', '桌面界面已打开，但本地后端还没有成功启动。', `错误码: ${errorCode}\n错误信息: ${errorDescription}\n目标地址: ${validatedURL || getAppUrl()}`)
    scheduleBackendUiRecovery()
  })
  mainWindow.webContents.on('did-finish-load', () => {
    const currentUrl = mainWindow?.webContents.getURL() || ''
    if (currentUrl.startsWith(getAppUrl())) {
      showingBackendStatusPage = false
      clearBackendUiRecoveryTimer()
      notifyRendererPortConflict()
    }
  })
  mainWindow.webContents.on('render-process-gone', (_event, details) => {
    console.error('[main] 渲染进程退出:', details)
  })
  mainWindow.once('ready-to-show', () => {
    closeSplash()
    mainWindow.show()
  })
  mainWindow.on('unresponsive', () => {
    console.error('[main] 主窗口无响应')
  })
  mainWindow.on('closed', () => {
    clearBackendUiRecoveryTimer()
    mainWindow = null
  })

  // 外部链接在系统浏览器中打开
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith('http://') || url.startsWith('https://')) {
      shell.openExternal(url)
      return { action: 'deny' }
    }
    return { action: 'allow' }
  })
}

app.whenReady().then(async () => {
  setupIpcHandlers()
  createSplash()
  logFrontendRuntime('startup')

  const backendAlreadyRunning = await checkBackendHealth()
  if (backendAlreadyRunning) {
    console.log('[backend] 检测到本地后端已就绪，直接复用现有实例')
  } else {
    startBackend()
  }

  try {
    await waitForBackend(180, updateSplashProgress)
  } catch (err) {
    closeSplash()
    dialog.showErrorBox('启动失败', err.message)
    app.quit()
    return
  }

  createWindow()
  startBackendMonitor()
  logFrontendRuntime('ready')
  if (!frontendBrowserOpenedOnce) {
    openFrontendInBrowser('startup').catch((err) => {
      console.error('[runtime] 启动时打开前端控制界面失败:', err && err.message ? err.message : err)
    })
  }

  // ── 自动更新（仅 Windows，macOS 未签名不支持） ──
  if (process.platform === 'win32' && !isDev) {
    autoUpdater.autoDownload = false
    autoUpdater.autoInstallOnAppQuit = true

    autoUpdater.on('update-available', (info) => {
      dialog.showMessageBox(mainWindow, {
        type: 'info',
        title: '发现新版本',
        message: `新版本 v${info.version} 可用，是否下载？`,
        buttons: ['下载更新', '稍后'],
        defaultId: 0,
      }).then(({ response }) => {
        if (response === 0) {
          autoUpdater.downloadUpdate()
        }
      })
    })

    autoUpdater.on('update-downloaded', () => {
      dialog.showMessageBox(mainWindow, {
        type: 'info',
        title: '更新就绪',
        message: '新版本已下载完成，重启应用即可安装。',
        buttons: ['立即重启', '稍后'],
        defaultId: 0,
      }).then(({ response }) => {
        if (response === 0) {
          autoUpdater.quitAndInstall()
        }
      })
    })

    autoUpdater.on('error', (err) => {
      console.error('[updater] 检查更新失败:', err.message)
    })

    // 启动后 10 秒检查更新
    setTimeout(() => autoUpdater.checkForUpdates(), 10000)
  }

  app.on('activate', async () => {
    if (BrowserWindow.getAllWindows().length !== 0) return
    isAppQuitting = false
    const healthy = await checkBackendHealth()
    if (!healthy && !backendRestarting) {
      startBackend()
      try {
        await waitForBackend(45)
      } catch (err) {
        dialog.showErrorBox('后端恢复失败', err && err.message ? err.message : String(err))
        return
      }
    }
    createWindow()
    startBackendMonitor()
  })
})

app.on('window-all-closed', () => {
  isAppQuitting = process.platform !== 'darwin'
  stopBackend()
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', () => {
  isAppQuitting = true
  stopBackend()
})

app.on('will-quit', () => {
  isAppQuitting = true
  stopBackend()
})
