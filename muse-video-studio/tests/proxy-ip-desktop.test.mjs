import {test} from 'node:test';import assert from 'node:assert/strict';import http from 'node:http';
import {_electron} from 'playwright-core';import {createRequire} from 'node:module';import {fileURLToPath} from 'node:url';
import {mkdtemp,rm} from 'node:fs/promises';import path from 'node:path';import os from 'node:os';
import {planProxies} from '../src/proxy-import.ts';
const require=createRequire(import.meta.url);
test('Electron keeps each account and slot on its own proxy and reads the exit country without session cookies (fixture)',{timeout:60000},async()=>{
 const seen=[];const servers=[];const root=await mkdtemp(path.join(os.tmpdir(),'muse-proxy-ip-'));let desktop;
 const countries=['VN','JP','GB'];
 const serviceURL='http://muse.fixture.invalid/thread';
 const locationURL='http://ip-check.fixture.invalid/trace';
 try{
  for(const [index,country] of countries.entries()){
   const id=index+1;
   const server=http.createServer((req,res)=>{
    const auth='Basic '+Buffer.from(`user${id}:password${id}`).toString('base64');
    if(req.headers['proxy-authorization']!==auth){res.writeHead(407,{'Proxy-Authenticate':'Basic realm="Fixture"'});res.end();return;}
    seen.push({id,cookie:req.headers.cookie,url:req.url});
    res.writeHead(200,{'Content-Type':'text/plain'});
    res.end(req.url===serviceURL?`Worker ${id}`:`ip=203.0.113.${id}\nloc=${country}\n`);
   });
   await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));servers.push(server);
  }
  desktop=await _electron.launch({executablePath:require('electron'),args:[...(process.env.MUSE_ELECTRON_HEADLESS==='1'?['--ozone-platform=headless']:[]),...(process.env.MUSE_ELECTRON_TEST_NO_SANDBOX==='1'?['--no-sandbox','--disable-gpu']:[]),fileURLToPath(new URL('./fixtures/proxy-ip-app.cjs',import.meta.url)),'--user-data-dir='+root],timeout:30000});await desktop.firstWindow();
  const ports=servers.map(server=>server.address().port);
  const {rows}=planProxies(ports.map((port,index)=>`127.0.0.1:${port}:user${index+1}:password${index+1}`).join('\n'),
    [{accountId:2},{accountId:1,proxyScene:7},{accountId:1}]);
  const outputs=await desktop.evaluate(async({app,BrowserWindow,session,net},{rows,serviceURL,locationURL})=>{
   const {AccountProxies}=await globalThis.accountProxies;
   const {requestProxyIP,requestProxyLocation}=await globalThis.proxyIP;
   const lookup=read=>(accountSession,credentials,signal,url)=>read({
    session:accountSession,request:options=>net.request(options),url,credentials,signal
   });
   const proxies=new AccountProxies({
    storage:{write:async()=>{}},serviceURL,locationURL,
    lookupIP:lookup(requestProxyIP),lookupLocation:lookup(requestProxyLocation)
   });
   app.on('login',(event,contents,_details,info,callback)=>{
    const auth=proxies.credentials(contents,info);
    if(auth){event.preventDefault();callback(auth.username,auth.password);}
   });
   await proxies.importBatch(rows);
   return Promise.all([1,2,'1:7'].map(async id=>{
    const scoped=session.fromPartition(`persist:proxy-ip-${id}`);
    await proxies.apply(id,scoped);
    await scoped.cookies.set({url:locationURL,name:'must-not-leak',value:`cookie-${id}`});
    const {exitIP,exitCountry,ipError}=await proxies.checkIP(id);
    const worker=new BrowserWindow({show:false,webPreferences:{session:scoped,sandbox:true}});
    try{
     await worker.loadURL(serviceURL);
     const content=await worker.webContents.executeJavaScript('document.body.innerText.trim()');
     return {exitIP,exitCountry,content,ipError};
    }finally{worker.destroy();}
   }));
  },{rows,serviceURL,locationURL});
  assert.deepEqual(outputs,countries.map((exitCountry,i)=>({exitIP:`203.0.113.${i+1}`,exitCountry,content:`Worker ${i+1}`,ipError:''})));
  const checks=seen.filter(row=>row.url===locationURL);
  assert.deepEqual(checks.map(row=>row.id).sort(),[1,2,3]);
  assert.ok(checks.every(row=>!row.cookie));
  assert.deepEqual(seen.filter(row=>row.url===serviceURL).map(row=>row.id).sort(),[1,2,3]);
 }finally{await desktop?.close();for(const server of servers){server.closeAllConnections();await new Promise(resolve=>server.close(resolve))}await rm(root,{recursive:true,force:true})}
});
