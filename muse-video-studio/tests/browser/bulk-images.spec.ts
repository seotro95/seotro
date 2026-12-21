import {readFile} from 'node:fs/promises';
import {test,expect} from '@playwright/test';

const png=await readFile(new URL('../../public/demo-image.png',import.meta.url));

test('bulk images fill only enabled cards in filename order and preserve slots for invalid files',async({page})=>{
  await page.addInitScript(()=>localStorage.setItem('muse-workstation-v1',JSON.stringify({
    version:1,settings:{slotCount:4,videoInput:'image'},
    scenes:Array.from({length:4},(_,i)=>({prompt:`Prompt ${i+1}`,enabled:i!==1}))
  })));
  await page.goto('/');
  const input=page.waitForEvent('filechooser');
  await page.getByRole('button',{name:'Nhập ảnh hàng loạt',exact:true}).click();
  const chooser=await input;
  expect(chooser.isMultiple()).toBe(true);
  await chooser.setFiles([
    {name:'frame-20.png',mimeType:'image/png',buffer:png},
    {name:'frame-10.png',mimeType:'image/png',buffer:png},
    {name:'frame-2.png',mimeType:'image/png',buffer:Buffer.from('invalid PNG')},
    {name:'frame-1.png',mimeType:'image/png',buffer:png}
  ]);
  await expect(page.getByTestId('scene-1').getByText('frame-1.png',{exact:true})).toBeVisible();
  await expect(page.getByTestId('scene-2').getByRole('button',{name:'+ Chọn ảnh nhân vật',exact:true})).toBeVisible();
  await expect(page.getByTestId('scene-3').getByRole('button',{name:'+ Chọn ảnh nhân vật',exact:true})).toBeVisible();
  await expect(page.getByTestId('scene-4').getByText('frame-10.png',{exact:true})).toBeVisible();
  await expect(page.getByLabel('Kịch bản cảnh 4',{exact:true})).toHaveValue('Prompt 4');
  await expect(page.getByText(/Đã nhập 2 ảnh.*ô 3 \(frame-2.png\).*Còn 1 ảnh/)).toBeVisible();
});
