import{test}from'node:test';import{createHash}from'node:crypto';import assert from'node:assert/strict';import{createRequire}from'node:module';import{readFile,mkdtemp,rm,mkdir,readdir}from'node:fs/promises';import{fileURLToPath}from'node:url';import path from'node:path';import os from'node:os';import{_electron}from'playwright-core';import{createMuseFixture}from'./fixtures/muse.mjs';
const require=createRequire(import.meta.url),root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));const image=await readFile(path.join(root,'public/demo-image.png')),clip=await readFile(path.join(root,'public/demo.mp4'));
async function until(fn){const end=Date.now()+30000;while(!await fn()){if(Date.now()>end)throw Error('Media recovery state timed out');await new Promise(r=>setTimeout(r,30))}}
test('poster-only video bubbles open one viewer at a time, return five exact files and recover without generating',{timeout:90000},async()=>{
 const profile=await mkdtemp(path.join(os.tmpdir(),'muse-media-recovery-'));const fixture=createMuseFixture({image,clip});Object.assign(fixture.state,{behavior:'video',newChat:false,uniqueVideos:true,omitAttribution:true,labelReplies:true,separateCaptions:true,labelBeforeMedia:true,labelOnly:true});await new Promise(r=>fixture.server.listen(0,'127.0.0.1',r));const service=`http://127.0.0.1:${fixture.server.address().port}/`;let desktop;
 try{const portable=process.env.MUSE_PORTABLE_EXECUTABLE;desktop=await _electron.launch({executablePath:portable||require('electron'),args:[...(process.env.MUSE_ELECTRON_HEADLESS==='1'?['--ozone-platform=headless','--disable-gpu']:[]),...(process.env.MUSE_ELECTRON_TEST_NO_SANDBOX==='1'?['--no-sandbox']:[]),...(portable?[]:[path.join(root,'desktop/main.mjs')])],env:{...process.env,MUSE_DESKTOP_TEST:'1',MUSE_FIXTURE_URL:service,MUSE_DESKTOP_DATA:profile,MUSE_TRANSPORT:'browser',PORT:'0'},timeout:30000});await desktop.firstWindow();let studio,shell,login;await until(()=>{studio=desktop.context().pages().find(page=>page.url().startsWith('http://127.0.0.1:')&&!page.url().startsWith(service));shell=desktop.context().pages().find(page=>page.url().endsWith('/desktop/shell.html'));return studio&&shell});
  await studio.getByRole('button',{name:'Đăng nhập Muse trong tool',exact:true}).click();await until(()=>{login=desktop.context().pages().find(page=>page.url()===service);return login});await login.getByRole('button',{name:'Fixture login',exact:true}).click();const checked=studio.waitForResponse(r=>r.url().endsWith('/api/account/check'));await shell.getByRole('button',{name:'← Về Studio',exact:true}).click();assert.equal((await(await checked).json()).accounts[0].authenticated,true);
  const prepared=await studio.evaluate(()=>fetch('/api/account/prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accountId:1,concurrency:5})}).then(async response=>({ok:response.ok,body:await response.json()})));assert.ok(prepared.ok,JSON.stringify(prepared));assert.equal(prepared.body.executionConcurrency,5);
  const batchId=crypto.randomUUID(),submissionGroup={id:crypto.randomUUID(),size:5};
  await login.evaluate(()=>{
    window.opened=[];window.wrongClicks=0;
    function tools(node){
      for(const label of ['Share','React','More actions']){
        const button=document.createElement('button');button.setAttribute('aria-label',label);
        button.onclick=()=>window.wrongClicks++;node.append(button);
      }
    }
    new MutationObserver(()=>{
      for(const player of document.querySelectorAll('[data-message-item] video[src*="/generated-"]')){
        const reply=player.closest('[data-message-item]');
        const header=reply.previousElementSibling;
        const src=player.src;
        const code=header.innerText.match(/CLIP_\d{3}_\w+/)?.[0];
        if(!code)continue;
        const id=Number(code.slice(5,8));
        header.textContent='';
        if(!document.querySelector('[data-card]'))header.append('All 5 clips are done at the supported settings: 10s, 16:9, 1280x720, 24 fps.');
        const title=document.createElement('p');title.textContent=code;header.append(title);tools(header);
        const card=document.createElement('button');card.dataset.card=String(id);
        card.style.cssText='width:280px;height:157px;cursor:pointer;background-image:linear-gradient(red,blue)';
        if(id!==2)card.textContent='0:10';else card.setAttribute('aria-label','View generated video');
        card.onclick=async event=>{
          if(!event.isTrusted||document.querySelector('dialog')){window.wrongClicks++;return}
          window.opened.push(id);
          const dialog=document.createElement('dialog');
          const close=document.createElement('button');close.textContent='Close';close.onclick=()=>dialog.remove();
          dialog.append(close);document.body.append(dialog);dialog.showModal();
          await new Promise(resolve=>setTimeout(resolve,120));
          if(id===3){
            const link=document.createElement('a');link.download='clip.mp4';link.href=src;link.textContent='Download video';dialog.append(link);
          }else{
            const video=document.createElement('video');video.preload='none';video.width=360;video.height=180;
            video.src=id===5?URL.createObjectURL(await (await fetch(src)).blob()):src;
            dialog.append(video);
          }
        };
        reply.replaceChildren(card);tools(reply);
      }
    }).observe(document.body,{childList:true,subtree:true});
  });
  const request=async recover=>studio.evaluate(async({batchId,submissionGroup,recover})=>{
    const results=await Promise.all([4,5,1,2,3].map(async sceneId=>{
      const data={accountId:1,accountMode:'single',sceneId,batchId,prompt:'Independent landscape '+sceneId,model:'Omni 1.1 Flash',resolution:'1080p',duration:10,aspectRatio:'16:9',characterLock:false,...(recover?{output:'video'}:{submissionGroup})};
      const result=await window.museTransport.request(crypto.randomUUID(),recover?'/api/media/recover':'/api/video',data);
      return {sceneId,...result};
    }));
    return results;
  },{batchId,submissionGroup,recover});
  for(const recover of [false,true]){
    const results=await request(recover);
    for(const result of results){
      assert.equal(result.ok,true,result.body.error);
      const bytes=Buffer.from(result.body.base64,'base64');
      const expected=fixture.state.submitted.find(item=>item.prompt.includes('Independent landscape '+result.sceneId));
      assert.equal(bytes.readUInt32BE(bytes.length-4),expected.id);
      assert.equal(result.body.mimeType,'video/mp4');
    }
    assert.equal(fixture.state.submitted.length,5);assert.equal(fixture.state.chatMessages.length,1);
    assert.equal(await login.evaluate(()=>window.wrongClicks),0);
    assert.equal(await login.locator('dialog').count(),0);
    assert.deepEqual(await login.evaluate(()=>window.opened.slice(-5).sort()),[1,2,3,4,5]);
  }
  await studio.getByRole('button',{name:'Nhập TXT / SRT',exact:true}).click();
  await studio.locator('input[type=file][accept=".txt,.srt"]').setInputFiles([{name:'native-queue.txt',mimeType:'text/plain',buffer:Buffer.from(Array.from({length:5},(_,i)=>`[${i+1}] adult ${i+1}\nIndependent studio adult portrait number ${i+1}.`).join('\n\n'))}]);
  await studio.getByRole('button',{name:'Lưu tất cả vào hàng chờ',exact:true}).click();
  const queue=studio.getByRole('region',{name:'Hàng chờ TXT SRT'});
  const file=queue.locator('.queue-file summary input').first();
  await file.waitFor();
  await file.click();
  const selected=await file.isChecked();
  await queue.getByRole('button',{name:'Ẩn hàng chờ'}).click();
  assert.equal(await file.isVisible(),false);
  await studio.reload();
  await queue.getByRole('button',{name:'Hiện hàng chờ'}).click();
  assert.equal(await file.isVisible(),true);
  assert.equal(await file.isChecked(),selected);
 }finally{fixture.releaseAll();await desktop?.close();fixture.server.closeAllConnections();await new Promise(r=>fixture.server.close(r));await rm(profile,{recursive:true,force:true})}
});
