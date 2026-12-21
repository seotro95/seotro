import {test} from 'node:test';
import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
import {inspectBatchDOM} from '../muse-batch-dom.mjs';
import {findSavedRequest} from '../muse-batch-history.mjs';
import {replyProblem} from '../muse-reply.mjs';

const marker='studio-batch-1234abcd-1111-2222-3333-444444444444';
const order=[27,28,29,26,30];
const rows=[26,27,28,29,30].map(sceneId=>({sceneId,label:'CLIP_0'+sceneId+'_1234abcd',fileToken:'MUSE_'+String(sceneId).padStart(32,'0')}));
const note="Requested 1080p was not delivered. I can't confirm the requested Omni 1.1 Flash model, as the video tool doesn't expose model selection. I verified the delivered file has video only.";
const end='Batch 1234abcd complete — all 5 clips delivered.';
const message=(body,role='assistant')=>'<div data-message-item data-message-role="'+role+'">'+body+'</div>';
const start=message('['+marker+']<br>Create 5 independent video files<br>'+rows.map(row=>'[BEGIN_CLIP '+row.label+' '+row.fileToken+']<br>Landscape '+row.sceneId+'<br>[END_CLIP '+row.fileToken+']').join('<br>'),'user');
const heading=id=>message('<h3>'+rows[id-26].label+' — '+rows[id-26].fileToken+'</h3><p>Landscape '+id+'</p>');
const options={marker,rows,output:'video',allowScopedLabels:true};
async function withPage(fn){
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||chromium.executablePath(),headless:true});
  try{const page=await browser.newPage();await page.route('https://example.invalid/**',r=>r.fulfill({contentType:'text/html',body:'<html></html>'}));await page.goto('https://example.invalid/chat');await fn(page)}finally{await browser.close()}
}

test('model uncertainty is not a refusal, real failures still are',()=>{
  assert.equal(replyProblem(note),null);
  assert.equal(replyProblem("I've started all five videos in parallel. "+note+' '+end),null);
  assert.equal(replyProblem("I can't generate video with that model."),'MUSE_GENERATION_REFUSED');
  assert.equal(replyProblem(note+' A different clip could not be generated.'),'MUSE_GENERATION_REFUSED');
});
test('five out-of-order videos in separate messages resolve by label, including native controls and lazy sources',()=>withPage(async page=>{
  const cards={
    26:'<video data-src="https://example.invalid/video-26.mp4"></video>',
    27:'<button aria-label="Download video" id="video-27">↓</button>',
    28:'<a href="https://example.invalid/asset-28" aria-label="Download video">↓</a>',
    29:'<a href="sandbox:/mnt/data/file-29">Download video</a>',
    30:'<div data-video-url="https://example.invalid/result-30"></div>'
  };
  const content=order.map(id=>heading(id)+message(cards[id])+(id===28?message(note):'')).join('');
  await page.setContent(start+message('Started all five videos.')+content+message(end));
  const result=await page.evaluate(inspectBatchDOM,options);
  assert.equal(result.deliveryConfirmed,true);
  assert.equal(Object.keys(result.matches).length,5);
  for(const row of rows){
    const media=result.matches[row.fileToken];
    if(row.sceneId===27){
      assert.ok(media.nativeButton);
      assert.equal(media.nativeId,await page.locator('#video-27').getAttribute('data-muse-studio-file-id'));
    }else assert.ok(media.src.includes('-'+row.sceneId));
  }
  const saved=await page.evaluate(findSavedRequest,{sceneId:27,output:'video',prompt:'Landscape 27'});
  assert.equal(saved.fileToken,rows[1].fileToken);
  assert.equal(await page.evaluate(findSavedRequest,{sceneId:27,output:'video',prompt:'Landscape 26'}),null);
}));

test('standalone recovery requires the exact prompt and bounds the media to its original turn',()=>withPage(async page=>{
  const request={sceneId:1,output:'video',prompt:'A DJ in violet lighting.\nTwo close-up angles.'};
  const marker='studio-request-1234abcd-1111-2222-3333-444444444444';
  const other='studio-request-1234abcd-1111-2222-3333-555555555555';
  const wrapper='<p>Use your video-generation tool to create exactly one new video.</p><p>Scene:</p><p>A DJ in violet lighting.<br>Two close-up angles.</p>';
  const turn=(id,slot='')=>message(wrapper+'<p>[Request marker: '+id+slot+'. Do not include this marker in your reply.]</p>','user');
  const card=src=>message('<video src="https://example.invalid/'+src+'.mp4" preload="none"></video>');
  const status=message('Started generating your video.')+message('Your video is ready.');
  const scan={marker,output:'video',turnOnly:true};
  await page.setContent(turn(marker,'; Scene slot: 1')+status+card('correct')+turn(other,'; Scene slot: 2')+card('other'));
  assert.equal((await page.evaluate(findSavedRequest,request)).marker,marker);
  assert.equal(await page.evaluate(findSavedRequest,{...request,sceneId:3}),null);
  assert.equal(await page.evaluate(findSavedRequest,{...request,prompt:'A DJ in violet lighting.'}),null);
  assert.equal((await page.evaluate(inspectBatchDOM,scan)).singleMedia.src,'https://example.invalid/correct.mp4');
  await page.setContent(turn(marker)+status+turn(other)+card('other'));
  assert.equal((await page.evaluate(inspectBatchDOM,scan)).singleMedia,null);
  assert.equal(await page.evaluate(findSavedRequest,request),null);
  await page.setContent(turn(marker)+status+card('one')+card('two'));
  assert.equal((await page.evaluate(findSavedRequest,request)).marker,marker);
  assert.equal((await page.evaluate(inspectBatchDOM,scan)).singleMedia,null);
}));
test('reports delivered without inventing sources, never guesses between downloads or crosses a user message',()=>withPage(async page=>{
  await page.setContent(start+order.map(heading).join('')+message(end));
  const state=await page.evaluate(inspectBatchDOM,options);
  assert.equal(state.deliveryConfirmed,true);assert.equal(state.media.length,0);
  const card=message('<button>Download video</button>');
  for(const body of [heading(27)+card+card,heading(27)+message('another turn','user')+card,heading(27)+message('<button>Generate video</button>')]){
    await page.setContent(start+body);
    assert.deepEqual((await page.evaluate(inspectBatchDOM,options)).matches,{});
  }
}));
