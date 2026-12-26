const { app, BrowserWindow, ipcMain, dialog } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const readline = require('readline');

let win = null;
let py = null;
let rl = null;

function resolvePython(fs) {
  // Explicit override wins.
  if (process.env.MOUSE_REC_PYTHON) return process.env.MOUSE_REC_PYTHON;
  const candidates =
    process.platform === 'win32'
      ? [path.join(process.env.LOCALAPPDATA || '',
          'Programs', 'Python', 'Python313', 'python.exe'), 'python']
      : ['/usr/bin/python3', '/usr/local/bin/python3', 'python3', 'python'];
  for (const c of candidates) {
    if (c === 'python3' || c === 'python') {
      // bare command — take it as the last resort
      continue;
    }
    if (fs.existsSync(c)) return c;
  }
  return process.platform === 'win32' ? 'python' : 'python3';
}

function startPython() {
  const script = app.isPackaged
    ? path.join(process.resourcesPath, 'recorder.py')
    : path.join(__dirname, 'recorder.py');
  const fs = require('fs');
  const chosen = resolvePython(fs);
  py = spawn(chosen, ['-u', script], { windowsHide: true });

  py.stderr.on('data', (d) => {
    console.error('[py:err]', d.toString().trim());
  });
  py.on('exit', (code) => {
    console.log('Python exited with', code);
    if (win && !win.isDestroyed()) win.webContents.send('py-status', 'exited');
    py = null;
    setTimeout(() => { if (win && !win.isDestroyed()) startPython(); }, 1000);
  });

  // Line-delimited JSON from Python -> renderer
  rl = readline.createInterface({ input: py.stdout });
  rl.on('line', (line) => {
    try {
      const msg = JSON.parse(line);
      if (win && !win.isDestroyed()) win.webContents.send('py-event', msg);
    } catch { /* ignore */ }
  });
}

function send(cmd) {
  if (!py) return false;
  py.stdin.write(JSON.stringify(cmd) + '\n');
  return true;
}

function createWindow() {
  win = new BrowserWindow({
    width: 480,
    height: 640,
    resizable: true,
    autoHideMenuBar: true,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      preload: path.join(__dirname, 'preload.js'),
    },
  });
  win.loadFile('index.html');
}

app.whenReady().then(() => {
  startPython();
  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', () => {
  if (py) { send({ cmd: 'quit' }); py.kill(); py = null; }
  app.quit();
});

// ---- IPC from renderer ----
ipcMain.handle('py-send', (_e, cmd) => send(cmd));

ipcMain.handle('save-dialog', async () => {
  const r = await dialog.showSaveDialog(win, {
    title: 'Save recording',
    defaultPath: 'recording.json',
    filters: [{ name: 'JSON', extensions: ['json'] }],
  });
  return r.canceled ? null : r.filePath;
});

ipcMain.handle('open-dialog', async () => {
  const r = await dialog.showOpenDialog(win, {
    title: 'Load recording',
    filters: [{ name: 'JSON', extensions: ['json'] }],
    properties: ['openFile'],
  });
  return r.canceled ? null : r.filePaths[0];
});
