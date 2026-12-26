import {MAX_ACCOUNTS,MAX_ACCOUNT_LANES,MAX_SLOTS,isSlotCount,isLaneCount} from './limits.mjs';
import { readFile, writeFile, mkdir, rename } from 'node:fs/promises';
import path from 'node:path';
import { MuseBrowser } from './muse-browser.mjs';
import {VIDEO_WEEKLY_LIMIT,VIDEO_WEEKLY_LIMIT_QUEUED} from './muse-reply.mjs';

const fail = (code, message, status = 409) => Object.assign(new Error(`${code}: ${message}`), { status });
export class MuseAccounts {
  constructor({ profileRoot, accountProfile, createDriver, slotDriver, preferredConcurrency = 6, onSelect = () => {}, onLabelsChanged, proxyStatus, configureProxy, checkProxyIP, persistenceStatus,saveSessions }) {
    this.profileRoot = profileRoot; this.preferredConcurrency=preferredConcurrency;this.concurrencyWarning='';
    this.slotDriver=slotDriver;this.runningSlots=new Map();
    this.createDriver = createDriver || (id => new MuseBrowser({ profileRoot, ...(id === 1 ? {accountProfile} : { accountProfile: path.join(profileRoot, `slot-${String(id).padStart(2,'0')}`) }) }));
    this.shutdown=new AbortController();this.waiters=new Map();this.fallbacks=new Map();this.fallbackRequested=new Map();
    this.onSelect = onSelect; this.selectedId = 1; this.singleId = 1; this.drivers = new Map(); this.usage = new Map(); this.labels = [];
    this.onLabelsChanged=onLabelsChanged;
    this.supportsMultiAccount = true; this.images = new Map(); this.videoQuotaBatches = new Map();
    this.checkProxyIP=checkProxyIP;this.proxyStatus=proxyStatus;this.configureProxy=configureProxy;this.restoring=false;
    this.persistenceStatus=persistenceStatus;this.saveSessions=saveSessions;
  }
  async load() {
    try { this.labels = this.validateLabels(JSON.parse(await readFile(path.join(this.profileRoot,'account-labels.json'),'utf8')),{allowUnassigned:true}); } catch {}
    try {const count=JSON.parse(await readFile(path.join(this.profileRoot,'single-concurrency.json'),'utf8'));if(isSlotCount(count))this.preferredConcurrency=Math.min(MAX_ACCOUNT_LANES,count);}catch{}
    return this;
  }
  validateId(id) { if (!Number.isInteger(id) || id < 1 || id > MAX_ACCOUNTS) throw fail('ACCOUNT_INVALID','Chọn tài khoản từ 1 đến 500.',400); }
  driver(id) { this.validateId(id); if (!this.drivers.has(id)) this.drivers.set(id,this.createDriver(id)); return this.drivers.get(id); }
  account(id) { return { ...this.driver(id).account(1), id, label: this.labels[id-1] || `Muse ${String(id).padStart(2,'0')}` }; }
  snapshot() {
    return Array.from({length:MAX_ACCOUNTS},(_,index)=>{
      const id=index+1;
      const driver=this.drivers.get(id);
      const persistence=this.persistenceStatus?.(id);
      const session=driver?.snapshot?.()[0]||driver?.account(1);
      // A saved session is eligible for preparation. Only a successful Muse
      // check marks it authenticated and permits generation.
      const saved=Boolean(persistence?.hasSession&&!session?.checkedAt&&!driver?.active);
      return {state:saved?'session_saved':'disconnected',authenticated:false,checkedAt:null,balance:null,
        ...session,sessionAuthenticated:saved||Boolean(session?.sessionAuthenticated??session?.authenticated),
        id,label:this.labels[index]||`Muse ${String(id).padStart(2,'0')}`,
        executionConcurrency:driver?.maxConcurrency||1,concurrencyWarning:this.fallbacks.get(id)||'',
        parallelStrategy:driver?.parallelStrategy||'workers',
        queued:this.waiters.get(id)?.length||0,active:Boolean(driver?.active),running:this.usage.get(id)?.count||0,
        persistence,proxy:this.proxyStatus?.(id)||{supported:false}};
    });
  }
  async restoreSessions(ids){
    this.restoring=true;let next=0;
    try{await Promise.all(Array.from({length:Math.min(3,ids.length)},async()=>{while(next<ids.length){const id=ids[next++];try{await this.connect(id,{show:false})}catch{this.driver(id).account(1).state='check_failed'}}}))}finally{this.restoring=false}
  }
  async setProxy(id,data,scene){this.validateId(id);if(!this.configureProxy)throw fail('MUSE_PROXY_UNSUPPORTED','Proxy từng tài khoản chỉ có trong bản desktop.',409);if(this.usage.size)throw fail('MUSE_CHAT_BUSY','Đợi hoặc dừng tác vụ trước khi đổi proxy.');return this.configureProxy(id,data,scene)}
  get maxConcurrency() { return this.driver(this.singleId).maxConcurrency; }
  get queue() { return [...this.drivers.values()].flatMap(driver=>driver.queue).concat([...this.waiters.values()].flat()); }
  progress() { return [...this.drivers,...this.runningSlots.values()].flatMap(([accountId,driver])=>driver.progress().map(stage=>({...stage,accountId}))).concat([...this.waiters].flatMap(([accountId,rows])=>rows.map(row=>({accountId,batchId:row.data.batchId||null,sceneId:row.data.sceneId||null,phase:this.fallbacks.has(accountId)?'waiting-serial':'waiting-slot',active:true,submitted:false,startedAt:row.createdAt})))); }
  async refreshActive(options) { await this.drivers.get(this.selectedId)?.refreshActive(options); }
  async select(id) { this.driver(id); this.selectedId=id; await this.onSelect(id); }
  async connect(id=1,options={}) {
    const driver=this.driver(id);
    if (options.show !== false) { await this.select(id); }
    return driver.connect(1,options);
  }
  async requestConcurrency(count) {
    if(!isLaneCount(count))throw fail('MUSE_CONCURRENCY_INVALID','Chọn từ 1 đến 10 ô mỗi tài khoản.',400);
    const saved=(this.preferenceSave||Promise.resolve()).catch(()=>{}).then(async()=>{await mkdir(this.profileRoot,{recursive:true,mode:0o700});const file=path.join(this.profileRoot,'single-concurrency.json');await writeFile(file+'.tmp',JSON.stringify(count),{mode:0o600});await rename(file+'.tmp',file);this.preferredConcurrency=count;});this.preferenceSave=saved;await saved;
  }
  async setConcurrency(count,signal,id=1,options={}) {
    this.validateId(id);this.singleId=id;
    await this.requestConcurrency(count);this.concurrencyWarning='';this.fallbacks.delete(id);this.fallbackRequested.delete(id);
    try{return {...await this.driver(id).setConcurrency(count,signal,options),preferredConcurrency:count};}
    catch(error){if(/MUSE_PARALLEL_UNVERIFIED|MUSE_NEW_CHAT_UNAVAILABLE|MUSE_COMPOSER_NOT_READY/.test(error.message))this.concurrencyWarning=error.message;throw error;}
  }
  rememberImage(data,result){if(!result.fingerprint||!data.batchId)return;const previous=this.images.get(result.fingerprint);if(previous&&previous.sceneId!==data.sceneId)throw fail('MUSE_DUPLICATE_MEDIA',`Ảnh trùng hoàn toàn với cảnh #${previous.sceneId}; chưa ghi nhận là kết quả mới.`);this.images.set(result.fingerprint,{sceneId:data.sceneId,batchId:data.batchId});while(this.images.size>160)this.images.delete(this.images.keys().next().value);}
  fallback(id,reason,count=this.driver(id).concurrencyProbe?.requested||this.preferredConcurrency){
    const message=`Muse ${id}: không chạy được song song, tự chuyển sang từng luồng một. Các ô và tên tệp được giữ.`;
    this.fallbacks.set(id,message);this.fallbackRequested.set(id,count);this.concurrencyWarning=message;this.driver(id).maxConcurrency=1;this.driver(id).parallelStrategy='workers';
    return message;
  }
  async prepareSingle(signal,count=this.preferredConcurrency,id=1,retryParallel=false,preferIndependent=false,retryFallback=false) {
    this.validateId(id);this.singleId=id;
    if(!isLaneCount(count))throw fail('MUSE_CONCURRENCY_INVALID','Chọn từ 1 đến 10 ô mỗi tài khoản.',400);
    const driver=this.driver(id);
    await driver.ensureComposerReady?.(signal,{reuseVerified:true});
    const retryIsolated=retryParallel||preferIndependent;
    if(!retryIsolated&&driver.parallelStrategy==='shared-conversation'&&driver.concurrencyProbe?.requested===count)return {executionConcurrency:driver.maxConcurrency,preferredConcurrency:count,parallelStrategy:'shared-conversation',concurrencyWarning:this.concurrencyWarning};
    if(!retryIsolated&&!retryFallback&&count>1&&this.fallbacks.has(id)&&this.fallbackRequested.get(id)===count)return {executionConcurrency:1,preferredConcurrency:count,concurrencyWarning:this.fallbacks.get(id),serialFallback:true};
    if(driver.maxConcurrency===count&&driver.parallelReady!==false&&(!retryIsolated||driver.parallelStrategy!=='shared-conversation')){
      this.concurrencyWarning='';this.fallbacks.delete(id);this.fallbackRequested.delete(id);
      if(this.preferredConcurrency!==count)await this.requestConcurrency(count);
      return {executionConcurrency:count,preferredConcurrency:count,...(driver.parallelStrategy?{parallelStrategy:driver.parallelStrategy}:{}),concurrencyWarning:''};
    }
    try{return await this.setConcurrency(count,signal,id,{allowSharedFastPath:!retryIsolated,reuseVerified:true})}catch(error){
      if(count===1||signal.aborted||!/MUSE_PARALLEL_|MUSE_NEW_CHAT_UNAVAILABLE|MUSE_COMPOSER_NOT_READY/.test(error.message))throw error;
      if(error.parallelReason==='MUSE_NEW_CHAT_UNAVAILABLE'&&this.driver(id).useSharedConversation){
        try{const result=await this.driver(id).useSharedConversation(count,signal,{reuseVerified:true});this.concurrencyWarning=`Muse ${id} đang dùng một cuộc trò chuyện. Studio gửi nhóm kế tiếp khi ô soạn sẵn sàng.`;return {...result,preferredConcurrency:count,concurrencyWarning:this.concurrencyWarning}}catch(sharedError){if(signal.aborted)throw sharedError;}
      }
      await this.driver(id).setConcurrency(1,signal,{reuseVerified:true});
      return {executionConcurrency:1,preferredConcurrency:count,concurrencyWarning:this.fallback(id,error,count),serialFallback:true,message:this.fallbacks.get(id)};
    }
  }
  async checkComposer(signal,id=1) { return this.driver(id).checkComposer(signal); }
  async closeAccount(id) { if (this.usage.has(id)) throw fail('MUSE_CHAT_BUSY','Tài khoản này đang có tác vụ.'); await this.driver(id).close(); }
  async close() { this.shutdown.abort();for(const rows of this.waiters.values())for(const row of [...rows])row.cancel();await Promise.allSettled([...this.drivers.values()].map(driver=>driver.close())); }
  async reopenLogin() { return this.driver(this.selectedId).reopenLogin(); }
  async openEmailLink(link) { return this.driver(this.selectedId).openEmailLink(link); }
  async checkSavedSessions(ids, signal) {
    if(!Array.isArray(ids)||!ids.length||ids.length>MAX_ACCOUNTS||new Set(ids).size!==ids.length)throw fail('ACCOUNT_LIST_INVALID','Chọn các hồ sơ Muse cần kiểm tra.',400);
    for(const id of ids)this.validateId(id);
    const saved=ids.filter(id=>this.drivers.get(id)?.account(1).authenticated||this.persistenceStatus?.(id)?.hasSession);
    let next=0,checked=0,verified=0;
    this.restoring=true;
    try{
      await Promise.all(Array.from({length:Math.min(3,saved.length)},async()=>{
        while(next<saved.length&&!signal.aborted){
          const id=saved[next++],driver=this.driver(id),wasActive=Boolean(driver.active);
          try{
            await this.connect(id,{show:false});
            if(driver.account(1).authenticated)verified++;
          }catch{
            Object.assign(driver.account(1),{authenticated:false,sessionAuthenticated:false,composerReady:false,state:'check_failed'});
          }finally{
            if(!wasActive){
              const account=driver.account(1),state=account.state;
              await driver.close();
              if(!account.authenticated)account.state=state;
            }
            checked++;
          }
        }
      }));
      signal.throwIfAborted();
    }finally{this.restoring=false;}
    return {checked,verified,skipped:ids.length-checked};
  }
  validateLabels(labels,{allowUnassigned=false}={}) {
    if (!Array.isArray(labels) || !labels.length || labels.length>MAX_ACCOUNTS) throw fail('ACCOUNT_LIST_INVALID','Nhập 1–500 email hoặc tên quản lý, mỗi dòng một tên.',400);
    const names=new Set();
    const values=labels.map(label=>{
      if(allowUnassigned&&label===null)return null;
      if(typeof label!=='string' || !label.trim() || label.length>120 || (label.includes('@')&&!/^(?:[^@\s,]+\s+)*[^@\s,]+@[a-z0-9.-]+$/i.test(label.trim())) || /[\r\n\t|;:\x00-\x1f]/.test(label)){
        throw fail('ACCOUNT_LIST_INVALID','Mỗi dòng cần một email hoặc tên quản lý.',400);
      }
      const value=label.trim();
      const key=value.toLowerCase();
      if(names.has(key))throw fail('ACCOUNT_LIST_INVALID','Danh sách có tên hoặc email trùng nhau.',400);
      names.add(key);
      return value;
    });
    return values;
  }
  async importLabels(labels,accountIds) {
    let values=this.validateLabels(labels);
    if(accountIds!==undefined){
      if(!Array.isArray(accountIds)||accountIds.length!==values.length||new Set(accountIds).size!==accountIds.length){
        throw fail('ACCOUNT_LIST_INVALID','Chọn một hồ sơ riêng cho mỗi tên cần gán.',400);
      }
      for(const id of accountIds)this.validateId(id);
      const next=Array.from({length:Math.max(this.labels.length,...accountIds)},(_,index)=>this.labels[index]??null);
      accountIds.forEach((id,index)=>{next[id-1]=values[index];});
      values=this.validateLabels(next,{allowUnassigned:true});
    }
    await mkdir(this.profileRoot,{recursive:true,mode:0o700});
    const file=path.join(this.profileRoot,'account-labels.json');
    await writeFile(file+'.tmp',JSON.stringify(values),{mode:0o600}); await rename(file+'.tmp',file);
    this.labels=values;
    const accounts=this.snapshot();
    this.onLabelsChanged?.(accounts);
    return accounts;
  }
  canAcquire(id,data){
    const usage=this.usage.get(id);
    if(!usage)return true;
    // Recovery shares a read-only session. Keep it separate from rendering
    // on the same account, where a native viewer could obstruct the composer.
    const recovering=Boolean(data.recovering);
    const capacity=recovering?MAX_ACCOUNT_LANES:Math.min(MAX_ACCOUNT_LANES,this.driver(id).maxConcurrency||1);
    return !usage.exclusive&&!data.exclusive&&usage.recovering===recovering&&usage.count<capacity;
  }
  reserve(id,data){
    this.usage.set(id,{count:(this.usage.get(id)?.count||0)+1,exclusive:Boolean(data.exclusive),recovering:Boolean(data.recovering)});
  }
  acquire(id,data,signal){
    signal.throwIfAborted();
    const release=()=>{const current=this.usage.get(id);if(current?.count>1)current.count--;else this.usage.delete(id);this.pump(id)};
    if(!this.waiters.get(id)?.length&&this.canAcquire(id,data)){this.reserve(id,data);return release;}
    if((this.waiters.get(id)?.length||0)>=MAX_SLOTS)throw fail('MUSE_CONCURRENCY_LIMIT','Hàng chờ tài khoản đã có 500 ô.',429);
    return new Promise((resolve,reject)=>{
      const rows=this.waiters.get(id)||[];this.waiters.set(id,rows);
      const row={data,createdAt:Date.now(),start:()=>{signal.removeEventListener('abort',row.cancel);resolve(release)},cancel:()=>{const index=rows.indexOf(row);if(index>=0)rows.splice(index,1);signal.removeEventListener('abort',row.cancel);reject(signal.reason||fail('ABORTED','Đã đóng hàng chờ.'));if(!rows.length)this.waiters.delete(id)}};
      signal.addEventListener('abort',row.cancel,{once:true});rows.push(row);
      rows.sort((a,b)=>a.data.batchId===b.data.batchId?(a.data.sceneId||0)-(b.data.sceneId||0):a.createdAt-b.createdAt);this.pump(id);
    });
  }
  pump(id){
    const rows=this.waiters.get(id);
    while(rows?.length&&this.canAcquire(id,rows[0].data)){
      const row=rows.shift();
      this.reserve(id,row.data);
      row.start();
    }
    if(!rows?.length)this.waiters.delete(id);
  }
  async runSlot(driver,method,data,signal){
    this.runningSlots.set(driver,[data.accountId,driver]);
    try{
      if(method!=='recoverMedia')await this.driver(data.accountId).releaseSlotPage?.();
      return await driver[method]({...data,accountId:1,singleLane:true,submissionGroup:undefined},signal);
    }finally{
      this.runningSlots.delete(driver);
      await driver.close();
    }
  }
  async generate(method,data,signal) {
    signal=AbortSignal.any([signal,this.shutdown.signal]);signal.throwIfAborted();
    const id=data.accountId;this.validateId(id);
    const quotaKey=method==='generateVideo'&&data.batchId?`${id}:${data.batchId}`:null;
    const beforeCompose=()=>{
      if(quotaKey&&this.videoQuotaBatches.has(quotaKey)){
        if(this.videoQuotaBatches.get(quotaKey)==='MUSE_VIDEO_LIMIT')throw fail('MUSE_VIDEO_LIMIT_QUEUED','Muse báo hết lượt tạo video. Ô này chưa gửi.',429);
        throw fail(VIDEO_WEEKLY_LIMIT_QUEUED,'Muse đã báo hết hạn mức video 7 ngày. Ô này chưa gửi.',429);
      }
    };
    const onVideoQuota=(code=VIDEO_WEEKLY_LIMIT)=>{
      if(!quotaKey)return;
      this.videoQuotaBatches.set(quotaKey,code);
      while(this.videoQuotaBatches.size>MAX_ACCOUNTS)this.videoQuotaBatches.delete(this.videoQuotaBatches.keys().next().value);
    };
    beforeCompose();
    const task=quotaKey?{...data,beforeCompose,onVideoQuota}:data;
    let retried=false;const request={...data,exclusive:method==='generateText'&&this.driver(id).parallelStrategy==='shared-conversation'};let lease=this.acquire(id,request,signal);
    for(;;){
      const release=typeof lease==='function'?lease:await lease;let retry;
      try{
        beforeCompose();
        const serial=this.fallbacks.has(id)||this.driver(id).maxConcurrency===1;
        if(this.fallbacks.has(id))await this.driver(id).closePreparedPages?.();
        const slot=this.slotDriver?.(id,data.sceneId);
        const result=slot?await this.runSlot(slot,method,task,signal):await this.driver(id)[method]({...task,accountId:1,singleLane:serial||this.driver(id).parallelStrategy==='shared-conversation',submissionGroup:serial?undefined:data.submissionGroup},signal);
        if(method==='generateImage')this.rememberImage(data,result);
        return result;
      }catch(error){
        if(signal.aborted)throw error;
        if(/^MUSE_VIDEO_(?:WEEKLY_)?LIMIT:/.test(error.message))onVideoQuota(error.message.split(':')[0]);
        if(error.parallelFailure){this.fallback(id,error);}
        if(!retried&&error.parallelFailure&&(error.notSubmitted===true||error.safeSerialRetry===true)){
          retried=true;retry=this.acquire(id,request,signal);if(typeof retry!=='function')retry.catch(()=>{});
        }else throw error;
      }finally{release()}
      lease=retry;
    }
  }
  generateImage(data,signal) { return this.generate('generateImage',data,signal); }
  generateVideo(data,signal) { return this.generate('generateVideo',data,signal); }
  generateText(data,signal) { return this.generate('generateText',data,signal); }
  async recoverMedia(data,signal){
    signal=AbortSignal.any([signal,this.shutdown.signal]);signal.throwIfAborted();this.validateId(data.accountId);
    const release=await this.acquire(data.accountId,{...data,recovering:true},signal);
    try{
      const slot=this.slotDriver?.(data.accountId,data.sceneId);
      if(slot)return await this.runSlot(slot,'recoverMedia',data,signal);
      return await this.driver(data.accountId).recoverMedia({...data,accountId:1},signal)}finally{release()}
  }
}
