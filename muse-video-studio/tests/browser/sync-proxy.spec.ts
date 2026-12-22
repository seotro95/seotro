import {test,expect} from '@playwright/test';
import {readFile} from 'node:fs/promises';
const image=await readFile(new URL('../../public/demo-image.png',import.meta.url));
const clip=(await readFile(new URL('../../public/demo.mp4',import.meta.url))).toString('base64');

test('save-all reports every saved account and the full build can choose old data without exposing credentials',async({page})=>{
 await page.addInitScript(()=>{(window as any).dataActions=[];(window as any).museTransport={dataControl:async(action:string)=>{(window as any).dataActions.push(action);return action==='info'?{directory:'C:\\Users\\Owner\\AppData\\Local\\Muse AI Studio',stable:true,importSupported:true}:{restarting:action==='import'}}}});
 const accounts=Array.from({length:10},(_,index)=>({id:index+1,label:`owner${index+1}@example.invalid`,state:'ready',authenticated:true,sessionAuthenticated:true,active:true,persistence:{hasSession:true,savedAt:Date.now()}}));
 await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'browser',embeddedLogin:true,multiAccount:true,accounts}}));let saves=0;
 await page.route('**/api/account/save',route=>{saves++;return route.fulfill({json:{accounts,saved:10}})});
 await page.goto('/');await page.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();await expect(page.getByText('Hồ sơ đã lưu: 10',{exact:true})).toBeVisible();await expect(page.getByLabel('Danh sách tài khoản',{exact:true})).toHaveValue(accounts.map(account=>account.label).join('\n'));
 await page.getByRole('button',{name:'Lưu tất cả tài khoản',exact:true}).click();await expect.poll(()=>saves).toBe(1);await expect(page.getByText('Đã ghi 10 hồ sơ có dữ liệu phiên trên máy.',{exact:false})).toBeVisible();await page.getByRole('button',{name:'Chuyển dữ liệu bản cũ',exact:true}).click();await expect.poll(()=>page.evaluate(()=>(window as any).dataActions.includes('import'))).toBe(true);
});

test('restoring accounts keeps polling after the first verified session and unlocks without opening the account dialog',async({page})=>{
 let restoring=true;let checks=0;
 await page.route('**/api/status',route=>{checks++;return route.fulfill({json:{museConfigured:true,transport:'browser',embeddedLogin:true,restoringSessions:restoring,accounts:[{id:1,state:'ready',authenticated:true,sessionAuthenticated:true,active:true}]}})});
 await page.goto('/');await expect(page.getByText('Đang khôi phục các phiên Muse đã lưu trên máy…',{exact:false})).toBeVisible();await expect(page.getByRole('button',{name:'TẠO 10 VIDEO',exact:true})).toBeDisabled();
 restoring=false;await expect(page.getByRole('button',{name:'TẠO 10 VIDEO',exact:true})).toBeEnabled({timeout:10000});expect(checks).toBeGreaterThan(1);await expect(page.getByText('Đang khôi phục các phiên Muse đã lưu trên máy…',{exact:false})).toHaveCount(0);
});

test('sync toggles, selected settings and reference images affect exactly their targets and survive reload',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'adapter',accounts:[],maxConcurrency:40}}));await page.goto('/');
  await page.getByRole('button',{name:'Bỏ chọn',exact:true}).click();
  for(const id of [2,4])await page.getByLabel(`Chọn đồng bộ cảnh ${id}`,{exact:true}).check();
  await page.getByLabel('Ô đang chỉnh',{exact:true}).selectOption('2');
  await page.getByLabel('Chất lượng',{exact:true}).selectOption('4k');
  await expect(page.getByTestId('scene-2').locator('.scene-config')).toContainText('4K');await expect(page.getByTestId('scene-4').locator('.scene-config')).toContainText('4K');await expect(page.getByTestId('scene-1').locator('.scene-config')).toContainText('720P');
  const chooser=page.waitForEvent('filechooser');await page.getByRole('button',{name:'Tải ảnh nhân vật chung',exact:true}).click();await(await chooser).setFiles({name:'sync.png',mimeType:'image/png',buffer:image});
  await expect(page.locator('.scene-image')).toHaveCount(2);for(const id of [2,4])await expect(page.getByTestId(`scene-${id}`).locator('.scene-image')).toHaveCount(1);
  await page.getByRole('button',{name:'Đồng bộ thao tác: BẬT',exact:true}).click();await page.getByLabel('Ô đang chỉnh',{exact:true}).selectOption('3');await page.getByLabel('Chất lượng',{exact:true}).selectOption('1080p');
  await page.getByRole('button',{name:'Áp dụng cho 1 cảnh',exact:true}).click();await expect(page.locator('.scene-image')).toHaveCount(3);await expect(page.getByTestId('scene-3').locator('.scene-config')).toContainText('1080P');
  await page.reload();await expect(page.getByRole('button',{name:'Đồng bộ thao tác: TẮT',exact:true})).toHaveAttribute('aria-pressed','false');await expect(page.getByLabel('Chọn đồng bộ cảnh 2',{exact:true})).toBeChecked();await expect(page.getByLabel('Chọn đồng bộ cảnh 1',{exact:true})).not.toBeChecked();await expect(page.getByTestId('scene-3').locator('.scene-config')).toContainText('1080P');
  const payloads:any[]=[];await page.route('**/api/video',route=>{payloads.push(route.request().postDataJSON());return route.fulfill({json:{base64:clip,mimeType:'video/mp4'}})});
  await page.getByRole('button',{name:'Đồng bộ thao tác: TẮT',exact:true}).click();await page.getByRole('button',{name:'Tạo ô đã chọn',exact:true}).click();await expect(page.locator('.scene-card video')).toHaveCount(2);expect(payloads.map(value=>value.sceneId).sort()).toEqual([2,4]);expect(payloads.every(value=>value.resolution==='4k')).toBe(true);
});

