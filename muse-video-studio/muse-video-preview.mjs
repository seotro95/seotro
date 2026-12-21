import {setTimeout as delay} from 'node:timers/promises';

const fail=code=>Object.assign(new Error('MUSE_VIDEO_PREVIEW: '+code),{status:409});

// Evaluated independently in the conversation frame and its top-level page.
// Ignore players and controls that were present before this exact click.
function inspectViewer({id,phase}){
  const visible=node=>node.getClientRects().length&&getComputedStyle(node).visibility!=='hidden';
  const modal='[role="dialog"],dialog,[aria-modal="true"],[data-testid*="lightbox" i],[data-testid*="media-viewer" i]';
  const buttons='button,[role="button"]';
  const target=document.querySelector('[data-muse-studio-preview-id="'+id+'"]');
  const message=target?.closest('[data-message-item]');
  const name=node=>[node.getAttribute('aria-label'),node.title,node.innerText].filter(Boolean).join(' ').trim();
  const source=player=>player.currentSrc||player.getAttribute('src')||player.querySelector('source[src]')?.src||'';
  const dialogs=[...document.querySelectorAll(modal)].filter(node=>visible(node)&&!node.querySelector("[data-message-item]"));
  const elements=[...document.querySelectorAll('video,a[href],'+buttons)].filter(visible);
  if(phase==='before'){
    if(dialogs.length)return {blocked:true};
    if(message)message.dataset.museStudioOwner=id;
    for(const node of document.querySelectorAll('video,a[href],'+buttons))node.dataset.museStudioPrior=id;
    return {target:Boolean(message&&message.getAttribute('data-message-role')==='assistant'&&
      !target.closest('a[href],form,[disabled]')&&!/download|delete|share|generate(?!d)|retry|edit|copy|tạo lại|xóa/i.test(name(target)))};
  }
  const own=document.querySelector('[data-muse-studio-owner="'+id+'"]');
  const allowed=node=>{
    const reply=node.closest('[data-message-item]');
    if(reply&&reply!==own)return false;
    return node.dataset.museStudioPrior!==id&&(reply===own&&own||dialogs.some(dialog=>dialog.contains(node)));
  };
  const newPlayers=elements.filter(node=>node.matches('video')&&allowed(node));
  const panel=dialogs.find(node=>node.contains(newPlayers[0]||null))||dialogs.at(-1);
  if(phase==='close'){
    const close=panel&&[...panel.querySelectorAll(buttons)].find(node=>visible(node)&&/^(?:close|dismiss|đóng|thoát)(?:\s+(?:video|viewer|preview|player|media|dialog|modal|trình phát))?[ ×✕]*$/i.test(name(node)));
    if(close)close.click();
    for(const node of document.querySelectorAll('[data-muse-studio-prior],[data-muse-studio-owner]')){
      if(node.dataset.museStudioPrior===id)delete node.dataset.museStudioPrior;
      if(node.dataset.museStudioOwner===id)delete node.dataset.museStudioOwner;
    }
    return {escape:Boolean(panel&&!close)};
  }
  const candidates=[];
  for(const node of newPlayers){
    const raw=source(node);
    if(!raw)continue;
    let url;
    try{url=new URL(raw,location.href)}catch{continue}
    if(url.username||url.password||!['blob:','https:','data:','http:'].includes(url.protocol))continue;
    if(url.protocol==='http:'&&url.hostname!=='127.0.0.1')continue;
    candidates.push({src:url.href,kind:'video',width:node.videoWidth,height:node.videoHeight,duration:node.duration});
  }
  const actions=[];
  for(const el of elements){
    if(!allowed(el)||el.matches('video')||(!el.closest(modal)&&!(own&&own.contains(el))))continue;
    const label=name(el);
    if(/\b(?:all|zip|generate|create|share|image|delete|copy)\b|tất cả|tạo lại|xóa|chia sẻ/i.test(label))continue;
    const download=/\bdownload\b|\bsave (?:video|file)\b|tải (?:xuống|về|video|tệp|file)/i.test(label);
    const link=el.matches('a[href]');
    if(!download&&!(link&&(el.hasAttribute('download')||/\.(mp4|mov|webm)(?:$|[?#])/i.test(el.href))))continue;
    if(!link&&el.closest('a[href]'))continue;
    if(link&&!/^(?:https?:|blob:|data:video\/|sandbox:|attachment:|artifact:)/i.test(el.href))continue;
    el.dataset.museStudioFileId||=crypto.randomUUID();
    actions.push({kind:'video',nativeId:el.dataset.museStudioFileId,nativeControl:true,nativeButton:!link,
      nativeDownload:!link||/^(?:sandbox:|attachment:|artifact:)/i.test(el.href),src:link?el.href:'muse-file-control:'+el.dataset.museStudioFileId});
  }
  return {candidates,actions,panel:Boolean(panel)};
}

// Caller serializes viewers per Muse session. Keep the viewer open during the
// actual byte transfer because closing it can revoke a blob URL.
export async function readVideoPreview(frame,media,signal,read){
  const id=media.previewId;
  if(!/^[0-9a-f-]{36}$/i.test(id))throw fail('INVALID_ID');
  const page=frame.page?.()||frame;
  const contexts=[frame];
  if(frame.parentFrame?.())contexts.push(page.mainFrame());
  const clicked=frame.locator('[data-muse-studio-preview-id="'+id+'"]');
  const prepared=[];
  let opened=false;
  try{
    signal.throwIfAborted();
    for(const context of contexts){
      const before=await context.evaluate(inspectViewer,{id,phase:'before'});
      if(before.blocked)throw fail('CLOSE_EXISTING_VIEWER');
      prepared.push(context);
      if(context===frame&&!before.target)throw fail('PREVIEW_CHANGED');
    }
    signal.throwIfAborted();
    await clicked.click({timeout:3500}).catch(()=>{signal.throwIfAborted();throw fail('PREVIEW_NOT_CLICKABLE')});
    opened=true;
    const start=Date.now();
    let lastError;
    const tried=new Set();
    while(Date.now()-start<8500){
      signal.throwIfAborted();
      const files=[],actions=[];
      for(const context of contexts){
        const state=await context.evaluate(inspectViewer,{id,phase:'read'});
        for(const item of state.candidates)files.push({context,item});
        for(const item of state.actions)actions.push({context,item});
      }
      if(new Set(files.map(row=>row.item.src)).size>1)throw fail('AMBIGUOUS_PLAYERS');
      const choices=files.slice(0,1);
      if(actions.length===1&&Date.now()-start>450)choices.push(actions[0]);
      for(const {context,item} of choices){
        if(tried.has(item.src))continue;
        tried.add(item.src);
        try{return await read(context,item)}
        catch(error){signal.throwIfAborted();lastError=error}
      }
      await delay(140,undefined,{signal});
    }
    throw lastError||fail('NO_VIDEO_SOURCE');
  }finally{
    for(const context of prepared){
      const state=await context.evaluate(inspectViewer,{id,phase:'close'}).catch(()=>null);
      if(opened&&state?.escape)await page.keyboard.press('Escape').catch(()=>{});
    }
    if(opened)await delay(180);
  }
}
