import {test} from 'node:test';import assert from 'node:assert/strict';
import {mkdtemp,rm,writeFile} from 'node:fs/promises';import path from 'node:path';import os from 'node:os';
import {MuseAccounts} from '../muse-accounts.mjs';
test('assigning labels updates only the target profiles and persists across reloads',async()=>{
 const root=await mkdtemp(path.join(os.tmpdir(),'muse-selected-labels-'));
 const pool=new MuseAccounts({profileRoot:root});
 try{
  await pool.importLabels(['First profile','Old label','Third profile']);
  await pool.importLabels(['first@example.invalid','second@other.example.invalid'],[2,500]);
  for(const ids of [[1,1],[0,2],[1],null]){
   await assert.rejects(pool.importLabels(['New label','Another label'],ids),/ACCOUNT_(LIST_)?INVALID/);
  }
  await assert.rejects(pool.importLabels(['Third profile'],[2]),/ACCOUNT_LIST_INVALID/);
  await assert.rejects(pool.importLabels(['first@example.invalid|discard'],[2]),/ACCOUNT_LIST_INVALID/);
  const reloaded=await new MuseAccounts({profileRoot:root}).load();
  for(const accounts of [pool.snapshot(),reloaded.snapshot()]){
   assert.deepEqual(accounts.slice(0,4).map(account=>account.label),['First profile','first@example.invalid','Third profile','Muse 04']);
   assert.equal(accounts[499].label,'second@other.example.invalid');
  }
 }finally{await rm(root,{recursive:true,force:true});}
});
test('ten accounts admit sixty simultaneous jobs, enforce six per account and release a cancelled slot independently',async()=>{
 const root=await mkdtemp(path.join(os.tmpdir(),'muse-pool-'));const pending=new Map();const calls=[];
 const pool=await new MuseAccounts({profileRoot:root,createDriver:id=>({account:()=>({authenticated:true}),maxConcurrency:6,queue:[],progress:()=>[],generateVideo:(data,signal)=>new Promise((resolve,reject)=>{calls.push({id,...data});pending.set(data.sceneId,resolve);signal.addEventListener('abort',()=>reject(signal.reason),{once:true})})})}).load();
 try{
  await pool.importLabels(Array.from({length:40},(_,i)=>`owner${i+1}@example.invalid`));assert.equal(pool.snapshot().length,500);
  await assert.rejects(pool.importLabels(['same','SAME']),/ACCOUNT_LIST_INVALID/);await assert.rejects(pool.generateVideo({accountId:501},new AbortController().signal),/ACCOUNT_INVALID/);
  const controls=Array.from({length:60},()=>new AbortController());
  const settled=Promise.allSettled(controls.map((control,i)=>pool.generateVideo({accountId:Math.floor(i/6)+1,accountMode:'multiple',sceneId:i+1,prompt:`video ${i+1}`},control.signal)));
  assert.equal(calls.length,60);assert.equal(pool.usage.size,10);assert.ok(pool.snapshot().slice(0,10).every(a=>a.running===6&&a.executionConcurrency===6));assert.ok(calls.every(c=>c.accountId===1&&!c.singleLane));
  const queuedControl=new AbortController();const queued=pool.generateVideo({accountId:4,sceneId:61,accountMode:'multiple'},queuedControl.signal);assert.equal(pool.snapshot()[3].queued,1);const cancelledQueued=assert.rejects(queued);queuedControl.abort();await cancelledQueued;
  controls[18].abort();await new Promise(resolve=>setImmediate(resolve));assert.equal(pool.usage.get(4).count,5);assert.equal(pool.usage.get(5).count,6);
  const replacement=pool.generateVideo({accountId:4,sceneId:61,accountMode:'multiple'},new AbortController().signal);assert.equal(pool.usage.get(4).count,6);
  for(const [id,resolve] of pending)if(id!==19)resolve({base64:'Zml4dHVyZQ==',mimeType:'video/mp4'});
  const outputs=await settled;await replacement;assert.equal(outputs.filter(x=>x.status==='fulfilled').length,59);assert.equal(outputs[18].status,'rejected');assert.equal(pool.usage.size,0);
 }finally{await rm(root,{recursive:true,force:true})}
});
test('unavailable parallel conversations automatically prepare one lane without losing the requested count',async()=>{
 const root=await mkdtemp(path.join(os.tmpdir(),'muse-fallback-'));const calls=[];
 const driver={maxConcurrency:1,queue:[],account:()=>({authenticated:true}),progress:()=>[],setConcurrency:async count=>{if(count>1)throw new Error('MUSE_PARALLEL_UNVERIFIED: Shared chat only');return {executionConcurrency:1}},generateText:async data=>{calls.push(data);return {text:'ok'}}};const pool=new MuseAccounts({profileRoot:root,createDriver:()=>driver});
 try{
  const prepared=await pool.prepareSingle(new AbortController().signal,6,27);assert.equal(prepared.executionConcurrency,1);assert.equal(prepared.serialFallback,true);assert.equal(calls.length,0);assert.equal((await new MuseAccounts({profileRoot:root}).load()).preferredConcurrency,6);
  await pool.prepareSingle(new AbortController().signal,1,27);assert.equal(pool.concurrencyWarning,'');
  await pool.generateText({accountId:27,accountMode:'multiple'},new AbortController().signal);assert.equal(calls[0].singleLane,true);
  for(const count of [0,11,40,'6'])await assert.rejects(pool.prepareSingle(new AbortController().signal,count,27),/MUSE_CONCURRENCY_INVALID/);
  await writeFile(path.join(root,'single-concurrency.json'),'40');assert.equal((await new MuseAccounts({profileRoot:root}).load()).preferredConcurrency,10);
 }finally{await rm(root,{recursive:true,force:true})}
});
test('concurrent account preparation returns each account own lane count, never the last globally selected account',async()=>{
 const root=await mkdtemp(path.join(os.tmpdir(),'muse-account-lanes-'));const release=new Map(),counts=new Map([[1,1],[2,6],[3,2]]);const pool=new MuseAccounts({profileRoot:root,createDriver:id=>({maxConcurrency:counts.get(id),queue:[],account:()=>({authenticated:true}),progress:()=>[],ensureComposerReady:async()=>new Promise(r=>release.set(id,r))})});
 try{const jobs=[1,2,3].map(id=>pool.prepareSingle(new AbortController().signal,counts.get(id),id));for(const id of [2,1,3])release.get(id)();const results=await Promise.all(jobs);assert.deepEqual(results.map(row=>row.executionConcurrency),[1,6,2]);}finally{await rm(root,{recursive:true,force:true})}
});

