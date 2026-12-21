import { test } from 'node:test';
import assert from 'node:assert/strict';
import {parseAccountList} from '../src/account-import.ts';
import { parseScript, normalizeSettings, DEFAULT_SETTINGS, restoreWorkspace, createScenes, errorInfo, requestedDimensions, meetsResolution } from '../src/core.ts';

test('imports 500 accounts and validates the total number of lanes before applying it',()=>{
  const names=Array.from({length:500},(_,index)=>`Profile ${index+1}`);
  const full=parseAccountList('\uFEFF'+names.join('\r\n'));
  assert.deepEqual(full.labels,names);
  assert.equal(full.total,500);
  assert.deepEqual(parseAccountList('First\t10\nSecond').overrides,{'1':10});
  assert.throws(()=>parseAccountList(names.join('\n')+'\nAnother'),/500 tài khoản/);
  assert.throws(()=>parseAccountList(names.join('\n')+'\t2'),/501 luồng/);
  assert.throws(()=>parseAccountList('First\t11'),/Dòng 1/);
  assert.throws(()=>parseAccountList('First\nfirst\t2'),/trùng/);
});

test('SRT removes BOM, timestamps, indices and formatting while keeping multiline scene text', () => {
  assert.deepEqual(parseScript('\uFEFF1\r\n00:00:00,000 --> 00:00:04,000\r\n<b>Cảnh một</b>\r\nHàng hai\r\n\r\n2\r\n00:00:04,000 --> 00:00:08,000\r\nCảnh hai'), ['Cảnh một Hàng hai', 'Cảnh hai']);
});
test('TXT parses paragraphs and numbered lines without silently dropping overflow scenes', () => {
  assert.deepEqual(parseScript('1. Một\n2. Hai\n\n3. Ba'), ['Một\n2. Hai', 'Ba']);
  assert.deepEqual(parseScript('1. Một\n2. Hai'), ['Một', 'Hai']);
  assert.equal(parseScript(Array.from({ length: 12 }, (_, i) => `Cảnh ${i}`).join('\n')).length, 12);
  assert.deepEqual(parseScript('   '), []);
});
test('Veo keeps 8s while preserving requested HD/QHD/4K quality', () => {
  assert.equal(normalizeSettings({ ...DEFAULT_SETTINGS, model: 'Veo 3.1 - Lite' }).duration, 8);
  assert.equal(normalizeSettings({ ...DEFAULT_SETTINGS, model: 'Veo 3.1 - Fast' }).resolution, '720p');
  assert.equal(normalizeSettings({ ...DEFAULT_SETTINGS, model: 'Veo 3.1 - Fast', resolution: '4k' }).resolution, '4k');
  assert.equal(normalizeSettings({ ...DEFAULT_SETTINGS, duration: 10 }).duration, 10);
});
test('account assignments and prompts are retained while legacy identity fields are ignored', () => {
  const scenes = createScenes().map((scene, i) => ({ ...scene, accountId: i + 1, email: `old${i}@example.com`, prompt: `Prompt ${i + 1}` }));
  const restored = restoreWorkspace(JSON.stringify({ version: 1, scenes, settings: { shareUnassigned: false, sharedAccountId: 8 } }));
  assert.equal(restored.scenes.length, 10);
  assert.equal(restored.scenes[9].prompt, 'Prompt 10');
  assert.equal(restored.scenes[9].accountId, 10);
  assert.equal('email' in restored.scenes[9], false);
  assert.equal('sharedAccountId' in restored.settings, false);
  assert.equal('shareUnassigned' in restored.settings, false);
});
test('measured resolution distinguishes requested 2K/4K from lower-size output', () => {
  assert.deepEqual(requestedDimensions('4k', '9:16'), { width: 2160, height: 3840 });
  const image = { kind: 'image' as const, base64: '', url: '', mimeType: 'image/png', demo: false, requestedResolution: '4k' as const, aspectRatio: '16:9' as const, metadata: { width: 640, height: 360 } };
  assert.equal(meetsResolution(image), false);
  assert.equal(meetsResolution({ ...image, metadata: { width: 3840, height: 2160 } }), true);
  assert.equal(meetsResolution({ ...image, metadata: { width: 2160, height: 3840 } }), false);
  assert.equal(meetsResolution({ ...image, demo: true }), null);
});
test('workspace restore ignores stale videos, images, status and untrusted settings', () => {
  const scenes = createScenes().map(s => ({ ...s, video: { base64: 'fake' }, reference: { url: 'fake' }, status: 'running', prompt: 'restored' }));
  const restored = restoreWorkspace(JSON.stringify({ version: 1, scenes, settings: { model: 'made-up', duration: 90, mode: 'other' } }));
  assert.equal(restored.scenes[0].prompt, 'restored');
  assert.equal(restored.scenes[0].status, 'ready');
  assert.equal(restored.scenes[0].video, undefined);
  assert.equal(restored.scenes[0].reference, null);
  assert.equal(restored.settings.mode, 'muse');
  assert.equal(restored.settings.model, DEFAULT_SETTINGS.model);
  assert.equal(restoreWorkspace('{bad json').scenes.length, 10);
});
test('errors distinguish credit, filtering, service capacity and missing Muse integration', () => {
  assert.match(errorInfo(new Error('429 quota exhausted')).hint, /hạn mức/);
  assert.match(errorInfo('safety filter blocked').hint, /bộ lọc/);
  assert.match(errorInfo('503 overloaded').hint, /đang bận/);
  assert.match(errorInfo('MUSE_NOT_CONFIGURED').hint, /Muse AI/);
  assert.match(errorInfo('MUSE_COMPOSER_NOT_READY').hint, /Chưa tìm được ô nhập Message/);
  assert.match(errorInfo('MUSE_SESSION_CHECK_FAILED').hint, /Chưa cập nhật được phiên Muse/);
  assert.match(errorInfo('MUSE_NEW_CHAT_UNAVAILABLE').hint, /hàng đợi/);
  assert.doesNotMatch(errorInfo('MUSE_NEW_CHAT_UNAVAILABLE').hint, /^Dịch vụ đang bận/);
});

