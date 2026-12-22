import {setTimeout as delay} from 'node:timers/promises';

const fail=(code,details)=>Object.assign(new Error('MUSE_VIDEO_PREVIEW: '+code+(details?' ['+details+']':'')),{status:409});

// Evaluated in the conversation frame, in a viewer it opened, or in the
// top-level document that owns its overlay. Only newly exposed, scoped media
// belong to a click. A player elsewhere in the page is never a fallback.
function inspectViewer({id,phase,dedicated=false}){
  const registryKey=Symbol.for('muse.studio.video-viewers');
  const registry=globalThis[registryKey]??=new Map();
  const modal='[role="dialog"],dialog,[aria-modal="true"],[data-testid*="lightbox" i],[data-testid*="media-viewer" i]';
  const controls='button,[role="button"],a[href]';
  const visible=node=>Boolean(node.getClientRects().length&&getComputedStyle(node).visibility==='visible'&&!node.closest('[hidden],[inert],[aria-hidden="true"]'));
  const chatNode=node=>node.closest('[data-message-item]');
  const labels=node=>[node.getAttribute('aria-label'),node.title,node.getAttribute('data-testid'),node.innerText,node.querySelector('svg title')?.textContent]
    .map(value=>value?.trim()).filter(Boolean);
  const source=player=>player.currentSrc||player.getAttribute('src')||player.querySelector('source[src]')?.src||'';
  const visibleNodes=[...document.querySelectorAll('video,iframe,'+controls)].filter(visible);
  const readURL=raw=>{
    try{
      const url=new URL(raw,location.href);
      if(url.username||url.password)return null;
      if(['blob:','https:','data:'].includes(url.protocol)||(url.protocol==='http:'&&url.hostname==='127.0.0.1'))return url;
    }catch{}
    return null;
  };
  const downloadName=node=>{
    const name=labels(node).join(' ');
    return !/\b(?:all|zip|generate|create|share|image|delete|copy)\b|tất cả|tạo lại|xóa|chia sẻ/i.test(name)&&
      (/\bdownload\b|\bsave (?:video|file)\b|tải (?:xuống|về|video|tệp|file)/i.test(name));
  };
  // A number of native viewers are fixed overlays without dialog semantics.
  // Require visible media or an explicit Download action in the overlay.
  const fixedMediaPanels=new Set();
  for(const node of visibleNodes){
    if(chatNode(node)||(!node.matches('video,iframe')&&!downloadName(node)))continue;
    for(let parent=node.parentElement;parent&&parent!==document.body;parent=parent.parentElement){
      if(parent.querySelector('[data-message-item]'))break;
      if(getComputedStyle(parent).position==='fixed'){
        const {width,height}=parent.getBoundingClientRect();
        if(width>=160&&height>=100)fixedMediaPanels.add(parent);
        break;
      }
    }
  }
  const dialogs=[...document.querySelectorAll(modal)].filter(node=>visible(node)&&!node.querySelector('[data-message-item]'));
  const panels=[...new Set([...dialogs,...fixedMediaPanels])];

  if(phase==='before'){
    const target=document.querySelector('[data-muse-studio-preview-id="'+id+'"]');
    const own=target&&chatNode(target);
    if(dialogs.length||panels.some(panel=>panel.querySelector('video')))return {blocked:true};
    registry.set(id,{own,visible:new WeakSet(visibleNodes),panels:new WeakSet(panels),sources:new WeakMap(
      visibleNodes.filter(node=>node.matches('video')).map(node=>[node,source(node)])
    )});
    return {target:Boolean(own?.getAttribute('data-message-role')==='assistant'&&
      !target.closest('a[href],form,[disabled]')&&!/download|delete|share|generate(?!d)|retry|edit|copy|tạo lại|xóa/i.test(labels(target).join(' ')))};
  }

  const prior=registry.get(id);
  const newPanels=panels.filter(panel=>!prior?.panels.has(panel));
  const anchorFor=node=>newPanels.find(panel=>panel.contains(node));
  const belongs=node=>{
    if(dedicated)return true;
    const reply=chatNode(node);
    if(reply)return reply===prior?.own;
    return Boolean(anchorFor(node));
  };
  const newNodes=visibleNodes.filter(node=>belongs(node)&&
    (!prior?.visible.has(node)||(node.matches('video')&&source(node)!==prior.sources.get(node))));
  const players=newNodes.filter(node=>node.matches('video'));

  if(phase==='clear'){registry.delete(id);return {};}
  if(phase==='close'){
    const panel=newPanels.find(candidate=>players.some(node=>candidate.contains(node)))||newPanels.at(-1);
    const close=panel&&[...panel.querySelectorAll(controls)].find(node=>visible(node)&&labels(node).some(label=>
      /^(?:close|dismiss|đóng|thoát)(?:[\s-]+(?:video|viewer|preview|player|media|dialog|modal|trình phát))?[ ×✕]*$/i.test(label)));
    if(close)close.click();
    registry.delete(id);
    return {escape:Boolean(panel&&!close)};
  }

  const candidates=[];
  for(const player of players){
    const raw=source(player);
    const url=raw&&readURL(raw);
    if(url)candidates.push({src:url.href,kind:'video',width:player.videoWidth,height:player.videoHeight,duration:player.duration});
  }
  const actions=[];
  const play=[];
  const frames=[];
  for(const node of newNodes){
    if(node.matches('video'))continue;
    if(node.matches('iframe')){
      // Only frames contained by the opened player or the exact media reply.
      // Empty and inline-source frames cannot identify a media document.
      const src=node.getAttribute('src');
      if(src&&readURL(src)&&!node.hasAttribute('srcdoc')){
        node.dataset.museStudioViewerFrame||=crypto.randomUUID();
        frames.push(node.dataset.museStudioViewerFrame);
      }
      continue;
    }
    const label=labels(node);
    if(node.matches('button,[role="button"]')&&!node.closest('a[href]')&&
       label.some(name=>/^(?:play(?: video)?|phát(?: video)?)$/i.test(name))){
      node.dataset.museStudioViewerPlay||=crypto.randomUUID();
      play.push(node.dataset.museStudioViewerPlay);
      continue;
    }
    const link=node.matches('a[href]');
    if(!downloadName(node)&&!(link&&(node.hasAttribute('download')||/\.(mp4|mov|webm)(?:$|[?#])/i.test(node.href))))continue;
    if(link&&!/^(?:https?:|blob:|data:video\/|sandbox:|attachment:|artifact:)/i.test(node.href))continue;
    if(!link&&node.closest('a[href]'))continue;
    node.dataset.museStudioFileId||=crypto.randomUUID();
    actions.push({kind:'video',nativeId:node.dataset.museStudioFileId,nativeControl:true,nativeButton:!link,
      nativeDownload:!link||/^(?:sandbox:|attachment:|artifact:)/i.test(node.href),
      src:link?node.href:'muse-file-control:'+node.dataset.museStudioFileId});
  }
  return {candidates,actions,play,frames,panels:newPanels.length,players:players.length};
}

export async function readVideoPreview(frame,media,signal,read,{waitMs=16000}={}){
  const id=media.previewId;
  if(!/^[0-9a-f-]{36}$/i.test(id))throw fail('INVALID_ID');
  const page=frame.page?.()||frame;
  const contexts=[frame];
  if(frame.parentFrame?.())contexts.push(page.mainFrame());
  const prepared=[];
  const popups=new Set();
  const trackPopup=popup=>popups.add(popup);
  const tried=new Set();
  const played=new Set();
  const observed={panels:0,players:0,frames:0,actions:0,playControls:0,playActivated:0,popups:0};
  let opened=false;
  let lastError;

  try{
    signal.throwIfAborted();
    for(const context of contexts){
      const before=await context.evaluate(inspectViewer,{id,phase:'before'});
      if(before.blocked)throw fail('CLOSE_EXISTING_VIEWER');
      prepared.push(context);
      if(context===frame&&!before.target)throw fail('PREVIEW_CHANGED');
    }
    page.on('popup',trackPopup);
    signal.throwIfAborted();
    const clicked=frame.locator('[data-muse-studio-preview-id="'+id+'"]');
    await clicked.click({timeout:3500,noWaitAfter:true}).catch(()=>{
      signal.throwIfAborted();
      throw fail('PREVIEW_NOT_CLICKABLE');
    });
    opened=true;
    const start=Date.now();
    while(Date.now()-start<waitMs){
      signal.throwIfAborted();
      const files=[],actions=[],play=[];
      const visited=new Set();
      const scan=async(context,dedicated=false)=>{
        if(visited.has(context))return;
        visited.add(context);
        const state=await context.evaluate(inspectViewer,{id,phase:'read',dedicated}).catch(()=>null);
        if(!state)return;
        observed.panels=Math.max(observed.panels,state.panels);
        observed.players=Math.max(observed.players,state.players);
        observed.actions=Math.max(observed.actions,state.actions.length);
        observed.frames=Math.max(observed.frames,state.frames.length);
        observed.playControls=Math.max(observed.playControls,state.play.length);
        for(const item of state.candidates)files.push({context,item});
        for(const item of state.actions)actions.push({context,item});
        for(const control of state.play)play.push({context,control});
        for(const childId of state.frames){
          if(visited.size>=8)break;
          const handle=await context.locator('[data-muse-studio-viewer-frame="'+childId+'"]').elementHandle({timeout:300}).catch(()=>null);
          if(!handle)continue;
          try{
            const child=await handle.contentFrame();
            if(child&&child.url()!=='about:blank')await scan(child,true);
          }finally{await handle.dispose().catch(()=>{});}
        }
      };
      for(const context of contexts)await scan(context);
      observed.popups=popups.size;
      if(popups.size===1)for(const popup of popups)if(!popup.isClosed()&&/^https?:/.test(popup.url()))await scan(popup,true);
      if(popups.size>1)throw fail('AMBIGUOUS_VIEWERS');

      // Fetch an exposed file first. Use the scoped Download action before
      // trying any MediaSource blob exposed by the viewer.
      const uniqueFiles=[...new Map(files.map(entry=>[entry.item.src,entry])).values()];
      const choices=[];
      const file=uniqueFiles.length===1?uniqueFiles[0]:null;
      const direct=file&&/^(?:https?:|data:)/i.test(file.item.src);
      if(direct)choices.push(file);
      if(actions.length===1)choices.push(actions[0]);
      if(file&&!direct)choices.push(file);
      for(const {context,item} of choices){
        const key=item.nativeId||item.src;
        if(tried.has(key))continue;
        tried.add(key);
        try{return await read(context,item)}
        catch(error){signal.throwIfAborted();lastError=error}
      }
      if(!choices.length&&play.length===1&&!played.has(play[0].control)){
        const {context,control}=play[0];
        played.add(control);
        const button=context.locator('[data-muse-studio-viewer-play="'+control+'"]');
        try{
          if(await button.evaluate(node=>node.tagName==='BUTTON'))await button.press('Enter',{timeout:2500});
          else await button.click({timeout:2500,noWaitAfter:true});
          observed.playActivated++;
        }catch{}
      }
      await delay(200,undefined,{signal});
    }
    const details=Object.entries(observed).map(([key,value])=>key+':'+value).join(', ');
    if(lastError){
      if(lastError.message.includes('MUSE_VIDEO_MISMATCH'))throw lastError;
      const code=String(lastError.message).match(/\b(?:MEDIA|MUSE)_[A-Z0-9_]+\b/)?.[0]||'UNCLASSIFIED';
      throw fail('SOURCE_UNREADABLE',details+', cause:'+code);
    }
    throw fail('NO_VIDEO_SOURCE',details);
  }finally{
    page.off('popup',trackPopup);
    for(const context of prepared){
      const state=await context.evaluate(inspectViewer,{id,phase:opened?'close':'clear'}).catch(()=>null);
      if(opened&&state?.escape)await page.keyboard.press('Escape').catch(()=>{});
    }
    if(opened)for(const popup of popups)await popup.close().catch(()=>{});
  }
}
