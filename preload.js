const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('api', {
  send: (cmd) => ipcRenderer.invoke('py-send', cmd),
  saveDialog: () => ipcRenderer.invoke('save-dialog'),
  openDialog: () => ipcRenderer.invoke('open-dialog'),
  onEvent: (cb) => {
    ipcRenderer.on('py-event', (_e, msg) => cb(msg));
    ipcRenderer.on('py-status', (_e, msg) => cb({ event: 'status', message: msg }));
  },
});
