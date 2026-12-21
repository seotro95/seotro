import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';

const png=await readFile(new URL('../../public/demo-image.png',import.meta.url));
const video=(await readFile(new URL('../../public/demo.mp4',import.meta.url))).toString('base64');

test('shared Muse composer starts another reference as soon as it is available and gives queued scenes their own budget',async({page})=>{
  const account={id:1,label:'Muse 01',authenticated:true,sessionAuthenticated:true,state:'ready',
    executionConcurrency:6,parallelStrategy:'shared-conversation'};
  const requests:{sceneId:number;batchId:string;waitBudgetMs:number;submissionGroup:{id:string;size:number}}[]=[];
  const released=new Set<number>();
  let finish!:()=>void;
  const holdResults=new Promise<void>(resolve=>finish=resolve);
  await page.addInitScript(()=>localStorage.setItem('muse-workstation-v1',JSON.stringify({
    version:1,settings:{slotCount:6,requestedConcurrency:6,accountMode:'single',accountPlanMode:'expanded',videoInput:'image'},
    scenes:Array.from({length:6},(_,i)=>({prompt:`Move the subject in clip ${i+1}.`,enabled:true}))
  })));
  await page.route('**/api/status',route=>route.fulfill({json:{
    museConfigured:true,transport:'browser',multiAccount:true,executionConcurrency:6,accounts:[account],
    workerProgress:requests.map(request=>({...request,accountId:1,output:'video',phase:'submitted',
      submitted:true,active:true,submissionGroupId:request.submissionGroup.id,composerReleased:released.has(request.sceneId)}))
  }}));
  await page.route('**/api/account/prepare',route=>route.fulfill({json:{
    executionConcurrency:6,parallelStrategy:'shared-conversation',accounts:[account]
  }}));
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
    await page.clock.install();
    await page.getByRole('button',{name:'TẠO 6 VIDEO',exact:true}).click();
    await expect.poll(()=>requests.map(request=>request.sceneId)).toEqual([1]);
    await page.clock.fastForward(180000);
    expect(requests).toHaveLength(1);
    await expect(page.getByTestId('scene-2').locator('.status-badge')).toHaveText('Đang chờ');

    for(let previous=1;previous<6;previous++){
      released.add(previous);
      await page.clock.runFor(1400);
      await expect.poll(()=>requests.length).toBe(previous+1);
      expect(requests[previous].waitBudgetMs).toBeGreaterThan(247000);
      expect(requests[previous].submissionGroup.size).toBe(1);
    }
    expect(requests.map(request=>request.sceneId)).toEqual([1,2,3,4,5,6]);
    await expect(page.getByTestId('scene-1').locator('.status-badge')).toHaveText('Đang tạo');
    finish();
    await expect(page.locator('.status-badge.done')).toHaveCount(6);
  }finally{finish?.();}
});
