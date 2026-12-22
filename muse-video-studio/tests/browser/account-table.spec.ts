import {test,expect} from '@playwright/test';

const profiles=Array.from({length:500},(_,index)=>({
  id:index+1,label:`Account ${index+1}`,state:'disconnected',authenticated:false,
  persistence:{hasSession:index===1,savedAt:0},
  proxy:{enabled:false,supported:true,server:''}
}));
const status={museConfigured:true,transport:'browser',embeddedLogin:true,multiAccount:true,accounts:profiles};
const file=(name:string,text:string)=>({name,mimeType:'text/plain',buffer:Buffer.from(text)});

test('all 500 compact accounts share one list and map proxy TXT to selected rows',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:status}));
  const checks:number[][]=[],writes:any[][]=[];
  await page.route('**/api/account/check-saved',route=>{
    checks.push(route.request().postDataJSON().accountIds);
    return route.fulfill({json:{accounts:profiles,checked:1,verified:1,skipped:1}});
  });
  await page.route('**/api/account/proxy-import',route=>{
    writes.push(route.request().postDataJSON().rows);
    return route.fulfill({json:{accounts:profiles}});
  });
  await page.goto('/');
  await page.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
  const rows=page.locator('.account-item');
  await expect(rows).toHaveCount(500);
  expect((await rows.first().boundingBox())!.height).toBeLessThan(56);
  await page.getByLabel('Chọn tất cả kết quả',{exact:true}).check();
  await expect(page.getByText('500 hồ sơ đã chọn',{exact:true})).toBeVisible();
  await expect(rows.first()).toHaveAttribute('data-selected','true');
  await expect(page.getByLabel('Chọn hồ sơ Muse 500',{exact:true})).toBeChecked();
  await page.getByRole('button',{name:'Bỏ chọn hồ sơ',exact:true}).click();
  await page.getByLabel('Chọn hồ sơ Muse 500',{exact:true}).check();
  await expect(rows.last()).toBeInViewport();
  const search=page.getByLabel('Tìm tài khoản',{exact:true});
  await search.fill('500');
  await expect(rows).toHaveCount(1);
  await expect(page.getByLabel('Chọn hồ sơ Muse 500',{exact:true})).toBeChecked();
  await search.clear();
  await page.getByLabel('Chọn hồ sơ Muse 2',{exact:true}).check();

  await page.getByRole('button',{name:'Kiểm tra phiên đã chọn',exact:true}).click();
  await expect(page.getByText('Đã xác minh 1/1 phiên. 1 hồ sơ cần mở đăng nhập.',{exact:true})).toBeVisible();
  expect(checks).toEqual([[2,500]]);

  await page.getByRole('button',{name:'Nhập proxy TXT cho hồ sơ đã chọn',exact:true}).click();
  await page.getByLabel('Tệp proxy TXT',{exact:true}).setInputFiles(file('proxies.txt',
    'first.example.invalid:9000:proxy-user:fixture-secret\nhttps://second.example.invalid:9001'));
  await expect(page.locator('.proxy-list tbody tr').first()).toContainText('Account 2');
  await expect(page.locator('.proxy-list tbody tr').last()).toContainText('Account 500');
  await expect(page.getByRole('dialog')).not.toContainText('fixture-secret');
  await page.getByRole('button',{name:'Áp dụng cho 2 hồ sơ',exact:true}).click();
  await expect(page.getByRole('heading',{name:'Quản lý tài khoản Muse',exact:true})).toBeVisible();
  expect(writes).toEqual([[
    {accountId:2,proxy:{server:'http://first.example.invalid:9000',username:'proxy-user',password:'fixture-secret'}},
    {accountId:500,proxy:{server:'https://second.example.invalid:9001',username:'',password:''}}
  ]]);
  expect(await page.evaluate(()=>JSON.stringify(localStorage))).not.toContain('fixture-secret');
});

test('TXT account import still accepts names with optional lane counts',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:status}));
  const writes:string[][]=[];
  await page.route('**/api/account/import',route=>{
    writes.push(route.request().postDataJSON().labels);
    return route.fulfill({json:{accounts:profiles}});
  });
  await page.goto('/');
  await page.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
  const input=page.getByLabel('Tệp tài khoản TXT',{exact:true});
  const text=page.getByLabel('Danh sách tài khoản',{exact:true});
  await input.setInputFiles(file('names.txt','First someone@example.invalid\t2\nSecond account'));
  await expect(text).toHaveValue('First someone@example.invalid\t2\nSecond account');
  await page.getByRole('button',{name:'Lưu danh sách',exact:true}).click();
  await expect.poll(()=>writes).toEqual([['First someone@example.invalid','Second account']]);
  await expect(page.getByText('2 hồ sơ đã chọn',{exact:true})).toBeVisible();
});

test('TXT and pasted email rows discard pipe suffixes and assign labels to the checked profiles',async({page})=>{
  await page.route('**/api/status',route=>route.fulfill({json:status}));
  const actions:unknown[]=[];
  await page.route('**/api/account/*',route=>{
    actions.push({url:new URL(route.request().url()).pathname,body:route.request().postDataJSON()});
    return route.fulfill({json:{accounts:profiles}});
  });
  await page.goto('/');
  await page.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
  await page.getByLabel('Chọn hồ sơ Muse 7',{exact:true}).check();
  const input=page.getByLabel('Tệp tài khoản TXT',{exact:true});
  const preview=page.getByLabel('Danh sách tài khoản',{exact:true});
  const raw='\uFEFF first@example.invalid|discard-one|\r\nsecond@other.example.invalid  |discard-two|';
  const labels=['first@example.invalid','second@other.example.invalid'];
  const initial=await preview.inputValue();
  await input.setInputFiles(file('invalid.txt','Not an email|discard-this'));
  await expect(page.getByRole('alert')).toContainText('Dòng 1');
  await expect(preview).toHaveValue(initial);
  await input.setInputFiles(file('accounts.txt',raw));
  await expect(preview).toHaveValue(labels.join('\n'));
  const save=page.getByRole('button',{name:'Gán tên vào hồ sơ đã chọn',exact:true});
  await save.click();
  await expect(page.getByRole('alert')).toContainText('Có 2 dòng và 1 hồ sơ đã chọn');
  expect(actions).toEqual([]);
  await page.getByLabel('Chọn hồ sơ Muse 2',{exact:true}).check();
  await preview.fill('');
  await preview.evaluate((element,value)=>{
    const clipboardData=new DataTransfer();
    clipboardData.setData('text/plain',value);
    element.dispatchEvent(new ClipboardEvent('paste',{clipboardData,bubbles:true,cancelable:true}));
  },raw);
  await expect(preview).toHaveValue(labels.join('\n'));
  await save.click();
  await expect.poll(()=>actions).toEqual([{url:'/api/account/import',body:{labels,accountIds:[2,7]}}]);
  await expect(page.getByText('2 hồ sơ đã chọn',{exact:true})).toBeVisible();
  expect(await page.evaluate(()=>JSON.stringify(localStorage))).not.toContain('discard-');
});
