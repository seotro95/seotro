import{test}from'node:test';import assert from'node:assert/strict';import{ChatBatches}from'../chat-batches.mjs';
test('cancelling a collected scene does not poison later scenes in the same cohort',async()=>{
 const calls=[];const batches=new ChatBatches(async rows=>{calls.push(rows.map(row=>row.sceneId));rows.forEach(row=>row.resolve(row.sceneId))},{limit:()=>2,collectMs:5});
 const first=new AbortController();const options={prompt:'A river',output:'video',submissionGroup:{id:'same-cohort',size:2},onStage:()=>{}};const removed=assert.rejects(batches.add({...options,sceneId:1,signal:first.signal}));first.abort();await removed;const rows=await Promise.all([2,3].map(sceneId=>batches.add({...options,sceneId,signal:new AbortController().signal})));assert.deepEqual(rows,[2,3]);assert.deepEqual(calls,[[2,3]]);batches.cancelAll();assert.equal(batches.groups.size,0);
});

test('an explicit six-scene wave releases all reference groups as soon as six scenes arrive',async()=>{
 const groups=[];
 const queue=new ChatBatches(async rows=>{
  groups.push(rows.map(row=>row.sceneId));
  for(const row of rows)row.resolve(row.sceneId);
 },{limit:()=>6});
 const controller=new AbortController();
 const submissionGroup={id:'one-wave',size:6};
 const results=[1,2,3,4,5,6].map(sceneId=>queue.add({
  sceneId,output:'video',submissionGroup,signal:controller.signal,
  image:{base64:Buffer.from(String(Math.ceil(sceneId/2))).toString('base64')}
 }));
 try{
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(groups,[[1,2],[3,4],[5,6]]);
  assert.deepEqual(await Promise.all(results),[1,2,3,4,5,6]);
 }finally{
  queue.cancelAll();await Promise.allSettled(results);
 }
});
