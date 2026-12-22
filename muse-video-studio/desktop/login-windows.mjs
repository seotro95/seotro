export function loginWindowTitle({id,label}){
  return `Muse #${String(id).padStart(2,'0')} · ${label}`;
}

export function loginWindowBounds(area,count){
  if(!count)return [];
  const gap=Math.min(8,Math.floor(Math.min(area.width,area.height)/4));
  const columns=Math.min(count,Math.max(1,Math.floor((area.width-gap)/(384+gap))));
  const rows=Math.ceil(count/columns);
  const width=Math.max(1,Math.min(520,Math.floor((area.width-gap*(columns+1))/columns)));
  const availableHeight=Math.max(1,area.height-gap*2);
  const rowHeight=Math.floor((availableHeight-gap*(rows-1))/rows);
  const height=Math.min(620,availableHeight,Math.max(400,rowHeight));
  // On a shorter display, overlap rows and leave each window's title bar accessible.
  const rowStep=rows===1?0:Math.min(height+gap,Math.floor((availableHeight-height)/(rows-1)));
  const left=area.x+Math.floor((area.width-columns*width-(columns-1)*gap)/2);
  const top=area.y+gap;
  return Array.from({length:count},(_,index)=>({
    x:left+(index%columns)*(width+gap),
    y:top+Math.floor(index/columns)*rowStep,
    width,height
  }));
}

export function watchLoginWindow({popup,driver,serviceURL,onVerified,onStateChanged}){
  const origin=new URL(serviceURL).origin;
  let checking=false;
  let closed=false;
  const tick=async()=>{
    const active=driver.active;
    if(checking||closed||!active||active.page.isClosed()||new URL(active.page.url()||'about:blank').origin!==origin)return;
    checking=true;
    try{
      const previous=driver.account(1).state;
      if(await driver.markAwaitingCode(active)){
        if(previous!=='awaiting_code')onStateChanged();
        return;
      }
      // Check for a visible workspace before requesting authentication status.
      // OTP and other official forms remain fully under the user's control.
      if(!driver.account(1).authenticated){
        const editor=await driver.findComposer(active.page)||await driver.initialComposer(active.page);
        if(!editor||!await editor.isVisible()||closed||driver.active!==active)return;
        await driver.refreshActive({includeDetails:false});
      }
      if(closed||driver.active!==active||!driver.account(1).authenticated)return;
      await onVerified();
      if(!closed)popup.close();
    }catch{/* A redirect or a failed status check can be retried while the window is open. */}
    finally{checking=false;}
  };
  const timer=setInterval(()=>void tick(),2000);
  timer.unref();
  popup.once('closed',()=>{closed=true;clearInterval(timer);onStateChanged();});
  void tick();
}
