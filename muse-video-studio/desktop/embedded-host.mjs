import { BrowserWindow, WebContentsView } from 'electron';
import { chromium } from 'playwright-core';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import {readSessionMedia} from './media-download.mjs';
import{captureSessionAttachment}from'./attachment-download.mjs';
import{clickNativeAttachment,readPageAttachment}from'../muse-attachment.mjs';

export const remotePreferences = { partition: 'persist:muse', sandbox: true, contextIsolation: true, nodeIntegration: false, webSecurity: true, backgroundThrottling: false };

export class EmbeddedMuseConnection {
  constructor(userData){this.userData=userData;this.browser=null;this.opening=null}
  async attach(){
    if(this.browser?.isConnected())return this.browser;
    if(!this.opening)this.opening=(async()=>{
      let port;
      for(let attempt=0;attempt<100;attempt++){try{port=Number((await readFile(path.join(this.userData,'DevToolsActivePort'),'utf8')).split('\n')[0]);if(port>0)break}catch{}await new Promise(resolve=>setTimeout(resolve,50))}
      if(!port)throw new Error('DESKTOP_CONNECTION_FAILED: Không kết nối được trình đăng nhập tích hợp. Khởi động lại tool.');
      this.browser=await chromium.connectOverCDP(`http://127.0.0.1:${port}`,{timeout:15000});return this.browser;
    })().finally(()=>{this.opening=null});
    return this.opening;
  }
  async close(){await this.browser?.close();this.browser=null}
}
export class EmbeddedMuseHost {
  constructor({ window, userData, serviceURL, partition = remotePreferences.partition, connection, onLoginLayout = () => {} }) {
    this.window = window;
    this.userData = userData;
    this.serviceURL = serviceURL;
    this.preferences = {...remotePreferences, partition};
    this.views = new Map();
    this.login = null;
    this.loginWindow = null;
    this.browser = null;
    this.loginVisible = false;
    this.loginPresentation = 'page';
    this.onLoginLayout = onLoginLayout;
    this.connection=connection||new EmbeddedMuseConnection(userData);this.ownsConnection=!connection;
  }
  allowNavigation(url) {
    // OAuth/email clients commonly open an empty window and navigate it later.
    // It keeps the same sandboxed Muse partition and never receives a preload.
    if (!url || url === 'about:blank') return true;
    try { const target = new URL(url); return target.protocol === 'https:' || (target.origin === new URL(this.serviceURL).origin && target.hostname === '127.0.0.1'); }
    catch { return false; }
  }
  secure(contents) {
    contents.on('will-navigate', (event, url) => { if (!this.allowNavigation(url)) event.preventDefault(); });
    contents.setWindowOpenHandler(({ url }) => {
      if(!this.allowNavigation(url))return {action:'deny'};
      const parent=contents===this.login?.view.webContents&&this.loginWindow?this.loginWindow:this.window;
      return {action:'allow',overrideBrowserWindowOptions:{parent,width:760,height:800,autoHideMenuBar:true,webPreferences:this.preferences}};
    });
    contents.on('did-create-window', child => this.secure(child.webContents));
    contents.setAudioMuted(true);
  }
  async attach() {
    if (this.browser?.isConnected()) return this.browser;
    this.browser=await this.connection.attach();
    return this.browser;
  }
  async createView({ worker = false } = {}) {
    const browser = await this.attach();
    const view = new WebContentsView({ webPreferences: this.preferences });
    this.secure(view.webContents);
    this.window.contentView.addChildView(view);
    view.setVisible(false);
    const marker = `about:blank#studio-${randomUUID()}`;
    try {
      await view.webContents.loadURL(marker);
      let page;
      for (let attempt = 0; attempt < 100; attempt++) {
        page = browser.contexts().flatMap(context => context.pages()).find(candidate => candidate.url() === marker);
        if (page) break;
        await new Promise(resolve => setTimeout(resolve, 30));
      }
      if (!page) throw new Error('DESKTOP_VIEW_FAILED: Không khởi tạo được luồng Muse tích hợp.');
      // Verification also opens the login view while hidden, so it needs layout
      // metrics just like workers, even before the user displays the view.
      const [width, height] = this.window.getContentSize();
      const viewport = worker ? { width: 1280, height: 900 } : { width, height: Math.max(1, height - 54) };
      await page.setViewportSize(viewport);
      this.views.set(page, view);
      this.layout();
      return { page, view, viewport };
    } catch (error) { this.window.contentView.removeChildView(view); view.webContents.close(); throw error; }
  }
  panelWidth(width) {
    return this.loginVisible&&this.loginPresentation==='panel' ? Math.max(400,Math.min(640,Math.round(width*.42))) : 0;
  }
  layout() {
    if(this.window.isDestroyed())return;
    const [width,height]=this.window.getContentSize();
    const viewHeight=Math.max(1,height-54);
    const panel=this.panelWidth(width);
    for(const view of this.views.values()){
      if(view===this.login?.view&&this.loginWindow)continue;
      const docked=view===this.login?.view&&panel>0;
      view.setBounds({x:docked?width-panel:0,y:54,width:docked?panel:width,height:viewHeight});
    }
    const viewport={width:panel||width,height:viewHeight};
    if(this.login&&!this.loginWindow)this.resizeLoginPage(viewport);
  }
  resizeLoginPage(viewport) {
    if(this.login.viewport.width===viewport.width&&this.login.viewport.height===viewport.height)return;
    this.login.viewport=viewport;
    void this.login.page.setViewportSize(viewport).catch(()=>{});
  }
  publishLoginOrigin() {
    if(!this.loginVisible||!this.login||this.window.isDestroyed()||this.login.view.webContents.isDestroyed())return;
    let origin='';
    try{const target=new URL(this.login.view.webContents.getURL());if(this.allowNavigation(target.href)&&target.origin!=='null')origin=target.origin;}catch{/* The login page is loading. */}
    this.window.webContents.send('studio:login-origin',origin);
  }
  showLogin(presentation=this.loginPresentation) {
    if(!this.login||this.window.isDestroyed())return;
    if(this.loginWindow){
      if(presentation==='page'&&!this.loginWindow.isMaximized())this.loginWindow.maximize();
      this.loginWindow.show();
      this.login.view.webContents.focus();
      return;
    }
    this.loginPresentation=presentation==='panel'?'panel':'page';
    this.loginVisible=true;
    this.window.contentView.addChildView(this.login.view);
    this.login.view.setVisible(true);
    this.layout();
    this.onLoginLayout();
    this.login.view.webContents.focus();
    this.window.webContents.send('studio:view-changed',this.loginPresentation==='panel'?'muse-panel':'muse');
    this.publishLoginOrigin();
  }
  showLoginWindow(bounds,title,showExisting=true) {
    if(this.loginWindow){
      const popup=this.loginWindow;
      popup.setTitle(title);
      if(showExisting){
        if(popup.isMinimized())popup.restore();
        if(popup.isMaximized())popup.unmaximize();
        popup.setBounds(bounds);
        if(!popup.isVisible())popup.showInactive();
      }else if(popup.isVisible()&&!popup.isMinimized()&&!popup.isMaximized())popup.setBounds(bounds);
      return popup;
    }
    const login=this.login;
    if(!login||login.page.isClosed()||this.window.isDestroyed())return null;
    this.hideLogin();
    const popup=new BrowserWindow({
      ...bounds,title,parent:this.window,show:false,autoHideMenuBar:true,
      webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false,webSecurity:true}
    });
    popup.removeMenu();
    this.loginWindow=popup;
    this.window.contentView.removeChildView(login.view);
    popup.contentView.addChildView(login.view);
    const layout=()=>{
      const [width,height]=popup.getContentSize();
      login.view.setBounds({x:0,y:0,width,height});
      this.resizeLoginPage({width:Math.max(1,width),height:Math.max(1,height)});
    };
    popup.on('resize',layout);
    popup.once('close',()=>{
      this.loginWindow=null;
      if(login.view.webContents.isDestroyed()||this.window.isDestroyed())return;
      login.view.setVisible(false);
      popup.contentView.removeChildView(login.view);
      this.window.contentView.addChildView(login.view);
      this.layout();
    });
    layout();
    login.view.setVisible(true);
    popup.showInactive();
    return popup;
  }
  hideLogin() {
    const wasVisible=this.loginVisible;
    this.loginVisible=false;
    if(!this.loginWindow)this.login?.view.setVisible(false);
    if(wasVisible&&!this.window.isDestroyed()){
      this.onLoginLayout();
      this.window.webContents.send('studio:view-changed','studio');
    }
  }
  async removePage(page) {
    const view = this.views.get(page);
    if(view&&view===this.login?.view)this.loginWindow?.close();
    this.views.delete(page);
    if (view && !view.webContents.isDestroyed()) {
      if (!this.window.isDestroyed()) this.window.contentView.removeChildView(view);
      view.webContents.close();
    }
  }
  async openSession() {
    this.login = await this.createView();
    const login = this.login;
    const publish=()=>{if(this.login===login)this.publishLoginOrigin();};
    login.view.webContents.on('did-navigate',publish);
    login.view.webContents.on('did-navigate-in-page',publish);
    return {
      context: login.page.context(), page: login.page,
      showLogin: presentation => this.showLogin(presentation),
      isLoginVisible: () => this.loginVisible||Boolean(this.loginWindow),
      readAttachment:(frame,media,signal)=>{
        const owner=this.views.get(frame.page?frame.page():frame);
        return owner
          ?captureSessionAttachment(owner.webContents,onTrigger=>clickNativeAttachment(frame,media,signal,{onTrigger}),signal,{kind:media.kind})
          :readPageAttachment(frame,media,signal);
      },
      readMedia: (src,signal) => readSessionMedia(login.view.webContents.session,src,{signal,serviceURL:this.serviceURL}),
      createWorkerPage: async () => (await this.createView({ worker: true })).page,
      destroyWorkerPage: page => this.removePage(page),
      close: async () => {
        await Promise.all([...this.views.keys()].map(page => this.removePage(page)));
        this.login = null;
        this.hideLogin();
      },
    };
  }
  async close() {
    await Promise.all([...this.views.keys()].map(page => this.removePage(page)));
    this.login = null;
    if(this.ownsConnection)await this.connection.close();
    this.browser = null;
  }
}
