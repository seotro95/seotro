import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
import os from 'node:os';
import {_electron} from 'playwright-core';
import {createMuseFixture} from './fixtures/muse.mjs';

const require=createRequire(import.meta.url);
const root=fileURLToPath(new URL('..',import.meta.url));
const image=await readFile(path.join(root,'public/demo-image.png'));
const clip=await readFile(path.join(root,'public/demo.mp4'));
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(fn){
  const end=Date.now()+60000;
  while(!await fn()){
    if(Date.now()>end)throw new Error('Studio or the test account did not open');
    await wait(40);
  }
}

test('six image-to-video slots create and recover in parallel, with distinct and synchronized character inputs',{timeout:240000},async()=>{
  const profile=await mkdtemp(path.join(os.tmpdir(),'muse-attachment-batch-'));
  const fixture=createMuseFixture({image,clip});
  Object.assign(fixture.state,{
    behavior:'video',newChat:false,uniqueVideos:true,persistComposerAttachment:true,richComposer:true,reflowComposerText:true,
    omitAttribution:true,labelReplies:true,separateCaptions:true,labelOnly:true,
    labelBeforeMedia:true,backgroundGeneration:true,omitBackgroundAcknowledgement:true,lazyVideo:true
  });
  await new Promise(resolve=>fixture.server.listen(0,'127.0.0.1',resolve));
  const service=`http://127.0.0.1:${fixture.server.address().port}/`;
  let desktop;
  try{
    const portable=process.env.MUSE_PORTABLE_EXECUTABLE;
    desktop=await _electron.launch({
      executablePath:portable||require('electron'),
      args:[
        ...(process.env.MUSE_ELECTRON_HEADLESS==='1'?['--ozone-platform=headless','--disable-gpu']:[]),
        ...(process.env.MUSE_ELECTRON_TEST_NO_SANDBOX==='1'?['--no-sandbox']:[]),
        ...(portable?[]:[path.join(root,'desktop/main.mjs')])
      ],
      env:{...process.env,MUSE_DESKTOP_TEST:'1',MUSE_FIXTURE_URL:service,MUSE_DESKTOP_DATA:profile,MUSE_TRANSPORT:'browser',PORT:'0'},
      timeout:30000
    });
    await desktop.firstWindow();
    let studio,login,shell;
    await until(()=>{
      const pages=desktop.context().pages();
      studio=pages.find(page=>/^http:\/\/127\.0\.0\.1:/.test(page.url())&&!page.url().startsWith(service));
      shell=pages.find(page=>page.url().endsWith('/desktop/shell.html'));
      return studio&&shell;
    });
    await studio.getByRole('button',{name:'Đăng nhập Muse trong tool',exact:true}).click();
    await until(()=>login=desktop.context().pages().find(page=>page.url()===service));
    await login.getByRole('button',{name:'Fixture login',exact:true}).click();
    const checked=studio.waitForResponse(response=>response.url().endsWith('/api/account/check'));
    await shell.getByRole('button',{name:'← Về Studio',exact:true}).click();
    assert.equal((await(await checked).json()).accounts[0].authenticated,true);

    const send=(endpoint,data)=>studio.evaluate(({endpoint,data})=>
      window.museTransport.request(crypto.randomUUID(),endpoint,data),{endpoint,data});
    const prepare=async count=>{
      const prepared=await studio.evaluate(concurrency=>fetch('/api/account/prepare',{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accountId:1,concurrency})
      }).then(response=>response.json()),count);
      assert.equal(prepared.executionConcurrency,count,JSON.stringify(prepared));
    };
    const frames=tag=>Buffer.concat([image,Buffer.from([tag])]).toString('base64');
    const jobs=(prefix,firstId,tagFor)=>Array.from({length:6},(_,i)=>({
      accountId:1,sceneId:firstId+i,prompt:`${prefix} frame ${i+1}`,
      model:'Omni 1.1 Flash',duration:4,aspectRatio:'16:9',resolution:'360p',
      characterLock:false,sourceMode:'image',image:{mimeType:'image/png',imageBytes:frames(tagFor(i))}
    }));
    const verify=(body,data,tag)=>{
      assert.equal(body.ok,true,`Scene ${data.sceneId}: ${body.body.error}`);
      assert.equal(body.body.mimeType,'video/mp4');
      const request=fixture.state.submitted.find(row=>row.prompt.includes(data.prompt));
      assert.ok(request,`No Muse request for scene ${data.sceneId}`);
      assert.equal(request.attached,1);
      assert.equal(request.attachmentTag,tag);
      const bytes=Buffer.from(body.body.base64,'base64');
      assert.equal(bytes.readUInt32BE(bytes.length-4),request.id);
    };

    await prepare(1);
    const serial=jobs('Serial',1,i=>101+i);
    const serialBatch=crypto.randomUUID();
    const serialResults=await Promise.all(serial.map(data=>send('/api/video',{...data,batchId:serialBatch})));
    serialResults.forEach((result,i)=>verify(result,serial[i],101+i));
    assert.equal(fixture.state.chatMessages.length,6,'A queued scene must submit once');
    assert.equal(await login.evaluate(()=>window.fixtureRemovedAttachments),5);

    await prepare(6);
    const grouped=jobs('Grouped',7,i=>201+Math.floor(i/2));
    const groupId=crypto.randomUUID();
    const groupKeys=Array.from({length:3},()=>crypto.randomUUID());
    const groupResults=await Promise.all(grouped.map((data,index)=>send('/api/video',{
      ...data,batchId:groupId,submissionGroup:{id:groupKeys[Math.floor(index/2)],size:2}
    })));
    groupResults.forEach((result,i)=>verify(result,grouped[i],201+Math.floor(i/2)));
    assert.equal(fixture.state.submitted.length,12);
    assert.equal(fixture.state.chatMessages.length,9,'Two slots that share an image use one Muse prompt');
    assert.equal(await login.evaluate(()=>window.fixtureRemovedAttachments),8);

    // Manual composer images are outside the cleanup scope even when they
    // have the same markup as a preview uploaded by Studio.
    await login.getByRole('button',{name:'Remove attachment',exact:true}).click();
    await login.locator('#fixture-composer input[type="file"]').setInputFiles({
      name:'manual-draft.png',mimeType:'image/png',buffer:image
    });
    await login.locator('#attachments img').waitFor();
    const before=await login.locator('#attachments img').getAttribute('src');
    const textWhileDraft=await send('/api/text',{
      accountId:1,sceneId:13,batchId:crypto.randomUUID(),prompt:'Keep this unsent manual attachment.'
    });
    assert.equal(textWhileDraft.ok,false);
    assert.match(textWhileDraft.body.error,/MUSE_DRAFT_EXISTS/);
    assert.equal(await login.locator('#attachments img').getAttribute('src'),before);
    assert.equal(fixture.state.submitted.length,12);

    await login.getByRole('button',{name:'Remove attachment',exact:true}).click();
    const composer=login.locator('#fixture-editor');
    const manualDraft='Keep this unfinished draft.';
    await composer.fill(manualDraft);
    const beforeDraft=await composer.textContent();
    const resultWithDraft=await send('/api/video',{...grouped[0],batchId:crypto.randomUUID()});
    assert.equal(resultWithDraft.ok,false);
    assert.match(resultWithDraft.body.error,/MUSE_DRAFT_EXISTS/);
    assert.equal(await composer.textContent(),beforeDraft);
    assert.equal(fixture.state.submitted.length,12);
    await composer.fill('');
    await studio.evaluate(()=>localStorage.setItem('muse-workstation-v1',JSON.stringify({
      version:1,settings:{slotCount:6,requestedConcurrency:1,accountMode:'single',accountPlanMode:'expanded',videoInput:'image'},
      scenes:Array.from({length:6},(_,index)=>({prompt:`Overlapping scene ${index+1}.\n\n“She dances.” Cáfé và 🌄.`,enabled:true}))
    })));
    await studio.reload();
    const scenes=Array.from({length:6},(_,index)=>studio.getByTestId(`scene-${index+1}`));
    const chooser=studio.waitForEvent('filechooser');
    await studio.getByRole('button',{name:'Nhập ảnh hàng loạt',exact:true}).click();
    await (await chooser).setFiles(scenes.map((_,index)=>({
      name:`unique-frame-${index+1}.png`,mimeType:'image/png',buffer:Buffer.concat([image,Buffer.from([31+index])])
    })).reverse());
    for(const [index,scene] of scenes.entries()){
      await scene.getByText(`unique-frame-${index+1}.png`,{exact:true}).waitFor();
    }
    // The fixture reopens its input without a status caption and holds each
    // clip. All six must arrive first, each with different reference bytes.
    fixture.state.hold=true;
    await studio.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await until(()=>fixture.state.pending.size===6);
    assert.equal(fixture.state.submitted.length,18);
    const shared=fixture.state.submitted.slice(12);
    assert.deepEqual(shared.map(request=>request.attachmentTag),[31,32,33,34,35,36]);
    assert.ok(shared.every(request=>request.prompt.includes('\n\n“She dances.” Cáfé và 🌄.')));
    for(const release of [...fixture.state.pending.values()].reverse())release();
    for(const [index,scene] of scenes.entries()){
      const video=scene.locator('.video-preview video');
      await video.waitFor();
      const clipId=await video.evaluate(async player=>{
        const bytes=await(await fetch(player.src)).arrayBuffer();
        return new DataView(bytes).getUint32(bytes.byteLength-4);
      });
      const request=fixture.state.submitted.find(value=>value.prompt.includes(`Overlapping scene ${index+1}.`));
      assert.equal(clipId,request?.id);
    }
    assert.equal(fixture.state.submitted.length,18);

    await prepare(1);
    const recoveryBatch=crypto.randomUUID();
    const sourcePrompts=await Promise.all(scenes.map((scene,index)=>scene.getByLabel(`Kịch bản cảnh ${index+1}`,{exact:true}).inputValue()));
    const reads=new Set();
    let releaseTransfers;
    const holdTransfers=new Promise(resolve=>releaseTransfers=resolve);
    fixture.state.beforeVideoAsset=async url=>{
      reads.add(url);
      await holdTransfers;
    };
    const recovery=Promise.all(sourcePrompts.map((prompt,index)=>send('/api/media/recover',{
      accountId:1,sceneId:index+1,batchId:recoveryBatch,prompt,output:'video',
      model:'Omni 1.1 Flash',duration:4,aspectRatio:'16:9',resolution:'360p'
    })));
    recovery.catch(()=>{});
    try{await until(()=>reads.size===6);}
    finally{fixture.state.beforeVideoAsset=undefined;releaseTransfers();}
    for(const [index,result] of (await recovery).entries()){
      assert.equal(result.ok,true,JSON.stringify(result.body.error));
      const bytes=Buffer.from(result.body.base64,'base64');
      assert.equal(bytes.readUInt32BE(bytes.length-4),shared[index].id);
    }
    assert.equal(fixture.state.submitted.length,18,'Recovery sends zero prompts');

    // Move from a shared workspace to a provider that exposes independent
    // conversations. The next render must upgrade rather than retain the
    // earlier shared fallback. No output is released until all six arrive.
    fixture.state.newChat=true;
    fixture.state.chatRoutes=true;
    fixture.state.sharedHistory=true;
    await login.reload();
    for(const [index,scene] of scenes.entries()){
      await scene.getByLabel(`Kịch bản cảnh ${index+1}`,{exact:true}).fill(`Parallel scene ${index+1}.`);
    }
    await studio.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await until(()=>fixture.state.pending.size===6);
    const parallel=fixture.state.submitted.slice(18);
    assert.equal(parallel.length,6);
    assert.equal(new Set(parallel.map(request=>request.path)).size,6,'Six requests use six separate Muse chats');
    assert.deepEqual(parallel.map(request=>request.attachmentTag).sort((a,b)=>a-b),[31,32,33,34,35,36]);
    for(const release of [...fixture.state.pending.values()].reverse())release();
    for(const [index,scene] of scenes.entries()){
      const video=scene.locator('.video-preview video');
      await video.waitFor();
      const clipId=await video.evaluate(async player=>{
        const bytes=await(await fetch(player.src)).arrayBuffer();
        return new DataView(bytes).getUint32(bytes.byteLength-4);
      });
      assert.equal(clipId,parallel.find(value=>value.prompt.includes(`Parallel scene ${index+1}.`))?.id);
    }
    assert.equal(fixture.state.submitted.length,24);

    // A finished weekly-limit reply leaves future composer turns unsent.
    Object.assign(fixture.state,{
      newChat:false,chatRoutes:false,sharedHistory:false,backgroundGeneration:false,
      hold:false,behavior:'reply',
      replyText:'The video could not be generated. Your video limit for the last 7 days has been reached. Please try again later.'
    });
    await login.reload();
    for(const [index,scene] of scenes.entries()){
      await scene.getByLabel(`Kịch bản cảnh ${index+1}`,{exact:true}).fill(`Quota scene ${index+1}.`);
    }
    await studio.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await scenes[0].getByText(/Muse báo tài khoản đã hết hạn mức tạo video/).waitFor();
    for(const [index,scene] of scenes.slice(1).entries()){
      await scene.getByText(/^Ô này chưa gửi\. Muse báo tài khoản đã hết hạn mức tạo video/).waitFor();
      assert.equal(await scene.getByLabel(`Kịch bản cảnh ${index+2}`,{exact:true}).inputValue(),`Quota scene ${index+2}.`);
    }
    assert.equal(fixture.state.submitted.length,25);
    for(const scene of scenes)await scene.locator('strong.red').filter({hasText:'Hết lượt video (7 ngày)'}).waitFor();
    Object.assign(fixture.state,{behavior:'video',backgroundGeneration:true,hold:true});
    await login.reload();
    await studio.getByLabel('Ô đang chỉnh',{exact:true}).selectOption('1');
    await studio.getByRole('button',{name:'Đồng bộ prompt và ảnh: TẮT',exact:true}).click();
    for(const [index,scene] of scenes.entries()){
      assert.equal(await scene.getByLabel(`Kịch bản cảnh ${index+1}`,{exact:true}).inputValue(),'Quota scene 1.');
      await scene.getByText('unique-frame-1.png',{exact:true}).waitFor();
    }
    const previousMessages=fixture.state.chatMessages.length;
    await studio.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await until(()=>fixture.state.pending.size===6);
    assert.equal(fixture.state.chatMessages.length,previousMessages+1,'Six synchronized slots share one submitted message');
    assert.ok(fixture.state.submitted.slice(25).every(request=>request.attachmentTag===31&&request.attached===1));
    fixture.releaseAll();
    for(const scene of scenes)await scene.locator('.video-preview video').waitFor();
    await studio.locator('.scene-card strong.red').filter({hasText:'Hết lượt video'}).first().waitFor({state:'detached'});
  }finally{
    fixture.releaseAll();
    await desktop?.close();
    fixture.server.closeAllConnections();
    await new Promise(resolve=>fixture.server.close(resolve));
    await rm(profile,{recursive:true,force:true});
  }
});