test('a weekly video limit stops queued requests for only the affected account and batch',async()=>{
  const calls=[];
  const signal=new AbortController().signal;
  const batchId=crypto.randomUUID();
  const pool=new MuseAccounts({createDriver:id=>({
    maxConcurrency:1,
    close:async()=>{},
    generateVideo:async data=>{
      calls.push([id,data.sceneId]);
      if(data.sceneId===1)throw new Error('MUSE_VIDEO_WEEKLY_LIMIT: Your video limit for the last 7 days has been reached.');
      return 'video';
    },
    generateImage:async()=> 'image',
    recoverMedia:async()=> 'saved clip'
  })});
  try{
    const first=pool.generateVideo({accountId:13,batchId,sceneId:1},signal);
    const queued=pool.generateVideo({accountId:13,batchId,sceneId:2},signal);
    await Promise.all([
      assert.rejects(first,/^Error: MUSE_VIDEO_WEEKLY_LIMIT:/),
      assert.rejects(queued,/^Error: MUSE_VIDEO_WEEKLY_LIMIT_QUEUED:/)
    ]);
    assert.equal(await pool.generateImage({accountId:13,batchId,sceneId:2},signal),'image');
    assert.equal(await pool.recoverMedia({accountId:13,batchId,sceneId:2},signal),'saved clip');
    assert.equal(await pool.generateVideo({accountId:14,batchId,sceneId:3},signal),'video');
    assert.equal(await pool.generateVideo({accountId:13,batchId:crypto.randomUUID(),sceneId:4},signal),'video');
    assert.deepEqual(calls,[[13,1],[14,3],[13,4]]);
  }finally{await pool.close();}
});