test('stopping the synchronized selection leaves an unselected worker running',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'adapter',accounts:[],maxConcurrency:40}}));await page.goto('/');await page.getByLabel('Số ô',{exact:true}).selectOption('3');
  await page.getByLabel('Chọn đồng bộ cảnh 3',{exact:true}).uncheck();const calls:number[]=[];await page.route('**/api/video',route=>{calls.push(route.request().postDataJSON().sceneId);return new Promise(()=>{})});
  await page.getByRole('button',{name:'TẠO 3 VIDEO',exact:true}).click();await expect.poll(()=>calls.length).toBe(3);await page.getByRole('button',{name:'Dừng ô đã chọn',exact:true}).click();await expect(page.locator('.status-badge.cancelled')).toHaveCount(2);await expect(page.getByTestId('scene-3').locator('.status-badge')).toHaveClass(/running/);await page.getByRole('button',{name:'Dừng tất cả luồng',exact:true}).click();
});

test('optional proxy form is scoped to one account and does not echo saved credentials',async({page})=>{
 const accounts=Array.from({length:40},(_,i)=>({id:i+1,state:'ready',authenticated:true,sessionAuthenticated:true,active:true,proxy:{supported:true,enabled:i===1,server:i===1?'http://127.0.0.1:8123':'',hasUsername:i===1,hasPassword:i===1}}));
 await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'browser',embeddedLogin:true,multiAccount:true,accounts}}));
 const calls:any[]=[];await page.route('**/api/account/proxy',route=>{calls.push(route.request().postDataJSON());return route.fulfill({json:{accounts}})});
 await page.goto('/');await page.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();await page.getByRole('button',{name:'Proxy Muse 2',exact:true}).click();
 await expect(page.getByLabel('Địa chỉ proxy',{exact:true})).toHaveValue('http://127.0.0.1:8123');await expect(page.getByLabel('Tên đăng nhập proxy',{exact:true})).toHaveCount(0);await page.getByRole('button',{name:'Lưu proxy',exact:true}).click();await expect.poll(()=>calls.length).toBe(1);expect(calls[0]).toEqual({accountId:2,proxy:{enabled:true,server:'http://127.0.0.1:8123'}});
 await page.getByRole('button',{name:'Proxy Muse 3',exact:true}).click();await page.getByLabel('Bật proxy',{exact:true}).check();await page.getByLabel('Địa chỉ proxy',{exact:true}).fill('http://proxy.example.invalid:9000');await page.getByLabel('Thay tài khoản proxy',{exact:true}).check();await page.getByLabel('Tên đăng nhập proxy',{exact:true}).fill('proxy-user');await page.getByLabel('Mật khẩu proxy',{exact:true}).fill('fixture-password');await page.getByRole('button',{name:'Lưu proxy',exact:true}).click();await expect.poll(()=>calls.length).toBe(2);expect(calls[1].accountId).toBe(3);expect(calls[1].proxy.password).toBe('fixture-password');expect(await page.evaluate(()=>localStorage.getItem('muse-workstation-v1'))).not.toContain('fixture-password');
});

test('a scene without a proxy override displays and checks its account exit',async({page})=>{
 const proxy={supported:true,enabled:true,server:'http://account.invalid:9000',exitIP:'198.51.100.8',exitCountry:'JP',ipState:'ready',slots:{
  2:{supported:true,enabled:true,server:'http://scene.invalid:9001',exitIP:'203.0.113.4',exitCountry:'GB',ipState:'ready'}
 }};
 const accounts=[{id:1,label:'Muse 01',state:'ready',authenticated:true,sessionAuthenticated:true,proxy}];
 await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'browser',embeddedLogin:true,multiAccount:true,accounts}}));
 const checks:unknown[]=[];
 await page.route('**/api/account/proxy-ip',route=>{
  const data=route.request().postDataJSON();checks.push(data);
  return route.fulfill({json:{accounts,proxy:data.proxyScene===2?proxy.slots[2]:proxy}});
 });
 await page.goto('/');
 await page.getByRole('button',{name:'Proxy cảnh 1',exact:true}).click();
 const manager=page.getByRole('dialog',{name:'Quản lý tài khoản Muse',exact:true});
 await expect(manager.getByLabel('IP proxy đang chọn')).toHaveValue('198.51.100.8');
 await expect(manager.getByLabel('Quốc gia proxy đang chọn')).toHaveValue('Nhật Bản (JP)');
 await manager.getByRole('button',{name:'Kiểm tra IP proxy đã lưu',exact:true}).click();
 await expect.poll(()=>checks).toEqual([{accountId:1}]);
 await manager.getByRole('button',{name:'Đóng',exact:true}).click();
 await page.getByRole('button',{name:'Proxy cảnh 2',exact:true}).click();
 await expect(manager.getByLabel('IP proxy đang chọn')).toHaveValue('203.0.113.4');
 await expect(manager.getByLabel('Quốc gia proxy đang chọn')).toHaveValue('Vương quốc Anh (GB)');
 await manager.getByRole('button',{name:'Kiểm tra IP proxy đã lưu',exact:true}).click();
 await expect.poll(()=>checks).toEqual([{accountId:1},{accountId:1,proxyScene:2}]);
});

