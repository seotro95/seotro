import {test} from 'node:test';import assert from 'node:assert/strict';
import {EventEmitter} from 'node:events';
import {AccountProxies} from '../desktop/account-proxy.mjs';
import {requestProxyIP,requestProxyLocation} from '../desktop/proxy-ip.mjs';
test('IP checks use the exact configured session, reject DIRECT, clear old IP on edits and never expose credentials',async()=>{
 const sessions=new Map([1,2].map(id=>[id,{id,setProxy:async()=>{},closeAllConnections:async()=>{},resolveProxy:async()=>`PROXY proxy${id}.invalid:8000`}]));
 const calls=[];const manager=new AccountProxies({storage:{read:async()=>null,write:async()=>{}},sessionForAccount:id=>sessions.get(id),lookupIP:async(session,credentials)=>{calls.push(session.id);assert.deepEqual(credentials({isProxy:true,host:`proxy${session.id}.invalid`,port:8000}),{username:`u${session.id}`,password:`secret${session.id}`});return `203.0.113.${session.id}`}});
 for(const id of [1,2])await manager.configure(id,{enabled:true,server:`http://proxy${id}.invalid:8000`,username:`u${id}`,password:`secret${id}`});
 assert.equal((await manager.checkIP(1)).exitIP,'203.0.113.1');assert.equal((await manager.checkIP(2)).exitIP,'203.0.113.2');assert.deepEqual(calls,[1,2]);assert.ok(!JSON.stringify(manager.snapshot(1)).includes('secret1'));
 await manager.configure(1,{enabled:true,server:'http://proxy1.invalid:8000'});assert.equal(manager.snapshot(1).exitIP,undefined);
 sessions.get(1).resolveProxy=async()=> 'DIRECT';const failed=await manager.checkIP(1);assert.equal(failed.ipState,'error');assert.equal(failed.exitIP,'');assert.deepEqual(calls,[1,2]);
 await manager.configure(2,{enabled:false});await assert.rejects(manager.checkIP(2),/Bật và lưu proxy/);
});
test('network IP helper validates IPv4/IPv6, bounds response size, times out and cancels requests',async()=>{
 const run=async(payload,{stall=false,signal,timeoutMs=100,probe=requestProxyIP}={})=>{
  let options;let aborted=false;const request=opts=>{options=opts;const req=new EventEmitter();req.setHeader=()=>{};req.abort=()=>{aborted=true};req.end=()=>{if(stall)return;queueMicrotask(()=>{const res=new EventEmitter();res.statusCode=200;req.emit('response',res);res.emit('data',Buffer.from(payload));res.emit('end')})};return req};
  const promise=probe({session:'account-session',request,signal,timeoutMs});assert.equal(options.session,'account-session');assert.equal(options.useSessionCookies,false);assert.equal(options.credentials,undefined);return {promise,get aborted(){return aborted}};
 };
 assert.equal(await (await run('{"ip":"2001:db8::1"}')).promise,'2001:db8::1');assert.equal(await (await run('{"ip":"203.0.113.7"}')).promise,'203.0.113.7');
 await assert.rejects((await run('{"ip":"not-an-ip"}')).promise,/hợp lệ/);await assert.rejects((await run('a'.repeat(4097))).promise,/quá lớn/);
 const timed=await run('',{stall:true,timeoutMs:5});await assert.rejects(timed.promise,/Hết thời gian/);assert.equal(timed.aborted,true);
 const control=new AbortController();const cancelled=await run('',{stall:true,signal:control.signal});control.abort();await assert.rejects(cancelled.promise,/Đã dừng/);assert.equal(cancelled.aborted,true);
 assert.deepEqual(await (await run('ip=2001:db8::1\r\nloc=JP\r\ncolo=SIN\r\n',{probe:requestProxyLocation})).promise,{exitIP:'2001:db8::1',exitCountry:'JP'});
 assert.deepEqual(await (await run('ip=203.0.113.7\nloc=XX\n',{probe:requestProxyLocation})).promise,{exitIP:'203.0.113.7',exitCountry:''});
 await assert.rejects((await run('ip=no-address\nloc=US\n',{probe:requestProxyLocation})).promise,/hợp lệ/);
});
test('country and IP come from the same proxy response, or report only the fallback IP',async()=>{
 const service='https://muse.example.invalid/';
 let museRoute='HTTPS [2001:db8::4]:443';
 const routes=[];
 const scoped={setProxy:async()=>{},closeAllConnections:async()=>{},resolveProxy:async url=>{
  routes.push(url);
  return url===service?museRoute:'HTTPS [2001:db8::4]:443';
 }};
 const calls=[];
 const manager=new AccountProxies({
  storage:{write:async()=>{}},sessionForAccount:()=>scoped,serviceURL:service,
  lookupLocation:async(session,credentials)=>{
   calls.push('location');
   assert.equal(session,scoped);
   assert.deepEqual(credentials({isProxy:true,host:'2001:db8::4',port:443}),{username:'user',password:'secret'});
   return {exitIP:'198.51.100.6',exitCountry:'KR'};
  },
  lookupIP:async()=>{calls.push('fallback');return '198.51.100.7';}
 });
 await manager.configure(1,{enabled:true,server:'https://[2001:db8::4]:443',username:'user',password:'secret'});
 const located=await manager.checkIP(1);
 assert.equal(located.exitIP,'198.51.100.6');
 assert.equal(located.exitCountry,'KR');
 assert.equal(routes[0],service);
 assert.deepEqual(calls,['location']);

 manager.lookupLocation=async()=>{throw new Error('Unavailable')};
 const fallback=await manager.checkIP(1);
 assert.equal(fallback.ipState,'ready');
 assert.equal(fallback.exitIP,'198.51.100.7');
 assert.equal(fallback.exitCountry,'');
 for(const route of ['DIRECT','HTTPS [2001:db8::4]:443; DIRECT','HTTPS other.invalid:443','PROXY [2001:db8::4]:443']){
  museRoute=route;
  const result=await manager.checkIP(1);
  assert.equal(result.ipState,'error');
  assert.match(result.ipError,/cho Muse/);
 }
 assert.deepEqual(calls,['location','fallback'],'A mismatched Muse route must not trigger an IP request');
});

