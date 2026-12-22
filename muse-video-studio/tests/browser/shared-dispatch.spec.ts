import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';

const png=await readFile(new URL('../../public/demo-image.png',import.meta.url));
const video=(await readFile(new URL('../../public/demo.mp4',import.meta.url))).toString('base64');

test('explicit parallel run starts six scenes on their assigned account before any result',async({page})=>{
  const accounts=[21,22].map(id=>({id,label:`Muse ${id}`,authenticated:true,state:'ready',executionConcurrency:1}));
  await page.addInitScript(()=>localStorage.setItem('muse-workstation-v1',JSON.stringify({
    version:1,
    settings:{slotCount:6,requestedConcurrency:1,accountMode:'multiple',accountPlanMode:'standard',selectedAccountIds:[21,22]},
    scenes:Array.from({length:6},(_,index)=>({accountId:21,prompt:`Film scene ${index+1}.`,enabled:true}))
  })));
  const preparations:{accountId:number;concurrency:number;preferIndependent:boolean}[]=[];
  const sent:{accountId:number;sceneId:number}[]=[];
  await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'browser',multiAccount:true,accounts}}));
  await page.route('**/api/account/prepare',route=>{
    preparations.push(route.request().postDataJSON());
    return route.fulfill({json:{executionConcurrency:6,parallelStrategy:'shared-conversation'}});
  });
  let release!:()=>void;
  const waiting=new Promise<void>(resolve=>{release=resolve;});
  await page.route('**/api/video',async route=>{
    sent.push(route.request().postDataJSON());
    await waiting;
    await route.fulfill({json:{base64:video,mimeType:'video/mp4'}}).catch(()=>{});
  });
  try{
    await page.goto('/');
    await page.getByRole('button',{name:'TẠO SONG SONG',exact:true}).click();
    await expect.poll(()=>sent.map(item=>item.sceneId).sort((a,b)=>a-b)).toEqual([1,2,3,4,5,6]);
    expect(sent.every(item=>item.accountId===21)).toBe(true);
    expect(preparations).toEqual([{accountId:21,concurrency:6,preferIndependent:false,retryFallback:true}]);
    await expect(page.locator('.status-badge.running')).toHaveCount(6);
    release();
    await expect(page.locator('.status-badge.done')).toHaveCount(6);
    await expect(page.getByTestId('scene-1').locator('.media-history')).not.toHaveAttribute('open','');
  }finally{release();}
});

test('all six references enter the shared composer wave before the UI sees any progress',async({page})=>{
  const account={id:1,label:'Muse 01',authenticated:true,sessionAuthenticated:true,state:'ready',
    executionConcurrency:6,parallelStrategy:'shared-conversation'};
  const preparation:number[]=[];
  const requests:{sceneId:number;batchId:string;waitBudgetMs:number;submissionGroup:{id:string;size:number}}[]=[];
  let finish!:()=>void;
  const holdResults=new Promise<void>(resolve=>finish=resolve);
  const workspaceWrites:string[]=[];
  await page.exposeFunction('recordWorkspaceSave',(value:string)=>workspaceWrites.push(value));
  await page.addInitScript(()=>{
    const write=Storage.prototype.setItem;
    Storage.prototype.setItem=function(key,value){
      if(key==='muse-workstation-v1')void (window as unknown as {recordWorkspaceSave(value:string):Promise<void>}).recordWorkspaceSave(value);
      return write.call(this,key,value);
    };
    localStorage.setItem('muse-workstation-v1',JSON.stringify({
    version:1,settings:{slotCount:6,requestedConcurrency:1,accountMode:'single',accountPlanMode:'expanded',videoInput:'image'},
    scenes:Array.from({length:6},(_,i)=>({prompt:`Move the subject in clip ${i+1}.`,enabled:true}))
    }));
  });
  await page.route('**/api/status',route=>route.fulfill({json:{
    museConfigured:true,transport:'browser',multiAccount:true,executionConcurrency:6,accounts:[account]
  }}));
  await page.route('**/api/account/prepare',route=>{
    preparation.push(route.request().postDataJSON().concurrency);
    return route.fulfill({json:{executionConcurrency:6,parallelStrategy:'shared-conversation',accounts:[account]}});
  });
  await page.route('**/api/video',async route=>{
    requests.push(route.request().postDataJSON());
    await holdResults;
    await route.fulfill({json:{base64:video,mimeType:'video/mp4'}}).catch(()=>{});
  });

  try{
    await page.goto('/');
    for(let scene=1;scene<=6;scene++){
      const chooser=page.waitForEvent('filechooser');
      await page.getByTestId(`scene-${scene}`).getByRole('button',{name:'+ Chọn ảnh nhân vật',exact:true}).click();
      await (await chooser).setFiles({name:`frame-${scene}.png`,mimeType:'image/png',buffer:Buffer.concat([png,Buffer.from([scene])])});
    }
    await expect.poll(()=>workspaceWrites.length).toBeGreaterThan(1);
    const savedBeforeRun=workspaceWrites.length;
    await page.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await expect.poll(()=>requests.map(request=>request.sceneId).sort((a,b)=>a-b)).toEqual([1,2,3,4,5,6]);
    expect(preparation).toEqual([6]);
    expect(new Set(requests.map(request=>request.submissionGroup.id)).size).toBe(1);
    expect(requests.every(request=>request.submissionGroup.size===6&&request.waitBudgetMs>247000)).toBe(true);
    await expect(page.locator('.status-badge.running')).toHaveCount(6);
    finish();
    await expect(page.locator('.status-badge.done')).toHaveCount(6);
    expect(workspaceWrites).toHaveLength(savedBeforeRun);
    await page.getByLabel('Kịch bản cảnh 1',{exact:true}).fill('A modified scene must be saved.');
    await expect.poll(()=>JSON.parse(workspaceWrites.at(-1)!).scenes[0].prompt).toBe('A modified scene must be saved.');
  }finally{finish?.();}
});
