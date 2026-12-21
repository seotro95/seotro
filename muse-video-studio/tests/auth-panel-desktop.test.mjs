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

test('the account table docks the official Muse form and reports OTP on the correct profile',{timeout:120000},async()=>{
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
    await studio.getByRole('button',{name:'Quản lý tài khoản',exact:true}).click();
    const manager=studio.getByRole('dialog',{name:'Quản lý tài khoản Muse',exact:true});

    await manager.getByRole('button',{name:'Đăng nhập Muse 2',exact:true}).click();
    const login=await until(()=>desktop.context().pages().find(page=>page.url()===service),'Muse 2 did not open');
    await shell.getByText(`Muse 02 · ${new URL(service).origin}`,{exact:true}).waitFor();
    let size=await desktop.evaluate(({BrowserWindow},urls)=>{
      const window=BrowserWindow.getAllWindows()[0];
      const views=window.contentView.children;
      const studio=views.find(view=>view.webContents?.getURL()===urls.studio)?.getBounds();
      const login=views.find(view=>view.webContents?.getURL()===urls.login)?.getBounds();
      return {studio,login,width:window.getContentSize()[0],windows:BrowserWindow.getAllWindows().length};
    },{studio:studio.url(),login:login.url()});
    assert.equal(size.windows,1,'The form and account table share the main window');
    assert.equal(size.login.x,size.studio.width);
    assert.equal(size.login.width+size.studio.width,size.width);
    assert.ok(size.login.x>0);

    await login.getByLabel('Email đăng nhập',{exact:true}).fill('fixture-two@example.invalid');
    await login.getByRole('button',{name:'Gửi mã',exact:true}).click();
    await login.getByLabel('Mã xác nhận',{exact:true}).waitFor();
    await manager.getByRole('button',{name:'Nhập mã Muse 2',exact:true}).waitFor();
    assert.equal(await manager.getByRole('button',{name:'Nhập mã Muse 3',exact:true}).count(),0);
    assert.equal(fixture.state.otpChecksDuringPending||0,0);

    await manager.getByRole('button',{name:'Đăng nhập Muse 3',exact:true}).click();
    await shell.getByText(`Muse 03 · ${new URL(service).origin}`,{exact:true}).waitFor();
    const other=await until(()=>desktop.context().pages().find(page=>page!==login&&page.url()===service),'Muse 3 did not open');
    assert.equal(await other.getByLabel('Mã xác nhận',{exact:true}).isVisible(),false);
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
    await manager.getByLabel('Tệp tài khoản TXT',{exact:true}).setInputFiles({
      name:'profiles.txt',mimeType:'text/plain',
      buffer:Buffer.from('fixture-two@example.invalid|discard-one|\r\nfixture-three@example.invalid |discard-two|')
    });
    const preview=manager.getByLabel('Danh sách tài khoản',{exact:true});
    await until(async()=>await preview.inputValue()==='fixture-two@example.invalid\nfixture-three@example.invalid',
      'Imported TXT did not preview only the emails');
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
  }finally{
    await desktop?.close();
    fixture.server.closeAllConnections();
    await new Promise(resolve=>fixture.server.close(resolve));
    await rm(profile,{recursive:true,force:true});
  }
});