test('saving a replacement proxy while the session opens makes the replacement win',async()=>{
 const manager=new AccountProxies({storage:{write:async()=>{}}});
 const entered=Promise.withResolvers(),resume=Promise.withResolvers(),writes=[];
 const session={
  setProxy:async({proxyRules})=>{
   writes.push(proxyRules);
   if(writes.length===1){entered.resolve();await resume.promise;}
  },
  clearAuthCache:async()=>{writes.push('clear auth');},
  closeAllConnections:async()=>{}
 };
 await manager.configure(5,{enabled:true,server:'http://old.invalid:8000'});
 const applying=manager.apply(5,session);
 await entered.promise;
 const saving=manager.configure(5,{enabled:true,server:'http://new.invalid:9000'});
 resume.resolve();
 await Promise.all([applying,saving]);
 await manager.apply(5,session);
 assert.deepEqual(writes,['http://old.invalid:8000','http://new.invalid:9000','clear auth']);
});
test('slot credentials, IP state and persistence are isolated by account and scene',async()=>{
 const vault=new Map();
 const options={storage:{read:async id=>vault.get(id),write:async(id,kind,data)=>vault.set(id,data)},
  sessionForAccount:key=>({key,setProxy:async()=>{},closeAllConnections:async()=>{},resolveProxy:async()=>'PROXY test.invalid:9000'}),
  lookupIP:async(s,auth)=>{assert.equal(auth({isProxy:true,host:'test.invalid',port:9000}).username,s.key);return '203.0.113.7'}};
 const manager=new AccountProxies(options);
 for(const key of [1,'1:2','1:3','2:2'])await manager.configure(key,{enabled:true,server:'test.invalid:9000',username:String(key),password:'secret'});
 const loaded=await new AccountProxies(options).load();
 assert.equal((await loaded.checkIP('1:2')).ipState,'ready');
 assert.equal(loaded.accountStatus(1).slots[3].ipState,undefined);
 assert.equal(loaded.accountStatus(2).slots[2].ipState,undefined);
 assert.ok(!JSON.stringify(loaded.accountStatus(1)).includes('secret'));
 await loaded.configure('1:2',{enabled:false});
 assert.equal(loaded.accountStatus(1).slots[2],undefined);
 assert.ok(loaded.snapshot(1).enabled);
 assert.throws(()=>loaded.key(1,501));
});
