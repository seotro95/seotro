// Runs in the existing, authenticated Muse frame. Read only: never opens a
// conversation, edits a draft, presses Enter or asks Muse to generate again.
export function findSavedRequest({sceneId,prompt,output}){
  const normalize=value=>String(value||'').normalize('NFKC').replace(/\r\n/g,'\n').trim();
  const users=[...document.querySelectorAll('[data-message-item][data-message-role="user"]')];
  const legacyTurns=new Set();
  let newestMatch=null;
  for(const user of users.reverse()){
    for(const raw of new Set([user.textContent,user.innerText])){
      const text=String(raw||'').replace(/\r\n?/g,'\n').replace(/\u00a0/g,' ');
      const marker=text.match(/\[(studio-batch-[a-f0-9-]{36})\]/i)?.[1];
      if(!marker){
        // Single requests store the marker at either end of the actual prompt.
        // Versions through 1.13.18 did not record the scene number.
        const tag=/\[Request marker: (studio-request-[a-f0-9-]{36})(?:; Scene slot: (\d+))?\. Do not include this marker in your reply\.\]/i;
        const match=text.match(tag);
        if(!match||!['video','image'].includes(output))continue;
        const before=text.slice(0,match.index).trim();
        const after=text.slice(match.index+match[0].length).trim();
        if(before&&after)continue;
        const body=before||after;
        const divider=/\n[ \t]*Scene:[ \t]*\n/.exec(body);
        if(!divider||!body.startsWith('Use your '+output+'-generation tool to create exactly one new '+output)||
           normalize(body.slice(divider.index+divider[0].length))!==normalize(prompt))continue;
        if(match[2]&&Number(match[2])!==sceneId)continue;
        if(!match[2])legacyTurns.add(match[1]);
        newestMatch??={marker:match[1],rows:[],single:true,legacy:!match[2]};
        break;
      }
      if(!new RegExp('Create \\d+ independent '+output+' files?','i').test(text))continue;
      const rows=[...text.matchAll(/\[BEGIN_CLIP (CLIP_(\d{3})_[a-f0-9]{8}) (MUSE_[a-f0-9]{32})\]\s*([\s\S]*?)\s*\[END_CLIP \3\]/gi)].map(match=>{
        const body=match[4],split=body.startsWith('Use your ')?body.indexOf('\nScene:\n'):-1;
        const original=normalize(split<0?body:body.slice(split+8)),sourceClip=Number(original.match(/^CLIP[ _-]*(\d{1,4})\b/i)?.[1])||undefined;
        return {label:match[1],sceneId:Number(match[2]),fileToken:match[3],prompt:original,...(sourceClip?{sourceClip}:{})};
      });
      const target=rows.find(row=>row.sceneId===sceneId&&row.prompt===normalize(prompt));
      if(target){
        newestMatch??={marker,rows:rows.map(({prompt,...row})=>row),fileToken:target.fileToken};
        break;
      }
    }
  }
  // Two legacy turns with the same prompt carry no evidence of which slot owns either one.
  return newestMatch?.legacy&&legacyTurns.size>1?null:newestMatch;
}