test('character sync copies and updates prompt and photo only on selected cards',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'adapter',accounts:[]}}));
  await page.goto('/');
  await page.getByLabel('Số ô',{exact:true}).selectOption('3');
  await page.getByLabel('Chọn đồng bộ cảnh 2',{exact:true}).uncheck();
  await page.getByLabel('Ô đang chỉnh',{exact:true}).selectOption('1');
  await page.getByLabel('Kịch bản cảnh 1',{exact:true}).fill('Portrait of the actor, in studio light.');
  await page.getByLabel('Kịch bản cảnh 2',{exact:true}).fill('A separate scene.');
  await page.getByLabel('Tên tệp cảnh 3',{exact:true}).fill('scene-three');
  const choose=async(id:number,name:string)=>{
    const event=page.waitForEvent('filechooser');
    await page.getByTestId(`scene-${id}`).getByRole('button',{name:/Chọn ảnh nhân vật|Đổi ảnh cảnh/}).click();
    await (await event).setFiles({name,mimeType:'image/png',buffer:image});
  };
  await choose(1,'actor.png');
  await page.getByRole('button',{name:'Đồng bộ prompt và ảnh: TẮT',exact:true}).click();
  await expect(page.getByLabel('Kịch bản cảnh 3',{exact:true})).toHaveValue('Portrait of the actor, in studio light.');
  await expect(page.getByTestId('scene-3').getByText('actor.png',{exact:true})).toBeVisible();
  await expect(page.getByLabel('Kịch bản cảnh 2',{exact:true})).toHaveValue('A separate scene.');
  await expect(page.getByTestId('scene-2').locator('.scene-image')).toHaveCount(0);
  await expect(page.getByLabel('Tên tệp cảnh 3',{exact:true})).toHaveValue('scene-three');
  await choose(3,'new-actor.png');
  await expect(page.getByTestId('scene-1').getByText('new-actor.png',{exact:true})).toBeVisible();
  await page.getByLabel('Kịch bản cảnh 3',{exact:true}).fill('Actor close-up.');
  await expect(page.getByLabel('Kịch bản cảnh 1',{exact:true})).toHaveValue('Actor close-up.');
  await page.reload();
  await expect(page.getByRole('button',{name:'Đồng bộ prompt và ảnh: BẬT',exact:true})).toHaveAttribute('aria-pressed','true');
  await page.getByRole('button',{name:'Đồng bộ prompt và ảnh: BẬT',exact:true}).click();
  await page.getByLabel('Kịch bản cảnh 3',{exact:true}).fill('Only scene three.');
  await expect(page.getByLabel('Kịch bản cảnh 1',{exact:true})).toHaveValue('Actor close-up.');
});

test('returning from the Muse tab rechecks the session after an in-progress connection settles',async({page})=>{
  await page.addInitScript(()=>{
    (window as any).museTransport={onSessionRefresh:(callback:()=>void)=>{(window as any).returnToStudio=callback;}};
  });
  const pending={id:1,authenticated:false,sessionAuthenticated:false,state:'login_open'};
  const connected={...pending,authenticated:true,sessionAuthenticated:true,state:'ready'};
  await page.route('**/api/status',route=>route.fulfill({json:{museConfigured:true,transport:'browser',embeddedLogin:true,accounts:[pending]}}));
  let finishConnect!:()=>void;
  const connectGate=new Promise<void>(resolve=>finishConnect=resolve);
  await page.route('**/api/account/connect',async route=>{
    await connectGate;
    await route.fulfill({json:{accounts:[pending]}});
  });
  const checks:number[]=[];
  await page.route('**/api/account/check',route=>{
    checks.push(route.request().postDataJSON().accountId);
    return route.fulfill({json:{accounts:[connected]}});
  });
  await page.goto('/');
  const connecting=page.waitForRequest('**/api/account/connect');
  await page.getByRole('button',{name:'Đăng nhập Muse trong tool',exact:true}).click();
  await connecting;
  try{
    await page.evaluate(()=>(window as any).returnToStudio());
    expect(checks).toHaveLength(0);
  }finally{finishConnect();}
  await expect.poll(()=>checks).toEqual([1]);
});
