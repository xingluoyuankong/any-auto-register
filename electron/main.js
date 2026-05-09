const { app, BrowserWindow, dialog, shell } = require('electron')
const { spawn, execSync } = require('child_process')
const path = require('path')
const http = require('http')
const { autoUpdater } = require('electron-updater')

const PORT = 8000
const isDev = !app.isPackaged

let backendProcess = null
let lastBackendError = ''
let mainWindow = null
let splashWindow = null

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

function startBackend() {
  const backend = getBackendCommand()
  console.log('[backend] 启动新的后端:', backend.command, backend.args.join(' '))

  lastBackendError = ''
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
  })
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
    },
  })

  mainWindow.loadURL(`http://localhost:${PORT}`)
  mainWindow.once('ready-to-show', () => {
    closeSplash()
    mainWindow.show()
  })
  mainWindow.on('closed', () => { mainWindow = null })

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
  createSplash()

  const backendAlreadyRunning = await checkBackendHealth()
  if (backendAlreadyRunning) {
    console.log('[backend] 检测到旧后端仍在运行，先清理再启动新的后端')
    killExistingBackendByPort()
    await new Promise((resolve) => setTimeout(resolve, 1000))
  }
  startBackend()

  try {
    await waitForBackend(180, updateSplashProgress)
  } catch (err) {
    closeSplash()
    dialog.showErrorBox('启动失败', err.message)
    app.quit()
    return
  }

  createWindow()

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

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('window-all-closed', () => {
  stopBackend()
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', () => {
  stopBackend()
})

app.on('will-quit', () => {
  stopBackend()
})
