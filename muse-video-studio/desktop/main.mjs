import {MAX_SLOTS,MAX_LOGIN_WINDOWS,isAccountId} from '../limits.mjs';
import { app, BrowserWindow, Menu, WebContentsView, ipcMain, dialog, session, clipboard, shell, safeStorage, net, screen } from 'electron';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { startStudioServer } from '../server.mjs';
import { MuseBrowser } from '../muse-browser.mjs';
import { MuseAccounts } from '../muse-accounts.mjs';
import {LocalApiClient} from './local-api.mjs';
import { EmbeddedMuseHost,EmbeddedMuseConnection } from './embedded-host.mjs';
import { loginRecorder } from './login-diagnostics.mjs';
import { FolderExports } from './folder-export.mjs';
import { AutomationServer } from './automation-server.mjs';
import { randomUUID } from 'node:crypto';
import {AccountStorage} from './account-storage.mjs';
import {requestProxyIP,requestProxyLocation} from './proxy-ip.mjs';
import {AccountProxies} from './account-proxy.mjs';
import {storageCodec} from './storage-codec.mjs';
import {dataLocation,importData} from './data-location.mjs';
import {StudioStartup} from './studio-startup.mjs';
import {loginWindowBounds,loginWindowTitle,watchLoginWindow} from './login-windows.mjs';
import os from 'node:os';

const directory = path.dirname(fileURLToPath(import.meta.url));
const root = path.dirname(directory);
const version = JSON.parse(readFileSync(path.join(root, 'package.json'), 'utf8')).version;
const location=dataLocation({root,platform:process.platform,isPackaged:app.isPackaged,localData:process.env.LOCALAPPDATA||app.getPath('appData'),override:process.env.MUSE_DESKTOP_DATA});
const userData = location.directory;
mkdirSync(userData, { recursive: true, mode: 0o700 });
const portFile = path.join(userData, 'studio-port');
function savedStudioPort() {
  try { const port = Number(readFileSync(portFile, 'utf8')); return Number.isInteger(port) && port >= 1024 && port <= 65535 ? port : 0; }
  catch { return 0; }
}
app.setPath('userData', userData);
app.setName('Muse AI Studio');
app.commandLine.appendSwitch('remote-debugging-port', '0');
app.commandLine.appendSwitch('remote-debugging-address', '127.0.0.1');
app.commandLine.appendSwitch('disable-background-timer-throttling');
let recoveryMode = process.argv.includes('--studio-recovery');
if(recoveryMode)app.disableHardwareAcceleration();
let automation; let window; let runtime; let host; let emailWindow; let emailNavigation = false; let closing = false;
const requests = new Map();
const hosts = new Map(); const loginLogs = new Map();
const saveTimers=new Map();const saves=new Set();const savingSessions=new Map();const dirtySessions=new Set();let accountStorage;let muse;let museConnection;
async function restoreTabStorage(page,storage,serviceURL){if(!Object.keys(storage).length)return;const changed=await page.evaluate(({origin,storage})=>{if(location.origin!==origin||sessionStorage.length)return false;for(const [key,value]of Object.entries(storage))if(typeof value==='string')sessionStorage.setItem(key,value);return true},{origin:new URL(serviceURL).origin,storage});if(changed)await page.reload({waitUntil:'domcontentloaded',timeout:45000})}
const partitionFor = id => typeof id==='string' ? 'muse-slot-'+id.replace(':','-') : id === 1 ? 'persist:muse' : `persist:muse-${String(id).padStart(2,'0')}`;

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { if (window) { if (window.isMinimized()) window.restore(); window.focus(); } });
  app.whenReady().then(start).catch(error => {
    const message = error.code === 'EADDRINUSE' ? 'Cổng tool đang được bản cũ sử dụng. Đóng máy chủ cũ rồi chạy lại start.bat.' : error.message;
    console.error(message);
    dialog.showErrorBox('Không mở được Muse AI Studio', message);
    app.exit(1);
  });
}

