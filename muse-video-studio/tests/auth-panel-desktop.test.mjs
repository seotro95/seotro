import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createRequire} from 'node:module';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {_electron} from 'playwright-core';
import {createMuseFixture} from './fixtures/muse.mjs';

const require=createRequire(import.meta.url);
const root=path.dirname(import.meta.dirname);
const image=await readFile(path.join(root,'public/demo-image.png'));
const clip=await readFile(path.join(root,'public/demo.mp4'));

async function until(predicate,message){
  const deadline=Date.now()+30000;
  do{
    const result=await predicate();
    if(result)return result;
    await new Promise(resolve=>setTimeout(resolve,40));
  }while(Date.now()<deadline);
  throw new Error(message);
}

test('the account table lists 500 profiles and keeps 20 official login windows separate',{timeout:180000},async()=>{
  const profile=await mkdtemp(path.join(os.tmpdir(),'muse-login-panel-'));
  const fixture=createMuseFixture({image,clip});
  Object.assign(fixture.state,{otpLogin:true,rejectAuthChecksDuringOtp:true});
  await new Promise(resolve=>fixture.server.listen(0,'127.0.0.1',resolve));
  const service=`http://127.0.0.1:${fixture.server.address().port}/`;
  let desktop;
  try{
    const portable=process.env.MUSE_PORTABLE_EXECUTABLE;
    desktop=await _electron.launch({
      executablePath:portable||require('electron'),
      args:[
        ...(process.env.MUSE_ELECTRON_HEADLESS==='1'?['--ozone-platform=headless','--disable-gpu']:[]),
        ...(process.env.MUSE_ELECTRON_TEST_NO_SANDBOX==='1'?['--no-sandbox']:[]),
        ...(portable?[]:[path.join(root,'desktop/main.mjs')])
      ],
      env:{...process.env,MUSE_DESKTOP_TEST:'1',MUSE_FIXTURE_URL:service,MUSE_DESKTOP_DATA:profile,MUSE_TRANSPORT:'browser',PORT:'0'}
    });
    const shell=await desktop.firstWindow();
    const studio=await until(()=>desktop.context().pages().find(page=>/^http:\/\/127\.0\.0\.1:/.test(page.url())&&!page.url().startsWith(service)),
      'Studio did not open');
    const getStatus=()=>studio.evaluate(()=>fetch('/api/status').then(response=>response.json()));
    const changeAccount=(action,data)=>until(async()=>{
      const response=await studio.evaluate(async({action,data})=>{
        const result=await fetch(`/api/account/${action}`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
        return {status:result.status,error:(await result.json()).error};
      },{action,data});
      if(response.status===409&&response.error?.startsWith('Đang có tác vụ hoặc chuẩn bị phiên.'))return false;
      assert.equal(response.status,200,response.error);
      return true;
    },`Account action ${action} remained busy`);
    await studio.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
    const manager=studio.getByRole('dialog',{name:'Quản lý tài khoản Muse',exact:true});

    await manager.getByRole('button',{name:'Đăng nhập Muse 2',exact:true}).click();
    const login=await until(()=>desktop.context().pages().find(page=>page.url()===service),'Muse 2 did not open');
    await shell.getByText(`Muse 02 · ${new URL(service).origin}`,{exact:true}).waitFor();
    const size=await desktop.evaluate(({BrowserWindow},url)=>{
      const window=BrowserWindow.getAllWindows()[0];
      const login=window.contentView.children.find(view=>view.webContents?.getURL()===url)?.getBounds();
      const [width,height]=window.getContentSize();
      return {login,width,height,windows:BrowserWindow.getAllWindows().length};
    },login.url());
    assert.equal(size.windows,1,'The form opens in the main window');
    assert.deepEqual(size.login,{x:0,y:54,width:size.width,height:size.height-54},'Muse fills the workspace');

    await login.getByLabel('Email đăng nhập',{exact:true}).fill('fixture-two@example.invalid');
    await login.getByRole('button',{name:'Gửi mã',exact:true}).click();
    await login.getByLabel('Mã xác nhận',{exact:true}).waitFor();
    const back=shell.getByRole('button',{name:'← Về Studio',exact:true});
    await back.click();
    await manager.getByRole('button',{name:'Nhập mã Muse 2',exact:true}).waitFor();
    assert.equal(await manager.getByRole('button',{name:'Nhập mã Muse 3',exact:true}).count(),0);
    assert.equal(fixture.state.otpChecksDuringPending||0,0);

    await manager.getByRole('button',{name:'Đăng nhập Muse 3',exact:true}).click();
    await shell.getByText(`Muse 03 · ${new URL(service).origin}`,{exact:true}).waitFor();
    const other=await until(()=>desktop.context().pages().find(page=>page!==login&&page.url()===service),'Muse 3 did not open');
    assert.equal(await other.getByLabel('Mã xác nhận',{exact:true}).isVisible(),false);
    await back.click();
    await manager.getByRole('button',{name:'Nhập mã Muse 2',exact:true}).click();
    await shell.getByText(`Muse 02 · ${new URL(service).origin}`,{exact:true}).waitFor();
    assert.equal(await login.getByLabel('Email đăng nhập',{exact:true}).inputValue(),'fixture-two@example.invalid');
    assert.equal(fixture.state.otpRequests,1,'Reopening a profile retains its current challenge');
    assert.deepEqual(await login.evaluate(()=>[typeof window.require,typeof window.museTransport]),['undefined','undefined']);
    assert.equal(await studio.getByLabel('Mã xác nhận',{exact:true}).count(),0,'Studio has no custom OTP form');

    await login.getByLabel('Mã xác nhận',{exact:true}).fill('246810');
    await login.getByRole('button',{name:'Xác nhận mã',exact:true}).click();
    await until(()=>fixture.state.otpUsed,'The official test form did not verify the code');
    await shell.getByRole('button',{name:'← Về Studio',exact:true}).click();
    const verified=await until(async()=>{
      const result=await getStatus();
      return result.accounts[1].authenticated&&result;
    },'Studio did not verify Muse 2');
    assert.equal(verified.accounts[2].authenticated,false);
    assert.equal(fixture.state.otpChecksDuringPending||0,0);
    assert.equal(fixture.state.submitted.length,0);
    assert.equal(await shell.locator('#login-origin').isVisible(),false);
    assert.equal(await manager.isVisible(),true);

    await manager.getByLabel('Chọn hồ sơ Muse 3',{exact:true}).check();
    await manager.getByLabel('Chọn hồ sơ Muse 2',{exact:true}).check();
    await manager.getByLabel('Tự gán khi chọn tệp hoặc dán cả danh sách',{exact:true}).uncheck();
    await manager.getByLabel('Tệp tài khoản TXT',{exact:true}).setInputFiles({
      name:'profiles.txt',mimeType:'text/plain',
      buffer:Buffer.from('fixture-unused@example.invalid|discard-zero|\r\nfixture-two@example.invalid|discard-one|\r\nfixture-three@example.invalid |discard-two|')
    });
    const preview=manager.getByLabel('Danh sách tài khoản',{exact:true});
    await until(async()=>await preview.inputValue()==='fixture-unused@example.invalid\nfixture-two@example.invalid\nfixture-three@example.invalid',
      'Imported TXT did not preview only the emails');
    await manager.getByLabel('Bắt đầu từ dòng',{exact:true}).fill('2');
    await manager.getByRole('button',{name:'Gán tên vào hồ sơ đã chọn',exact:true}).click();
    const assigned=await until(async()=>{
      const result=await getStatus();
      return result.accounts[2].label==='fixture-three@example.invalid'&&result;
    },'Imported labels did not reach the selected profiles');
    assert.equal(assigned.accounts[0].label,'Muse 01');
    assert.equal(assigned.accounts[1].label,'fixture-two@example.invalid');
    assert.equal(assigned.accounts[1].authenticated,true);
    assert.equal(assigned.accounts[2].authenticated,false);
    assert.equal(await shell.locator('#login-origin').isVisible(),false);
    assert.equal(fixture.state.otpRequests,1);

    await manager.getByRole('button',{name:'Bỏ chọn hồ sơ',exact:true}).click();
    assert.equal(await manager.locator('.account-item').count(),500);
    const profileIds=[...Array.from({length:19},(_,index)=>index+4),500];
    for(const id of [...profileIds].reverse()){
      await manager.getByLabel(`Chọn hồ sơ Muse ${id}`,{exact:true}).check();
    }
    const loginSelected=manager.getByRole('button',{name:'Đăng nhập hồ sơ đã chọn',exact:true});
    const extra=manager.getByLabel('Chọn hồ sơ Muse 499',{exact:true});
    await extra.check();
    await loginSelected.click();
    await manager.getByText('Chọn tối đa 20 hồ sơ cần đăng nhập cùng lúc.',{exact:true}).waitFor();
    await extra.uncheck();
    await preview.fill(profileIds.map(id=>`profile${id}@example.invalid`).join('\n'));
    await manager.getByRole('button',{name:'Gán tên vào hồ sơ đã chọn',exact:true}).click();
    await until(async()=>(await getStatus()).accounts[499].label==='profile500@example.invalid','Profile labels were not assigned');
    await desktop.evaluate(({session},url)=>session.fromPartition('persist:muse-04').cookies.set({
      url,name:'fixture_window_marker',value:'four'
    }),service);
    await loginSelected.click();
    const loginWindows=()=>desktop.evaluate(({BrowserWindow},url)=>BrowserWindow.getAllWindows().flatMap(window=>{
      const title=window.getTitle();
      const view=window.contentView.children.find(child=>child.webContents?.getURL()===url);
      const id=title.match(/^Muse #(\d+) ·/)?.[1];
      if(!id||!view?.webContents)return [];
      return [{id:Number(id),title,bounds:window.getBounds(),url:view.webContents.getURL(),shown:window.isVisible()&&!window.isMinimized(),
        storage:view.webContents.session.getStoragePath()}];
    }),service);
    const windows=await until(async()=>{
      const values=await loginWindows();
      return values.length===profileIds.length&&values;
    },'Twenty official login windows did not open together');
    assert.deepEqual(windows.map(row=>row.id).sort((a,b)=>a-b),profileIds);
    assert.ok(windows.every(row=>row.title.includes(`profile${row.id}@example.invalid`)));
    assert.equal(new Set(windows.map(row=>row.storage)).size,profileIds.length,'Each window has its own profile storage');
    await changeAccount('import',{labels:['renamed-four@example.invalid'],accountIds:[4]});
    const updated=await loginWindows();
    assert.equal(updated.find(row=>row.id===4).title,'Muse #04 · renamed-four@example.invalid');
    assert.ok(updated.filter(row=>row.id!==4).every(row=>row.title.includes(`profile${row.id}@example.invalid`)));
    if(process.platform==='win32'){
      windows.sort((a,b)=>a.bounds.y-b.bounds.y||a.bounds.x-b.bounds.x);
      assert.deepEqual(windows.map(row=>row.id),profileIds,'Windows follow profile order');
      assert.ok(windows.every(row=>row.bounds.width<=520&&row.bounds.height<=620));
      await changeAccount('connect',{accountId:4});
      await until(()=>desktop.evaluate(({BrowserWindow})=>BrowserWindow.getAllWindows().find(window=>window.getTitle().startsWith('Muse #04 ·'))?.isMaximized()),
        'Opening a profile individually did not maximize its existing login window');
    }
    const fourth=await until(async()=>{
      for(const page of desktop.context().pages().filter(page=>page.url()===service)){
        if(await page.evaluate(()=>document.cookie.includes('fixture_window_marker=four')).catch(()=>false))return page;
      }
      return null;
    },'Could not find the official page for profile 4');
    const email=fourth.getByLabel('Email đăng nhập',{exact:true});
    assert.equal(await email.inputValue(),'');
    await email.fill('fixture-four@example.invalid');
    const chooseWindowMenuItem=async label=>{
      await desktop.evaluate(({Menu})=>{
        const popup=Menu.prototype.popup;
        Menu.prototype.popup=function(){
          globalThis.fixtureLoginWindowMenu=this;
          Menu.prototype.popup=popup;
        };
      });
      await shell.getByRole('button',{name:'Cửa sổ Muse',exact:true}).evaluate(button=>button.click());
      const clicked=await desktop.evaluate((_,label)=>{
        const command=globalThis.fixtureLoginWindowMenu?.items.find(item=>item.label===label);
        delete globalThis.fixtureLoginWindowMenu;
        if(!command?.enabled)return false;
        command.click();
        return true;
      },label);
      assert.equal(clicked,true,`Could not use window menu command ${label}`);
    };
    await chooseWindowMenuItem('Ẩn Muse #04');
    const hidden=await loginWindows();
    assert.deepEqual(hidden.filter(row=>!row.shown).map(row=>row.id),[4]);
    await chooseWindowMenuItem('Hiện Muse #04');
    assert.ok((await loginWindows()).every(row=>row.shown));
    await chooseWindowMenuItem('Ẩn tất cả cửa sổ Muse');
    assert.ok((await loginWindows()).every(row=>!row.shown));
    await chooseWindowMenuItem('Hiện tất cả cửa sổ Muse');
    assert.ok((await loginWindows()).every(row=>row.shown));
    assert.equal(await email.inputValue(),'fixture-four@example.invalid','Hide and show preserve the page and its input');
    const sendCode=fourth.getByRole('button',{name:'Gửi mã',exact:true});
    if(process.env.MUSE_ELECTRON_HEADLESS==='1')await email.press('Enter');
    else await sendCode.click();
    await fourth.getByLabel('Mã xác nhận',{exact:true}).waitFor();
    await manager.getByRole('button',{name:'Nhập mã Muse 4',exact:true}).waitFor();
    assert.equal((await loginWindows()).length,profileIds.length);
    const otp=fourth.getByLabel('Mã xác nhận',{exact:true});
    await otp.fill('135791');
    if(process.env.MUSE_ELECTRON_HEADLESS==='1')await otp.press('Enter');
    else await fourth.getByRole('button',{name:'Xác nhận mã',exact:true}).click();
    const remaining=await until(async()=>{
      const values=await loginWindows();
      return values.length===profileIds.length-1&&values;
    },'The verified profile window did not close');
    assert.deepEqual(remaining.map(row=>row.id).sort((a,b)=>a-b),profileIds.slice(1));
    const final=await getStatus();
    assert.equal(final.accounts[3].authenticated,true);
    assert.ok(profileIds.slice(1).every(id=>!final.accounts[id-1].authenticated));
    assert.equal(await fourth.isClosed(),false,'The logged-in session remains open for the user’s jobs');
    assert.equal(fixture.state.otpChecksDuringPending||0,0);
  }finally{
    await desktop?.close();
    fixture.server.closeAllConnections();
    await new Promise(resolve=>fixture.server.close(resolve));
    await rm(profile,{recursive:true,force:true});
  }
});
