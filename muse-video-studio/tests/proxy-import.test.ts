import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parseProxyLine,planProxies} from '../src/proxy-import.ts';
import {AccountProxies} from '../desktop/account-proxy.mjs';

test('proxy inputs preserve credentials and default to HTTP',()=>{
  const expected={server:'http://edge.example.org:41915',username:'demo',password:'p:ss@word'};
  for(const line of ['edge.example.org|41915|demo|p:ss@word','"edge.example.org:41915:demo:p:ss@word"','http://edge.example.org:41915:demo:p:ss@word','demo:p%3Ass%40word@edge.example.org:41915'])
    assert.deepEqual(parseProxyLine(line),expected);
  assert.equal(parseProxyLine('https://guest:sample@localhost:443').username,'guest');
  assert.equal(parseProxyLine('socks5://[::1]:1080').server,'socks5://[::1]:1080');
  for(const bad of ['localhost:0','host:65536','socks5://user:secret@host:80','ftp://host:80','host:80:user','bad:80:u:','host:8080/path'])
    assert.throws(()=>parseProxyLine(bad));
});

test('sort visible slots, keep original line numbers, reject invalid rows without leaking secrets',()=>{
  const targets=[{accountId:1,proxyScene:9},{accountId:8,proxyScene:2},{accountId:8,proxyScene:5}];
  const plan=planProxies('\uFEFF# list\r\n\r\nnode:80:a:demo\r\nnode:90\nnode:91\nextra:81',targets);
  assert.deepEqual(plan.rows.map(r=>[r.line,r.accountId,r.proxyScene]),[[3,8,2],[4,8,5],[5,1,9]]);
  assert.equal(plan.count,4);
  const bad=planProxies('host:0:user:sensitive\nsecond:81',targets);
  assert.match(bad.errors[0],/Dòng 1/);
  assert.ok(!bad.errors[0].includes('sensitive'));
  assert.equal(bad.rows[0].proxyScene,5);
});

test('save once per account, keep defaults and untouched slots, reject an invalid batch before writing',async()=>{
  const store=new Map();let writes=0;
  const storage={read:async(id:number)=>store.get(id),write:async(id:number,_kind:string,data:unknown)=>{store.set(id,data);writes++}};
  const proxies=new AccountProxies({storage});
  await proxies.configure(1,{enabled:true,server:'http://default:8080'});
  await proxies.configure('1:8',{enabled:true,server:'http://other:81'});
  const targets=[{accountId:1,proxyScene:1},{accountId:1,proxyScene:2},{accountId:3,proxyScene:3}];
  const {rows}=planProxies('first:9100:demo:secret\nsecond:9200\nthird:9300',targets);
  await assert.rejects(proxies.importSlots([...rows,{...rows[0],proxyScene:4,proxy:{server:'file:///invalid'}}]));
  await assert.rejects(proxies.importSlots([...rows,rows[0]]));
  assert.equal(writes,2);
  assert.deepEqual(await proxies.importSlots(rows),['1:1','1:2','3:3']);
  assert.equal(writes,4);
  const loaded=await new AccountProxies({storage}).load();
  assert.equal(loaded.snapshot(1).server,'http://default:8080');
  assert.equal(loaded.snapshot('1:8').server,'http://other:81');
  assert.equal(loaded.snapshot('1:1').hasPassword,true);
  assert.ok(!JSON.stringify(loaded.accountStatus(1)).includes('secret'));
  assert.equal(loaded.snapshot('3:3').server,'http://third:9300');
});