async function start() {
  // The fixture URL is accepted only with an explicit test flag and loopback origin.
  const fixture = process.env.MUSE_DESKTOP_TEST === '1' ? process.env.MUSE_FIXTURE_URL : null;
  if (fixture && (new URL(fixture).protocol !== 'http:' || new URL(fixture).hostname !== '127.0.0.1')) throw new Error('Fixture must use local HTTP.');
  const serviceURL = fixture || 'https://muse.ai/';
  let updateViewLayout=()=>{};
  museConnection=new EmbeddedMuseConnection(userData);
  // Use the asynchronous OS encryptor: opening a system keyring must never
  // block all account tabs on Electron's main thread. Basic storage is confined
  // to explicit local Linux fixtures, never enabled by a release launcher.
  if(fixture&&process.platform==='linux')safeStorage.setUsePlainTextEncryption(true);
  const codec=await storageCodec(safeStorage);
  accountStorage=new AccountStorage({userData,codec,serviceURL,allowBasic:Boolean(fixture)});
  const savedAccountIds=await accountStorage.savedIds();
  const probe=(lookup)=>(accountSession,credentials,signal,url)=>lookup({
    session:accountSession,request:options=>net.request(options),credentials,signal,url
  });
  const proxies=await new AccountProxies({
    storage:accountStorage,inheritedProxy:process.env.HTTPS_PROXY||process.env.HTTP_PROXY,
    sessionForAccount:id=>session.fromPartition(partitionFor(id)),serviceURL:fixture?undefined:serviceURL,
    lookupIP:probe(requestProxyIP),lookupLocation:probe(requestProxyLocation)
  }).load();
  app.on('login',(event,contents,_details,info,callback)=>{const credentials=proxies.credentials(contents,info);if(credentials){event.preventDefault();callback(credentials.username,credentials.password)}});
  const saveSession=(id,changed=false)=>{
    if(!muse?.drivers.get(id)?.active)return Promise.resolve();
    if(savingSessions.has(id)){if(changed)dirtySessions.add(id);return savingSessions.get(id)}
    const task=(async()=>{do{
      dirtySessions.delete(id);const driver=muse?.drivers.get(id);
      try{await accountStorage.capture(id,session.fromPartition(partitionFor(id)),driver?.active?.page);if(driver)driver.account(1).persistenceMessage=''}catch{if(driver)driver.account(1).persistenceMessage=accountStorage.available()?'Chưa ghi được phiên mã hóa. Kiểm tra quyền ghi thư mục .data.':'Kho mã hóa của hệ điều hành chưa sẵn sàng. Hồ sơ Chromium vẫn được giữ, nhưng cookie phiên chưa sao lưu được.'}
    }while(dirtySessions.has(id))})();
    savingSessions.set(id,task);saves.add(task);void task.finally(()=>{savingSessions.delete(id);saves.delete(task)});return task;
  };
  window = new BrowserWindow({ width: 1480, height: 1000, minWidth: 850, minHeight: 650, title: `Muse AI Studio ${version} · 1 hoặc nhiều tài khoản / tối đa 500 ô`, autoHideMenuBar: true,
    webPreferences: { preload: path.join(directory, 'preload.cjs'), sandbox: true, contextIsolation: true, nodeIntegration: false } });
  window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  muse = await new MuseAccounts({profileRoot:userData,preferredConcurrency:fixture&&process.env.MUSE_TEST_PARALLEL==='1'?10:2,
    persistenceStatus:id=>accountStorage.metadata(id),saveSessions:async()=>{const ids=[...new Set([...await accountStorage.savedIds(),...muse.drivers.keys()])];await Promise.all(ids.map(id=>saveSession(id)));return {accounts:muse.snapshot(),saved:ids.filter(id=>accountStorage.metadata(id).hasSession).length};},
    proxyStatus:id=>proxies.accountStatus(id),
    checkProxyIP:(id,signal,scene)=>proxies.checkIP(proxies.key(id,scene),signal),
    configureProxy:async(id,data,scene)=>{
      const key=proxies.key(id,scene);
      if(key===id){await saveSession(id);await muse.closeAccount(id)}
      return proxies.configure(key,data);
    },
    slotDriver:(id,scene)=>{
      if(!scene)return;
      const key=proxies.key(id,scene);
      if(!proxies.configs.has(key))return;
      // Never switch the account partition while other slots are submitting.
      const partition=partitionFor(key);
      const scoped=session.fromPartition(partition);
      const slotHost=new EmbeddedMuseHost({window,userData,serviceURL,partition,connection:museConnection});
      return new MuseBrowser({profileRoot:userData,accountProfile:path.join(userData,partition),serviceURL,
        sessionFactory:async()=>{
          scoped.setPermissionRequestHandler((_contents,_permission,callback)=>callback(false));
          await scoped.clearStorageData();
          await proxies.apply(key,scoped);
          const source=muse.driver(id);
          const parent=source.active?.page;
          if(!parent||parent.isClosed())throw new Error('Kiểm tra lại phiên Muse trước khi chạy ô riêng.');
          await accountStorage.capture(id,session.fromPartition(partitionFor(id)),parent);
          const storage=await accountStorage.restore(id,scoped);
          const owned=await slotHost.openSession();
          await owned.page.addInitScript(({origin,storage})=>{
            if(location.origin===origin)for(const [key,value] of Object.entries(storage))
              if(typeof value==='string'&&sessionStorage.getItem(key)===null)sessionStorage.setItem(key,value);
          },{origin:new URL(serviceURL).origin,storage});
          return {...owned,initialURL:source.workerURL(),
            close:async()=>{await owned.close();await scoped.clearStorageData()}};
        }});
    },
    createDriver: id => {
      const partition=partitionFor(id); const museSession=session.fromPartition(partition);
      const log=loginRecorder(serviceURL); loginLogs.set(id,log);
      museSession.webRequest.onCompleted(details=>log.completed(details));
      museSession.webRequest.onErrorOccurred(details=>log.failed(details));
      museSession.setPermissionRequestHandler((_contents,_permission,callback)=>callback(false));
      const ownedHost=new EmbeddedMuseHost({window,userData,serviceURL,partition,connection:museConnection,onLoginLayout:()=>updateViewLayout()});hosts.set(id,ownedHost);if(!host)host=ownedHost;
      return new MuseBrowser({profileRoot:userData,accountProfile:id===1?userData:path.join(userData,`account-${id}`),serviceURL,
        onVerified:()=>saveSession(id),
        maxConcurrency:fixture&&id===1&&process.env.MUSE_TEST_PARALLEL==='1'?10:1,
        sessionFactory:async()=>{
          await proxies.apply(id,museSession);
          const storage=await accountStorage.restore(id,museSession);
          if(!museSession.studioSaveAttached){museSession.studioSaveAttached=true;museSession.cookies.on('changed',()=>{if(closing)return;clearTimeout(saveTimers.get(id));saveTimers.set(id,setTimeout(()=>{saveTimers.delete(id);void saveSession(id,true)},500))})}
          const owned=await ownedHost.openSession();
          return {...owned,initialURL:accountStorage.workspaceURL(id)||serviceURL,restoreStorage:()=>restoreTabStorage(owned.page,storage,serviceURL)};
        }});
    },
    onSelect: id=>{for(const owned of hosts.values())owned.hideLogin();host=hosts.get(id);window.webContents.send('studio:account',id);},
    onLabelsChanged:accounts=>{
      for(const account of accounts){
        const popup=hosts.get(account.id)?.loginWindow;
        if(popup&&!popup.isDestroyed())popup.setTitle(loginWindowTitle(account));
      }
    }
  }).load();
  muse.importProxies=async rows=>{
    const keys=await proxies.importBatch(rows);
    void checkProxyKeys(keys);
  };
  const rememberPort = app.isPackaged && !process.env.PORT;
  runtime = await startStudioServer({ museDriver: muse, embeddedLogin: true, ...(rememberPort ? { port: savedStudioPort() } : {}) });
  // Keep the localStorage origin stable on later launches of a portable app.
  if (rememberPort) writeFileSync(portFile, new URL(runtime.url).port);
  const studio = new WebContentsView({ webPreferences: { preload: path.join(directory, 'renderer-preload.cjs'), partition: 'persist:studio', sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true, backgroundThrottling: false } });
  studio.setVisible(false);
  // This partition only serves the loopback Studio. Muse account proxy settings
  // remain confined to their own partitions.
  await studio.webContents.session.setProxy({mode:'direct'});
  const startup = new StudioStartup({onChange:state=>{
    if(studio.webContents.isDestroyed()||window.isDestroyed())return;
    studio.setVisible(state.phase==='ready');
    window.webContents.send('studio:startup-state',state);
  }});
  startup.observe(studio.webContents);
  let codeCacheReset='not-requested';
  const resetStudioCodeCache=async()=>{
    if(!recoveryMode)return;
    try{await studio.webContents.session.clearCodeCaches({});codeCacheReset='complete'}catch{codeCacheReset='failed'}
  };
  const startupReport=()=>({version,...startup.snapshot(),recoveryMode,codeCacheReset,hardwareAcceleration:app.isHardwareAccelerationEnabled(),runtime:{electron:process.versions.electron,chromium:process.versions.chrome,architecture:process.arch,platform:process.platform,osRelease:os.release()},memory:{totalMB:Math.round(os.totalmem()/1048576),freeMB:Math.round(os.freemem()/1048576)}});
  const studioURL=()=>runtime.url+(recoveryMode?'/?recovery=1':'');
  ipcMain.on('studio:renderer-stage',(event,stage)=>{if(event.sender===studio.webContents)startup.setStage(stage)});
  ipcMain.on('studio:renderer-state',(event,state)=>{
    if(event.sender!==studio.webContents)return;
    if(state==='ready')startup.ready();
    else if(state==='error')startup.fail('STUDIO_RENDER_FAILED');
  });
  ipcMain.handle('studio:startup-control',async(event,action)=>{
    if(event.sender!==window.webContents)throw new Error('Untrusted startup sender');
    if(action==='status')return startup.snapshot();
    if(action==='copy'){
      clipboard.writeText(JSON.stringify(startupReport(),null,2));
      return {copied:true};
    }
    if(action==='retry'||action==='recover'){
      if(requests.size||muse.snapshot().some(account=>account.running>0))throw new Error('Đang có tác vụ tạo nội dung. Đợi hoàn tất trước khi tải lại Studio.');
      if(action==='recover')recoveryMode=true;
      for(const owned of hosts.values())owned.hideLogin();
      window.contentView.addChildView(studio);
      window.webContents.send('studio:view-changed','studio');
      startup.loading();
      await resetStudioCodeCache();
      await studio.webContents.loadURL(studioURL()).catch(()=>startup.fail('STUDIO_LOAD_FAILED'));
      return startup.snapshot();
    }
    throw new Error('Unknown startup action');
  });
  const checkpoint=setInterval(()=>{if(!closing)for(const id of muse.drivers.keys())void saveSession(id)},30000);checkpoint.unref();
  ipcMain.handle('studio:data-control',async(event,action)=>{
    if(event.sender!==studio.webContents)throw new Error('Untrusted data sender');
    if(action==='info')return {directory:userData,stable:Boolean(location.home),importSupported:Boolean(location.home)};
    if(action==='open'){await shell.openPath(userData);return {opened:true}}
    if(action==='import'){
      if(requests.size||muse.restoring)throw new Error('Đợi các lượt tạo/khôi phục hoàn tất trước khi chuyển dữ liệu.');
      const choice=await dialog.showOpenDialog(window,{title:'Đóng bản cũ, rồi chọn thư mục chứa EXE bản cũ hoặc hồ sơ Muse',properties:['openDirectory']});
      if(choice.canceled)return {cancelled:true};await importData(location,choice.filePaths[0],userData);
      setTimeout(()=>{app.relaunch();void shutdown()},300);return {restarting:true};
    }
    throw new Error('Unknown data action');
  });
  const loginPopups=()=>[...hosts].flatMap(([id,owned])=>{
    const popup=owned.loginWindow;
    return popup&&!popup.isDestroyed()?[[id,popup]]:[];
  }).sort(([first],[second])=>first-second);
  const isPopupShown=popup=>popup.isVisible()&&!popup.isMinimized();
  const showPopupsMenu=(owner=window)=>{
    const popups=loginPopups();
    const showPopup=(popup,focus)=>{
      if(popup.isDestroyed())return;
      if(popup.isMinimized())popup.restore();
      if(focus)popup.show();
      else popup.showInactive();
      popup.moveTop();
    };
    const items=popups.length?[
      {label:'Ẩn tất cả cửa sổ Muse',enabled:popups.some(([,popup])=>isPopupShown(popup)),click:()=>{
        for(const [,popup] of popups)if(!popup.isDestroyed())popup.hide();
        if(!window.isDestroyed())window.focus();
      }},
      {label:'Hiện tất cả cửa sổ Muse',enabled:popups.some(([,popup])=>!isPopupShown(popup)),click:()=>{
        for(const [,popup] of popups)showPopup(popup,false);
      }},
      {type:'separator'},
      ...popups.map(([id,popup])=>({
        label:`${isPopupShown(popup)?'Ẩn':'Hiện'} Muse #${String(id).padStart(2,'0')}`,
        click:()=>{
          if(popup.isDestroyed())return;
          if(isPopupShown(popup))popup.hide();
          else showPopup(popup,true);
        }
      }))
    ]:[{label:'Chưa có cửa sổ Muse đang mở',enabled:false}];
    Menu.buildFromTemplate(items).popup({window:owner});
  };
  const addPopupsShortcut=(contents,owner)=>{
    const shortcut=(event,input)=>{
      if(input.type!=='keyDown'||input.isAutoRepeat||!input.control||!input.shift||input.alt||input.key.toLowerCase()!=='m')return;
      event.preventDefault();
      if(!owner.isDestroyed())showPopupsMenu(owner);
    };
    contents.on('before-input-event',shortcut);
    return ()=>contents.off('before-input-event',shortcut);
  };
  addPopupsShortcut(window.webContents,window);
  addPopupsShortcut(studio.webContents,window);
  let openingLoginWindows=false;
  ipcMain.handle('studio:open-login-windows',async(event,ids)=>{
    if(event.sender!==studio.webContents)throw new Error('Untrusted login window sender');
    if(!Array.isArray(ids)||!ids.length||ids.length>MAX_LOGIN_WINDOWS||!ids.every(isAccountId)||new Set(ids).size!==ids.length){
      throw new Error(`Chọn từ 1 đến ${MAX_LOGIN_WINDOWS} hồ sơ cần đăng nhập.`);
    }
    if(closing||openingLoginWindows||requests.size||muse.usage.size||muse.restoring){
      throw new Error('Đợi tác vụ hoặc phiên đang mở hoàn tất rồi thử lại.');
    }
    const accounts=new Map(muse.snapshot().map(account=>[account.id,account]));
    const targets=ids.filter(id=>!accounts.get(id)?.sessionAuthenticated);
    const arranged=[...new Set([...targets,...loginPopups().map(([id])=>id)])].sort((a,b)=>a-b);
    if(arranged.length>MAX_LOGIN_WINDOWS)throw new Error(`Có thể mở cùng lúc tối đa ${MAX_LOGIN_WINDOWS} cửa sổ đăng nhập.`);
    const area=screen.getDisplayMatching(window.getBounds()).workArea;
    const bounds=loginWindowBounds(area,arranged.length);
    const refresh=()=>{if(!closing&&!studio.webContents.isDestroyed())studio.webContents.send('studio:session-refresh');};
    openingLoginWindows=true;
    try{
      const results=await Promise.allSettled(arranged.map(async(id,index)=>{
        const driver=muse.driver(id);
        const owned=hosts.get(id);
        const previous=owned.loginWindow;
        if(!previous)await driver.open(1);
        if(closing)throw new Error('Studio đang đóng.');
        const popup=owned.showLoginWindow(bounds[index],loginWindowTitle(muse.account(id)),targets.includes(id));
        if(!popup)throw new Error('Không mở được cửa sổ Muse.');
        if(!previous){
          const contents=owned.login.view.webContents;
          popup.once('closed',addPopupsShortcut(contents,popup));
          watchLoginWindow({popup,driver,serviceURL,onVerified:()=>saveSession(id),onStateChanged:refresh});
        }
      }));
      // Windows may finish loading out of order. Stack the lower rows above
      // the earlier rows so the title bars can be used when rows overlap.
      for(const id of arranged){
        const popup=hosts.get(id)?.loginWindow;
        if(popup&&isPopupShown(popup))popup.moveTop();
      }
      return {
        opened:targets.filter(id=>results[arranged.indexOf(id)].status==='fulfilled'),
        failed:targets.filter(id=>results[arranged.indexOf(id)].status==='rejected')
      };
    }finally{openingLoginWindows=false;refresh();}
  });
  studio.webContents.setWindowOpenHandler(({ url }) => url.startsWith(`blob:${runtime.url}/`) ? {
    action: 'allow', overrideBrowserWindowOptions: { parent: window, width: 1000, height: 750, autoHideMenuBar: true,
      webPreferences: { partition: 'persist:studio', sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true } },
  } : { action: 'deny' });
  studio.webContents.on('did-create-window', child => {
    child.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    child.webContents.on('will-navigate', event => event.preventDefault());
  });
  studio.webContents.on('will-navigate', (event, url) => { if (new URL(url).origin !== runtime.url) event.preventDefault(); });
  const folderExports = new FolderExports({ userData,
    chooseDirectory: async defaultPath => {
      const result = await dialog.showOpenDialog(window, { title: 'Chọn nơi lưu các bộ ảnh/video', properties: ['openDirectory','createDirectory'], ...(defaultPath ? { defaultPath } : {}) });
      return result.canceled ? null : result.filePaths[0];
    }, openDirectory: directory => shell.openPath(directory) });
  ipcMain.handle('studio:export', async (event, action, data) => {
    if (event.sender !== studio.webContents) throw new Error('Untrusted export sender');
    if (action === 'ensure') return folderExports.ensureDirectory();
    if (action === 'choose') return folderExports.ensureDirectory(true);
    if (action === 'begin') return folderExports.begin(data);
    if (action === 'write') return folderExports.write(data);
    if (action === 'finish') return folderExports.finish(data);
    if (action === 'abort') return folderExports.abort(data);
    throw new Error('Unknown export action');
  });
  let automationReady=false;
  const pendingAutomation=new Map();
  const rejectAutomation=()=>{automationReady=false;for(const task of pendingAutomation.values()){clearTimeout(task.timer);task.reject(Object.assign(new Error('Studio đang tải lại hoặc đóng. Kiểm tra tiến độ trước khi gửi lại bộ.'),{status:503}))}pendingAutomation.clear()};
  studio.webContents.on('did-start-navigation',(_event,_url,_inPlace,isMainFrame)=>{if(isMainFrame)rejectAutomation()});
  studio.webContents.on('destroyed',rejectAutomation);
  const dispatch=(action,data)=>new Promise((resolve,reject)=>{
    if(!automationReady||studio.webContents.isDestroyed())return reject(Object.assign(new Error('Studio chưa sẵn sàng. Mở Studio và đợi tải thư viện.'),{status:503}));
    const id=randomUUID();const timer=setTimeout(()=>{pendingAutomation.delete(id);reject(Object.assign(new Error('Chưa nhận xác nhận từ Studio. Đọc tiến độ trước khi gửi lại; không tự chạy lại.'),{status:504}))},action==='save-media'?600000:120000);
    pendingAutomation.set(id,{resolve,reject,timer});studio.webContents.send('studio:automation-command',{id,action,data});
  });
  ipcMain.on('studio:automation-ready',(event,ready)=>{if(event.sender===studio.webContents)automationReady=ready===true});
  ipcMain.on('studio:automation-reply',(event,value)=>{
    if(event.sender!==studio.webContents||!value||typeof value.id!=='string')return;
    const task=pendingAutomation.get(value.id);if(!task)return;pendingAutomation.delete(value.id);clearTimeout(task.timer);
    if(value.ok)task.resolve(value.result);else task.reject(Object.assign(new Error(String(value.error||'STUDIO_ERROR').slice(0,1000)),{status:Number.isInteger(value.status)&&value.status>=400&&value.status<=599?value.status:500}));
  });
  automation=await new AutomationServer({userData,dispatch,version}).load();
  ipcMain.handle('studio:automation-control',async(event,action,data)=>{
    if(event.sender!==studio.webContents)throw new Error('Untrusted automation sender');
    if(action==='config')return automation.snapshot();
    if(action==='configure')return automation.configure(data||{});
    if(action==='rotate')return automation.rotate();
    throw new Error('Unknown automation control');
  });
  const layout=()=>{
    if(window.isDestroyed())return;
    const [width,height]=window.getContentSize();
    const panel=host?.panelWidth(width)||0;
    studio.setBounds({x:0,y:54,width:width-panel,height:Math.max(1,height-54)});
    for(const owned of hosts.values())owned.layout();
  };
  updateViewLayout=layout;
  window.on('resize',layout);
  layout();
  // Main-process requests avoid Chromium's six-connection HTTP/1 limit to localhost.
  // Remote Muse views do not receive this preload or access to these handlers.
  const localApi=new LocalApiClient();
  ipcMain.handle('studio:api', async (event, value) => {
    if (event.sender !== studio.webContents || !value || !/^[a-z0-9-]{36}$/i.test(value.id) || !['/api/image', '/api/video', '/api/text','/api/media/recover'].includes(value.endpoint)) throw new Error('Invalid Studio request');
    if (requests.size >= MAX_SLOTS || requests.has(value.id)) return { ok: false, body: { error: 'MUSE_CONCURRENCY_LIMIT: Đã có 500 ô đang chạy.' } };
    const body = JSON.stringify(value.data);
    if (Buffer.byteLength(body) > 12 * 1024 * 1024) return { ok: false, body: { error: 'Yêu cầu vượt giới hạn 12 MB.' } };
    const control = new AbortController(); requests.set(value.id, control);
    try {
      return await localApi.request(runtime.url,value.endpoint,value.data,control.signal);
    } catch (error) { return { ok: false, body: { error: control.signal.aborted ? 'ABORTED: Đã dừng luồng.' : error.message } }; }
    finally { requests.delete(value.id); }
  });
  ipcMain.handle('studio:copy-error',(event,text)=>{if(event.sender!==studio.webContents||typeof text!=='string'||text.length>20000)throw new Error('Invalid error report');clipboard.writeText(text)});
  app.once('will-quit',()=>localApi.close());
  ipcMain.on('studio:cancel', (event, id) => { if (event.sender === studio.webContents) requests.get(id)?.abort(); });
  ipcMain.handle('studio:email-submit', async (event, link) => {
    if (!emailWindow || event.sender !== emailWindow.webContents) return { ok: false, message: 'Cửa sổ không được phép đăng nhập.' };
    if (emailNavigation) return { ok: false, message: 'Đang mở một liên kết đăng nhập. Vui lòng đợi.' };
    emailNavigation = true;
    try {
      await muse.openEmailLink(link);
      studio.webContents.send('studio:session-refresh');
      return { ok: true };
    } catch (error) {
      // Never print an email link, query parameters, or navigation error text.
      return { ok: false, message: /^MUSE_EMAIL_LINK_(INVALID|FAILED):/.test(error.message) ? error.message : 'Chưa mở được liên kết đăng nhập. Kiểm tra tab Muse rồi yêu cầu email mới nếu liên kết đã dùng hoặc hết hạn.' };
    } finally { emailNavigation = false; }
  });
  ipcMain.on('studio:email-close', event => { if (emailWindow && event.sender === emailWindow.webContents) emailWindow.close(); });
  ipcMain.handle('studio:view', async (event, name) => {
    if (event.sender !== window.webContents) throw new Error('Untrusted sender');
    if (name === 'login-windows') showPopupsMenu();
    else if (name === 'studio') {
      for (const owned of hosts.values()) owned.hideLogin();
      window.contentView.addChildView(studio); layout();
      studio.setVisible(startup.snapshot().phase==='ready');
      if(startup.snapshot().phase==='ready')studio.webContents.focus();
      window.webContents.send('studio:view-changed','studio');
      window.webContents.send('studio:startup-state',startup.snapshot());
      studio.webContents.send('studio:session-refresh');
    }
    else if (name === 'muse') await muse.connect(muse.selectedId);
    else if (name === 'reload-muse') { await muse.reopenLogin(); studio.webContents.send('studio:session-refresh'); }
    else if (name === 'login-diagnostics') {
      if(startup.snapshot().phase!=='ready'||!loginLogs.has(muse.selectedId)){
        const report=startupReport();
        const result=await dialog.showMessageBox(window,{type:report.phase==='error'?'warning':'info',title:'Chẩn đoán Studio',message:report.message,detail:`Bản ${version} · ${report.code}. Báo cáo không chứa tài khoản hoặc kịch bản.`,buttons:['Đóng','Sao chép chẩn đoán'],defaultId:0,cancelId:0});
        if(result.response===1)clipboard.writeText(JSON.stringify(report,null,2));
        return;
      }
      const report = loginLogs.get(muse.selectedId).snapshot({ version, loginVisible: host.loginVisible, account: muse.snapshot().find(account=>account.id===muse.selectedId) });
      const lines = report.events.slice(-8).map(event => `${event.time.slice(11,19)} ${event.method} ${event.route} → ${event.status || event.error}${event.setCookie ? ' · Có Set-Cookie' : ''}`);
      const result = await dialog.showMessageBox(window, { type: 'info', title: 'Chẩn đoán đăng nhập Muse',
        message: report.state === 'awaiting_code' ? 'Đang chờ mã xác nhận trên trang Muse' : report.verified ? 'Phiên đã được xác minh' : 'Chưa xác minh được phiên Muse',
        detail: `Bản ${version}. Báo cáo không chứa mã xác nhận, email, mật khẩu, cookie hoặc nội dung yêu cầu.\n${lines.length ? lines.join('\n') : 'Chưa ghi nhận phản hồi đăng nhập.'}`,
        buttons: ['Đóng','Sao chép chẩn đoán'],defaultId:0,cancelId:0 });
      if (result.response === 1) clipboard.writeText(JSON.stringify(report,null,2));
      if (host.loginVisible) host.login?.view.webContents.focus();
    }
    else if (name === 'email-link') {
      if (emailWindow && !emailWindow.isDestroyed()) { emailWindow.focus(); return; }
      emailWindow = new BrowserWindow({ parent: window, modal: true, width: 620, height: 430, resizable: false, autoHideMenuBar: true, title: 'Đăng nhập Muse từ email',
        webPreferences: { preload: path.join(directory, 'email-preload.cjs'), sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true } });
      emailWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
      emailWindow.webContents.on('will-navigate', event => event.preventDefault());
      emailWindow.once('closed', () => { emailWindow = null; });
      await emailWindow.loadFile(path.join(directory, 'email-login.html'));
    }
    else throw new Error('Unknown view');
  });
  await window.loadFile(path.join(directory, 'shell.html'));
  window.webContents.send('studio:version', version);
  // Attach after the shell has loaded, and apply bounds again after attachment.
  window.contentView.addChildView(studio); layout();
  startup.loading();
  await resetStudioCodeCache();
  await studio.webContents.loadURL(studioURL()).catch(()=>startup.fail('STUDIO_LOAD_FAILED'));
  async function checkProxyKeys(keys){
    async function worker(){
      while(keys.length&&!closing){
        const key=keys.shift();
        if(proxies.configs.has(key))await proxies.checkIP(key).catch(()=>{});
      }
    }
    await Promise.all(Array.from({length:Math.min(3,keys.length)},worker));
  }
  async function checkSavedProxies(){
    await checkProxyKeys([...proxies.configs.keys()]);
    if(!closing)setTimeout(checkSavedProxies,300000).unref();
  }
  async function restoreSavedAccounts(){
    if(savedAccountIds.length<=40)return muse.restoreSessions(savedAccountIds);
    // Large profile lists start with saved metadata. Opening a profile or
    // preparing its first job restores and verifies the actual session.
    const pending=[...savedAccountIds];
    await Promise.all(Array.from({length:8},async()=>{
      while(pending.length&&!closing)await accountStorage.read(pending.shift(),'session');
    }));
  }
  void restoreSavedAccounts().catch(()=>{}).then(checkSavedProxies);
  window.on('close', event => { if (!closing) { event.preventDefault(); void shutdown(); } });
  console.log('Muse desktop ready: dang nhap trong tool, toi da 500 o, mot hoac nhieu tai khoan, hang doi an toan.');
}

async function shutdown() {
  closing = true;
  for (const control of requests.values()) control.abort();
  await automation?.close();
  for(const timer of saveTimers.values())clearTimeout(timer);saveTimers.clear();
  await Promise.allSettled([...hosts.keys()].map(id=>accountStorage?.available()&&muse?.drivers.get(id)?.active?accountStorage.capture(id,session.fromPartition(partitionFor(id)),muse.drivers.get(id).active.page):Promise.resolve()));
  await Promise.allSettled([...saves]);
  await runtime?.close();
  for (const owned of hosts.values()) await owned.close();
  await museConnection?.close();
  for (const id of hosts.keys()) await session.fromPartition(partitionFor(id)).cookies.flushStore();
  app.quit();
}
app.on('window-all-closed', () => app.quit());
app.on('before-quit', event => { if (!closing && runtime) { event.preventDefault(); void shutdown(); } });