test('recovery overlaps other reads but waits for generation on the same account',async()=>{
  const render=Promise.withResolvers();
  const downloads=Promise.withResolvers(),downloadStarted=Promise.withResolvers();
  const reads=[];
  const signal=new AbortController().signal;
  const pool=new MuseAccounts({createDriver:()=>({
    maxConcurrency:1,
    close:async()=>{},
    generateVideo:()=>render.promise,
    recoverMedia:async({sceneId})=>{
      reads.push(sceneId);
      if(reads.length===2)downloadStarted.resolve();
      return downloads.promise;
    }
  })});
  try{
    const generating=pool.generateVideo({accountId:1,sceneId:1},signal);
    const recovering=Promise.all([2,3].map(sceneId=>pool.recoverMedia({accountId:1,sceneId},signal)));
    assert.equal(pool.waiters.get(1).length,2);
    assert.deepEqual(reads,[]);
    render.resolve('first clip');
    assert.equal(await generating,'first clip');
    await downloadStarted.promise;
    assert.deepEqual(reads,[2,3]);
    downloads.resolve('existing clip');
    assert.deepEqual(await recovering,['existing clip','existing clip']);
  }finally{render.resolve();downloads.resolve();await pool.close();}
});

test('the batch session check uses saved sessions and skips an unsigned profile',async()=>{
  const opened=[],closed=[];
  const pool=new MuseAccounts({persistenceStatus:id=>({hasSession:id!==2}),createDriver:id=>{
    const state={authenticated:false};
    return {maxConcurrency:1,account:()=>state,connect:async(_id,options)=>{
      opened.push([id,options.show]);state.authenticated=id===1;
    },close:async()=>{closed.push(id);}};
  }});
  const signal=new AbortController().signal;
  await assert.rejects(pool.checkSavedSessions([1,1],signal),/ACCOUNT_LIST_INVALID/);
  assert.deepEqual(await pool.checkSavedSessions([1,2,3],signal),{checked:2,verified:1,skipped:1});
  assert.deepEqual(opened,[[1,false],[3,false]]);
  assert.deepEqual(closed,[1,3]);
});

import {videoLimitCode} from '../muse-reply.mjs';
test('video quota is specific to explicit exhaustion, not missing files, policy or concurrency',async()=>{
  assert.equal(videoLimitCode('Your video limit for the last 7 days has been reached.'),'MUSE_VIDEO_WEEKLY_LIMIT');
  assert.equal(videoLimitCode('Bạn đã hết lượt tạo video trong tuần này.'),'MUSE_VIDEO_WEEKLY_LIMIT');
  for(const reply of ["You've reached your daily video generation limit.","Bạn đã hết lượt tạo video.","You have no video generations remaining."])
    assert.equal(videoLimitCode(reply),'MUSE_VIDEO_LIMIT');
  for(const reply of ['Too many parallel videos','Video could not be generated','No video source','Your video limit has not been reached','Bạn đã đạt giới hạn tạo video đồng thời'])
    assert.equal(videoLimitCode(reply),null);
  const pool=new MuseAccounts({createDriver:()=>({maxConcurrency:1,close:async()=>{},generateVideo:async()=>{throw Error('MUSE_VIDEO_LIMIT: daily')}})});
  try{
    const task={batchId:crypto.randomUUID(),accountId:1,sceneId:1};
    await assert.rejects(pool.generateVideo(task,new AbortController().signal),/MUSE_VIDEO_LIMIT:/);
    await assert.rejects(pool.generateVideo({...task,sceneId:2},new AbortController().signal),/MUSE_VIDEO_LIMIT_QUEUED:/);
  }finally{await pool.close()}
});
