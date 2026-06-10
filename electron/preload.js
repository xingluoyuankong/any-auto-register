const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('desktopRuntime', {
  isDesktop: true,
  getRuntimeInfo: () => ipcRenderer.invoke('desktop:get-runtime-info'),
  openFrontend: () => ipcRenderer.invoke('desktop:open-frontend'),
  restartFrontend: () => ipcRenderer.invoke('desktop:restart-frontend'),
  restartBackend: () => ipcRenderer.invoke('desktop:restart-backend'),
  restartRuntime: () => ipcRenderer.invoke('desktop:restart-runtime'),
  stopBackend: () => ipcRenderer.invoke('desktop:stop-backend'),
})
