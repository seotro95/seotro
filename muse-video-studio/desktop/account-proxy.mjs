import {isSlotCount,isAccountId,MAX_SLOTS,MAX_ACCOUNTS} from '../limits.mjs';
const fail=message=>Object.assign(new Error('MUSE_PROXY_INVALID: '+message),{status:400});
export function normalizeProxy(data,previous){
  if(data?.enabled===false)return null;
  if(data?.enabled!==true||typeof data.server!=='string'||data.server.length>512)throw fail('Nhập địa chỉ proxy hợp lệ hoặc tắt proxy.');
  let url;try{url=new URL(data.server.includes('://')?data.server.trim():'http://'+data.server.trim())}catch{throw fail('Dùng dạng http://host:port, https://host:port hoặc socks5://host:port.')}
  if(!['http:','https:','socks5:'].includes(url.protocol)||!url.hostname||url.username||url.password||!['','/'].includes(url.pathname)||url.search||url.hash)throw fail('Địa chỉ proxy không được chứa tài khoản, đường dẫn hoặc tham số.');
  const server=url.origin==='null'?`${url.protocol}//${url.host}`:url.origin;
  const same=previous?.server===server;
  const username=data.username===undefined&&same?previous.username:data.username||'';
  const password=data.password===undefined&&same?previous.password:data.password||'';
  if(typeof username!=='string'||typeof password!=='string'||username.length>512||password.length>1024||/[\r\n\x00]/.test(username+password))throw fail('Tài khoản proxy không hợp lệ.');
  if(url.protocol==='socks5:'&&(username||password))throw fail('Chromium không hỗ trợ SOCKS5 có mật khẩu. Dùng proxy HTTP/HTTPS nếu cần đăng nhập.');
  return {server,username,password};
}
export class AccountProxies {
  constructor({storage,inheritedProxy,sessionForAccount,lookupIP}){this.storage=storage;this.inheritedProxy=inheritedProxy;this.sessionForAccount=sessionForAccount;this.lookupIP=lookupIP;this.configs=new Map();this.sessions=new Map();this.ipStatus=new Map();this.checks=new Map()}
  async load(){
    for(let id=1;id<=MAX_ACCOUNTS;id++){
      const data=await this.storage.read(id,'proxy');
      if(data?.server)this.configs.set(id,normalizeProxy({...data,enabled:true}));
      for(const [scene,value] of Object.entries(data?.slots||{})){
        if(isSlotCount(Number(scene)))this.configs.set(this.key(id,Number(scene)),normalizeProxy({...value,enabled:true}));
      }
    }
    return this;
  }
  key(id,scene){
    if(scene===undefined)return id;
    if(!isSlotCount(scene))throw fail('Số ô không hợp lệ.');
    return id+':'+scene;
  }
  slots(id,map,serialize){
    const entries={};
    for(const [key,value] of map)if(typeof key==='string'&&key.startsWith(id+':'))
      entries[key.split(':')[1]]=serialize(key,value);
    return entries;
  }
  accountStatus(id){
    return {...this.snapshot(id),slots:this.slots(id,this.configs,key=>this.snapshot(key))};
  }
  snapshot(id){const config=this.configs.get(id);return {supported:true,enabled:Boolean(config),server:config?.server||'',hasUsername:Boolean(config?.username),hasPassword:Boolean(config?.password),...this.ipStatus.get(id)}}
  async checkIP(id,signal){
    if(!this.configs.has(id))throw fail('Bật và lưu proxy của tài khoản trước khi kiểm tra IP.');
    if(this.checks.has(id))return this.checks.get(id);
    const config=this.configs.get(id);
    const task=(async()=>{
      this.ipStatus.set(id,{ipState:'checking',exitIP:'',ipError:'',ipCheckedAt:null});
      try{
        const session=this.sessions.get(id)||await this.sessionForAccount?.(id);
        if(!session||!this.lookupIP)throw new Error('Kiểm tra IP proxy cần bản desktop.');
        if(!this.sessions.has(id))await this.apply(id,session);
        const route=await session.resolveProxy('https://api.ipify.org?format=json');
        if(!route||route.split(';').some(value=>value.trim()==='DIRECT'))throw new Error('Proxy đang trả đường đi trực tiếp. Chưa xác nhận IP proxy.');
        const exitIP=await this.lookupIP(session,info=>this.credentials({session},info),signal);
        if(config!==this.configs.get(id))throw new Error('Proxy đã thay đổi trong lúc kiểm tra.');
        this.ipStatus.set(id,{ipState:'ready',exitIP,ipError:'',ipCheckedAt:new Date().toISOString()});
      }catch(error){if(config===this.configs.get(id))this.ipStatus.set(id,{ipState:'error',exitIP:'',ipError:error.message,ipCheckedAt:new Date().toISOString()});}
      return this.snapshot(id);
    })().finally(()=>this.checks.delete(id));this.checks.set(id,task);return task;
  }
  async apply(id,session){
    const server=this.configs.get(id)?.server||this.inheritedProxy;
    await session.setProxy(server?{mode:'fixed_servers',proxyRules:server,proxyBypassRules:'localhost;127.0.0.1'}:{mode:'direct'});
    await session.closeAllConnections();
    this.sessions.set(id,session);
  }
  async configure(id,data){
    await this.commitChanges(Number(String(id).split(':')[0]),new Map([[id,normalizeProxy(data,this.configs.get(id))]]));
    return this.snapshot(id);
  }
  async importBatch(rows){
    if(!Array.isArray(rows)||!isSlotCount(rows.length))throw fail('Chọn từ 1 đến '+MAX_SLOTS+' hồ sơ hoặc ô.');
    const groups=new Map(),seen=new Set();
    // Validate every destination and credential before writing the first vault.
    for(const row of rows){
      if(!isAccountId(row?.accountId))throw fail('Tài khoản không hợp lệ.');
      const key=this.key(row.accountId,row.proxyScene);
      const destination=row.proxyScene===undefined?key:'slot:'+row.proxyScene;
      if(seen.has(destination))throw fail('Hồ sơ hoặc ô bị trùng.');
      seen.add(destination);
      if(!groups.has(row.accountId))groups.set(row.accountId,new Map());
      groups.get(row.accountId).set(key,normalizeProxy({...row.proxy,enabled:true}));
    }
    for(const [id,changes] of groups)await this.commitChanges(id,changes);
    return [...groups.values()].flatMap(group=>[...group.keys()]);
  }
  async commitChanges(account,changes){
    await Promise.all([...changes.keys()].map(key=>this.checks.get(key)));
    const next=new Map(this.configs);
    for(const [key,config] of changes){
      if(config)next.set(key,config);else next.delete(key);
    }
    const slots=this.slots(account,next,(_,value)=>value);
    await this.storage.write(account,'proxy',{...(next.get(account)||{enabled:false}),slots});
    this.configs=next;
    for(const key of changes.keys()){
      this.ipStatus.delete(key);
      const session=this.sessions.get(key);
      if(session){
        await session.clearAuthCache?.();
        await this.apply(key,session);
      }
    }
  }
  credentials(contents,info){
    if(!info.isProxy)return null;
    const entry=[...this.sessions].find(([,session])=>session===contents?.session);const config=entry&&this.configs.get(entry[0]);
    if(!config||!config.username)return null;
    const url=new URL(config.server);const port=Number(url.port||(url.protocol==='https:'?443:1080));
    if(info.host!==url.hostname||Number(info.port)!==(url.protocol==='http:'&&!url.port?80:port))return null;
    return {username:config.username,password:config.password};
  }
}
