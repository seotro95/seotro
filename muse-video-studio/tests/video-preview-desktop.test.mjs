import{test}from'node:test';import{setTimeout as delay}from'node:timers/promises';import assert from'node:assert/strict';import{createRequire}from'node:module';import{readFile,mkdtemp,rm}from'node:fs/promises';import{fileURLToPath}from'node:url';import path from'node:path';import os from'node:os';import{_electron}from'playwright-core';import{createMuseFixture}from'./fixtures/muse.mjs';
const require=createRequire(import.meta.url),root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));const image=await readFile(path.join(root,'public/demo-image.png')),clip=await readFile(path.join(root,'public/demo.mp4'));
async function until(fn){const end=Date.now()+30000;while(!await fn()){if(Date.now()>end)throw Error('Media recovery state timed out');await new Promise(r=>setTimeout(r,30))}}
test('packaged Studio routes batched posters and a delayed single video to the correct slot, including recovery',{timeout:120000},async()=>{
 const profile=await mkdtemp(path.join(os.tmpdir(),'muse-media-recovery-'));const fixture=createMuseFixture({image,clip});Object.assign(fixture.state,{behavior:'video',newChat:false,uniqueVideos:true,omitAttribution:true,labelReplies:true,separateCaptions:true,labelBeforeMedia:true,labelOnly:true});await new Promise(r=>fixture.server.listen(0,'127.0.0.1',r));const service=`http://127.0.0.1:${fixture.server.address().port}/`;let desktop;
 try{const portable=process.env.MUSE_PORTABLE_EXECUTABLE;desktop=await _electron.launch({executablePath:portable||require('electron'),args:[...(process.env.MUSE_ELECTRON_HEADLESS==='1'?['--ozone-platform=headless','--disable-gpu']:[]),...(process.env.MUSE_ELECTRON_TEST_NO_SANDBOX==='1'?['--no-sandbox']:[]),...(portable?[]:[path.join(root,'desktop/main.mjs')])],env:{...process.env,MUSE_DESKTOP_TEST:'1',MUSE_FIXTURE_URL:service,MUSE_DESKTOP_DATA:profile,MUSE_TRANSPORT:'browser',PORT:'0'},timeout:30000});await desktop.firstWindow();let studio,shell,login;await until(()=>{studio=desktop.context().pages().find(page=>page.url().startsWith('http://127.0.0.1:')&&!page.url().startsWith(service));shell=desktop.context().pages().find(page=>page.url().endsWith('/desktop/shell.html'));return studio&&shell});
  await studio.getByRole('button',{name:'Đăng nhập Muse trong tool',exact:true}).click();await until(()=>{login=desktop.context().pages().find(page=>page.url()===service);return login});await login.getByRole('button',{name:'Fixture login',exact:true}).click();const checked=studio.waitForResponse(r=>r.url().endsWith('/api/account/check'));await shell.getByRole('button',{name:'← Về Studio',exact:true}).click();assert.equal((await(await checked).json()).accounts[0].authenticated,true);
  const prepared=await studio.evaluate(()=>fetch('/api/account/prepare',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accountId:1,concurrency:5})}).then(async response=>({ok:response.ok,body:await response.json()})));assert.ok(prepared.ok,JSON.stringify(prepared));assert.equal(prepared.body.executionConcurrency,5);
  const batchId=crypto.randomUUID(),submissionGroup={id:crypto.randomUUID(),size:5};
  await login.route('**/test-video-viewer',route=>route.fulfill({contentType:'text/html',body:`<!doctype html>
    <button id="play" aria-label="Play video">▶</button><script>
    document.querySelector('#play').onclick=event=>{
      if(!event.isTrusted)return;
      const button=document.createElement('button');
      button.dataset.testid='download-video';
      button.textContent='↓';
      button.onclick=event=>{
        if(!event.isTrusted)return;
        const link=document.createElement('a');
        link.href='/generated-7.mp4';link.download='completed-clip.mp4';
        document.body.append(link);link.click();link.remove();
      };
      document.body.append(button);event.currentTarget.remove();
    };
    </script>`}));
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
        const src=player.src;
        const header=reply.previousElementSibling;
        const code=header?.innerText.match(/CLIP_\d{3}_\w+/)?.[0];
        let id;
        if(code){
          id=Number(code.slice(5,8));
          header.textContent='';
          if(!document.querySelector('[data-card]'))header.append('All 5 clips are done at the supported settings: 10s, 16:9, 1280x720, 24 fps.');
          const title=document.createElement('p');title.textContent=code;header.append(title);tools(header);
        }else{
          id=Number(src.match(/generated-(\d+)\.mp4/)?.[1]);
          if(id===8){
            player.setAttribute('data-src',src);
            player.removeAttribute('src');
            continue;
          }
          if(id===9){
            const download=document.createElement('button');download.textContent='Download video';
            download.onclick=event=>{
              if(!event.isTrusted)return;
              const link=document.createElement('a');link.href=src;link.download='clip.mp4';
              document.body.append(link);link.click();link.remove();
            };
            reply.replaceChildren(download);
            continue;
          }
          const caption=document.createElement('div');
          caption.setAttribute('data-message-item','');
          caption.dataset.messageRole='assistant';
          caption.textContent="Your new video is ready — 4 seconds in 16:9 at 640×360. The tool didn't offer the requested model.";
          reply.before(caption);
        }
        const card=document.createElement('button');card.dataset.card=String(id);
        card.style.cssText='width:280px;height:157px;cursor:pointer;background-image:linear-gradient(red,blue)';
        if(id!==2)card.textContent='0:04';else card.setAttribute('aria-label','View generated video');
        card.onclick=async event=>{
          if(!event.isTrusted||document.querySelector('dialog,[data-test-player]')){window.wrongClicks++;return}
          window.opened.push(id);
          if(id===7){
            const overlay=document.createElement('section');
            overlay.dataset.testPlayer='true';
            overlay.style.cssText='position:fixed;inset:20px;background:white;z-index:100';
            const close=document.createElement('button');
            close.setAttribute('aria-label','Close video');
            close.textContent='×';close.onclick=()=>overlay.remove();
            const child=document.createElement('iframe');
            child.src='/test-video-viewer';
            child.style.cssText='width:480px;height:270px';
            // An unrelated but readable video becomes visible at the same
            // time. It must never be returned for the selected card.
            const outside=document.createElement('video');
            outside.src='/old.mp4';outside.preload='none';
            document.body.append(outside);
            overlay.append(close,child);document.body.append(overlay);
            return;
          }
          const dialog=document.createElement('dialog');
          const close=document.createElement('button');close.textContent='Close';close.onclick=()=>dialog.remove();
          dialog.append(close);document.body.append(dialog);dialog.showModal();
          await new Promise(resolve=>setTimeout(resolve,120));
          if(id===3){
            const link=document.createElement('a');link.download='clip.mp4';link.href=src;link.textContent='Download video';dialog.append(link);
          }else{
            const video=document.createElement('video');video.preload='none';video.width=360;video.height=180;
            if(id===6){
              // Simulate an interim preview from a different clip. The
              // final player swaps to the full file with the card's duration.
              const bytes=await(await fetch(src)).arrayBuffer();
              const view=new DataView(bytes);
              for(let offset=4;offset<view.byteLength-24;offset++){
                if(view.getUint32(offset)===0x6d766864&&view.getUint8(offset+4)===0){
                  view.setUint32(offset+20,view.getUint32(offset+16));
                  break;
                }
              }
              const stale=URL.createObjectURL(new Blob([bytes],{type:'video/mp4'}));
              video.src=stale;
              dialog.append(video);
              await new Promise(resolve=>setTimeout(resolve,1000));
              video.src=src;
              URL.revokeObjectURL(stale);
              return;
            }
            video.src=id===5?URL.createObjectURL(await (await fetch(src)).blob()):src;
            dialog.append(video);
            if(id===1){
              const download=document.createElement('button');download.textContent='Download video';
              download.onclick=()=>window.wrongClicks++;
              dialog.append(download);
            }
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

  const serialPrepared=await studio.evaluate(()=>fetch('/api/account/prepare',{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({accountId:1,concurrency:1})
  }).then(response=>response.json()));
  assert.equal(serialPrepared.executionConcurrency,1);
  const single={accountId:1,accountMode:'single',sceneId:7,batchId:crypto.randomUUID(),prompt:'A DJ mixing music under violet lighting.',model:'Omni 1.1 Flash',resolution:'1080p',duration:10,aspectRatio:'16:9',characterLock:false};
  const recoverSingle=(overrides={})=>studio.evaluate(data=>window.museTransport.request(
    crypto.randomUUID(),'/api/media/recover',{...data,output:'video'}
  ),{...single,...overrides});
  fixture.state.hold=true;
  const generation=studio.evaluate(data=>window.museTransport.request(crypto.randomUUID(),'/api/video',data),{
    ...single,image:{imageBytes:image.toString('base64'),mimeType:'image/png'}
  });
  // Attach rejection handling while driving the Muse side of the request.
  void generation.catch(()=>{});
  await until(()=>fixture.state.pending.has(6));
  assert.match(fixture.state.submitted[5].prompt,/Scene slot: 7/);
  assert.match(fixture.state.submitted[5].prompt,/Use the attached image as the visual reference/);
  assert.equal(fixture.state.submitted[5].attached,1);
  await login.evaluate(()=>{
    const ack=document.createElement('div');
    ack.setAttribute('data-message-item','');
    ack.dataset.messageRole='assistant';
    ack.textContent="Started generating your 10-second, 16:9 video. I'll share it here as soon as it's ready.";
    document.querySelector('#history').append(ack);
    document.querySelector('[data-testid="hatch-composer-stop-button"]').style.display='none';
  });
  await delay(21500);
  fixture.releaseAll();
  const singleResult=await generation;
  assert.ok(singleResult.ok,singleResult.body.error);
  assert.equal(singleResult.body.mimeType,'video/mp4');
  assert.ok(Math.abs(singleResult.body.metadata.duration-4)<0.1);
  const bytes=Buffer.from(singleResult.body.base64,'base64');
  assert.equal(bytes.readUInt32BE(bytes.length-4),6);
  assert.match((await recoverSingle({sceneId:8})).body.error,/MUSE_RECOVER_HISTORY_MISSING/);
  assert.equal((await recoverSingle()).body.base64,singleResult.body.base64);

  // Recover a pre-upgrade turn that had no slot tag, with unrelated media
  // before and after it. No new prompt or download from another turn.
  await login.evaluate(()=>{
    const user=[...document.querySelectorAll('[data-message-role="user"]')].at(-1);
    user.textContent=user.textContent.replace('; Scene slot: 7','');
    const laterUser=document.createElement('div');
    laterUser.setAttribute('data-message-item','');
    laterUser.dataset.messageRole='user';
    laterUser.textContent='A later, unrelated request';
    const laterReply=document.createElement('div');
    laterReply.setAttribute('data-message-item','');
    laterReply.dataset.messageRole='assistant';
    const unrelated=document.createElement('video');
    unrelated.src='/old.mp4';
    laterReply.append(unrelated);
    document.querySelector('#history').append(laterUser,laterReply);
  });
  const legacyResult=await recoverSingle();
  assert.ok(legacyResult.ok,legacyResult.body.error);
  assert.equal(legacyResult.body.base64,singleResult.body.base64);
  assert.match((await recoverSingle({prompt:single.prompt+' Different ending.'})).body.error,/MUSE_RECOVER_HISTORY_MISSING/);
  assert.deepEqual(await login.evaluate(()=>window.opened.slice(-3)),[6,6,6]);
  assert.equal(fixture.state.submitted.length,6);
  assert.equal(fixture.state.chatMessages.length,2);

  fixture.state.hold=false;
  const fromImage=studio.getByTestId('scene-8');
  await fromImage.getByLabel('Kịch bản cảnh 8',{exact:true}).fill('Animate the image with a slow pan.');
  const chooser=studio.waitForEvent('filechooser');
  await fromImage.getByRole('button',{name:'+ Chọn ảnh nhân vật',exact:true}).click();
  await (await chooser).setFiles({name:'starting-frame.png',mimeType:'image/png',buffer:image});
  await fromImage.getByRole('button',{name:'Dùng làm khung hình đầu',exact:true}).click();
  await fromImage.getByRole('button',{name:'Tạo cảnh này',exact:true}).click();
  await until(async()=>fixture.state.submitted.length===7);
  const submitted=fixture.state.submitted[6];
  assert.equal(submitted.attached,1);
  assert.match(submitted.prompt,/Animate the attached image as the starting frame/);
  await until(async()=>await fromImage.locator('.video-preview video,.scene-error').count()>0);
  const fromImageError=fromImage.locator('.scene-error pre');
  if(await fromImageError.count())assert.fail(await fromImageError.textContent());
  const fromImageBytes=await fromImage.locator('.video-preview video').evaluate(async video=>{
    const bytes=await(await fetch(video.src)).arrayBuffer();
    return new DataView(bytes).getUint32(bytes.byteLength-4);
  });
  assert.equal(fromImageBytes,7,'The original media from the exact viewer is rendered in scene 8');
  assert.equal(await login.locator('[data-test-player]').count(),0);
  assert.equal(fixture.state.chatMessages.length,3);

  fixture.state.videoNotReadyReads=2;
  for(const [assetId,prompt] of [[8,'Wait for the new video file.'],[9,'Receive a video with a download button only.']]){
    const response=await studio.evaluate(data=>window.museTransport.request(crypto.randomUUID(),'/api/video',data),
      {...single,sceneId:assetId,batchId:crypto.randomUUID(),prompt});
    assert.ok(response.ok,response.body.error);
    const bytes=Buffer.from(response.body.base64,'base64');
    assert.equal(bytes.readUInt32BE(bytes.length-4),assetId);
    assert.equal(fixture.state.submitted.length,assetId,'Reading a result never submits another generation');
  }
  assert.equal(fixture.state.notReadyReads,2);

  await studio.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
  const manager=studio.getByRole('dialog',{name:'Quản lý tài khoản Muse',exact:true});
  const accountFile='\uFEFF'+Array.from({length:500},(_,index)=>`Profile ${index+1}\t1`).join('\r\n');
  await manager.locator('input[type="file"][accept=".txt,.tsv"]').setInputFiles({
    name:'profiles.tsv',mimeType:'text/tab-separated-values',buffer:Buffer.from(accountFile)
  });
  await manager.getByRole('button',{name:'Lưu danh sách',exact:true}).click();
  await manager.getByLabel('Tìm tài khoản').fill('Profile 500');
  await manager.getByText('Profile 500',{exact:true}).waitFor();
  await manager.getByRole('button',{name:'Đóng',exact:true}).click();
  assert.equal(await studio.getByLabel('Số tài khoản chạy').inputValue(),'500');
  await studio.getByLabel('Ô đang chỉnh',{exact:true}).selectOption('500');
  assert.equal(await studio.getByLabel('Tài khoản cảnh 500',{exact:true}).inputValue(),'500');
 }finally{fixture.releaseAll();await desktop?.close();fixture.server.closeAllConnections();await new Promise(r=>fixture.server.close(r));await rm(profile,{recursive:true,force:true})}
});