test('dynamic layouts restore up to forty slots and preserve hidden prompts while shrinking',()=>{
  const all=createScenes(40).map(scene=>({...scene,prompt:`Scene ${scene.id}`}));
  const restored=restoreWorkspace(JSON.stringify({version:1,settings:{...DEFAULT_SETTINGS,slotCount:20,requestedConcurrency:30},scenes:all}));
  assert.equal(restored.settings.slotCount,20);assert.equal(restored.settings.requestedConcurrency,10);assert.equal(restored.scenes.length,40);assert.equal(restored.scenes[39].prompt,'Scene 40');
  assert.equal(createScenes(30).length,30);assert.equal(createScenes(501).length,10);
  assert.equal(restoreWorkspace(JSON.stringify({version:1,scenes:Array(501).fill({prompt:'invalid'})})).scenes.length,10);
});

test('chosen shared account and per-slot assignments restore safely',()=>{
 const saved={version:1,scenes:createScenes().map((scene,i)=>({...scene,accountId:i===0?27:999})),settings:{singleAccountId:27,accountMode:'multiple'}};
 const restored=restoreWorkspace(JSON.stringify(saved));assert.equal(restored.settings.singleAccountId,27);assert.equal(restored.scenes[0].accountId,27);assert.equal(restored.scenes[1].accountId,2);
 saved.settings.singleAccountId=-1;assert.equal(restoreWorkspace(JSON.stringify(saved)).settings.singleAccountId,1);
});

test('nonconsecutive visible slots restore without changing the forty scene records',async()=>{
 const {visibleSlotIds,visibleWorkspace}=await import('../src/core.ts');
 const restored=restoreWorkspace(JSON.stringify({version:1,scenes:createScenes(40),settings:{accountMode:'multiple',multipleSlotIds:[7,3,1,4,3,999,'2',-1]}}));
 assert.deepEqual(visibleSlotIds(restored.settings),[1,3,4,7]);assert.deepEqual(visibleWorkspace(restored.scenes,restored.settings).map(s=>s.id),[1,3,4,7]);assert.equal(restored.scenes.length,40);
 assert.deepEqual(visibleSlotIds({...restored.settings,multipleSlotIds:[]}),[]);
 assert.equal(visibleSlotIds({...restored.settings,accountMode:'single',slotCount:40}).length,40);
});
