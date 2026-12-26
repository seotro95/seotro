import {accountLabelsFromText,isAccountEmail,parseAccountList} from './account-import.ts';
import {ProxyImport} from './ProxyImport.tsx';
import {parseProxyLine} from './proxy-import.ts';
import {outputStem} from '../output-names.mjs';
import {MAX_SLOTS,MAX_ACCOUNTS,MAX_ACCOUNT_LANES,MAX_LOGIN_WINDOWS,UI_WAIT_LIMIT_MS,STREAM_OPTIONS,isSlotCount,isLaneCount} from '../limits.mjs';
import React, { useEffect, useRef, useState,useMemo } from 'react';
import { createRoot } from 'react-dom/client';
import { Play, Download, FileText, Users, ShieldPlus, ImagePlus, ScanFace, WandSparkles, Clapperboard, X, Check, ChevronDown, RefreshCw, Square, Settings2, Activity, ArrowRight, Copy, Upload, FolderOpen, CircleAlert, Video, Link2, Trash2, Film, FlaskConical, CheckCheck, LoaderCircle } from 'lucide-react';
import { ADVENTURE, RUNWAY, MUSE_MODELS, visibleSlotIds, visibleWorkspace, normalizeSlotIds, accountForScene, normalizeSettings, restoreWorkspace, createScenes, parseScriptEntries, accountLayout, accountPool, normalizeAccountIds, normalizeLaneOverrides, lanesForAccount, errorInfo, meetsResolution, RENDER_KEYS,renderingSettings,sceneSettings } from './core.ts';
import type { Scene, Settings, Reference, Status, Mode, Output, MediaResult } from './core.ts';
import { generateVideo, generateImage, recoverGeneratedMedia, readSavedVideo, enhancePrompt, readImage, downloadVideo, downloadMediaBatch, chooseExportDirectory, releaseVideo, providerStatus, accountAction } from './provider.ts';
import { loadMedia, saveMedia, deleteMedia, clearMedia, deleteVideoMedia } from './media-library.ts';
import type { SavedMedia } from './media-library.ts';
import {parseAutomationBatch,apiError} from './automation.ts';
import{MediaQueue}from'../media-queue.mjs';
import{withinDeadline}from'./request-deadline.ts';
import{readScriptFiles,parseScriptFiles}from'./script-files.ts';
import type{ScriptFile}from'./script-files.ts';
import{queueFiles,loadScriptQueue,saveScriptQueue}from'./script-queue.ts';
import type{QueueFile}from'./script-queue.ts';
import './styles.css';

const STORAGE = 'muse-workstation-v1';
const proxyRegions=new Intl.DisplayNames(['vi'],{type:'region',fallback:'none'});
function proxyCountryName(code?:string){
  if(!code||!/^[A-Z]{2}$/.test(code))return '';
  const name=proxyRegions.of(code);
  return name?`${name} (${code})`:code;
}
const statusNames: Record<Status, string> = { ready: 'Sẵn sàng', queued: 'Đang chờ', running: 'Đang tạo', done: 'Hoàn tất', error: 'Lỗi', cancelled: 'Đã dừng' };
type WorkspaceScene = Pick<Scene,'prompt'|'outputName'|'enabled'|'syncSelected'|'renderSettings'|'accountId'>;
type Log = { time: string; scene: string; raw: string; hint: string };
type ModalName = 'account-proxy-import' | 'proxy-import' | 'import' | 'accounts' | 'diagnostics' | 'api' | 'clear-media' | 'clear-videos' | null;
type Balance = { valueText: string; unit: 'token' | 'credit'; label: string; observedAt: string; source: string };
type AccountSession = {parallelStrategy?:'workers'|'shared-conversation';concurrencyWarning?:string;queued?:number; persistence?:{savedAt:number|null;hasSession:boolean}; executionConcurrency?:number; proxy?:{slots?:Record<number,NonNullable<AccountSession['proxy']>>;exitIP?:string;exitCountry?:string;ipState?:string;ipError?:string;ipCheckedAt?:string;supported:boolean;enabled:boolean;server:string;hasUsername:boolean;hasPassword:boolean};persistenceMessage?:string;label?: string; running?: number; balance?: Balance | null; id: number; state: string; authenticated: boolean; sessionAuthenticated?: boolean; composerReady?: boolean; connectionMessage?: string; checkedAt: string | null; active: boolean };
type ProviderStatus = {canRecoverMedia?:boolean;version?:string;executionAccountId?:number;restoringSessions?:boolean; preferredConcurrency?: number; multiAccount?: boolean; museConfigured: boolean; busy: boolean; transport?: 'browser' | 'adapter'; accounts?: AccountSession[]; embeddedLogin?: boolean; activeRequests?: number; maxConcurrency?: number; executionConcurrency?: number; concurrencyWarning?: string; concurrencyProbe?: {requested:number;checked:number;state:string}; workerProgress?: { accountId?:number; submissionGroupId?:string; composerReleased?:boolean; previousPhase?:string; sentAt?:number; submittedAt?:number; batchId: string | null; sceneId: number | null; output: string; phase: string; submitted: boolean; active: boolean; startedAt?:number; observation?:{checkedAt:string;messageAcknowledged:boolean;assistantReplies:number;visibleVideos:number;visibleImages:number;matchedMedia:boolean;matchedCount?:number;unmatchedCount?:number;captionLinked?:number;recoveryOnly?:boolean;streaming:boolean;replyScope:string;reply:string;batchSize?:number;messagesSent?:number;waitLimitSeconds?:number} }[] };
type RenderJob = { deadline?:number; submissionGroup?:{id:string;size:number}; accountId: number; requestedLanes?:number; scene: Scene; settings: Settings; action: 'render' | 'enhance' | 'recover'; control: AbortController; started: boolean; preparing?:boolean; scriptEntryId?:string };
type RenderBatch = { control: AbortController; batchId: string; completed: number; failed: number; cancelled: number; loginRequired: boolean; videoQuotaAccounts:Map<number,string>; preparationQueue:MediaQueue; preparations:Map<number,Promise<{accountId:number;lanes:number;error?:string}>> };
const hasVerifiedSession = (account?: AccountSession) => Boolean(account?.sessionAuthenticated ?? account?.authenticated);
const sessionName = (account?: AccountSession) => !account ? 'Chưa kết nối' : account.state==='workspace_unavailable'?'Đã xác minh · chưa mở được Message':hasVerifiedSession(account) ? account.active ? 'Đã xác minh' : 'Phiên đã lưu' : account.state === 'awaiting_code' ? 'Đang chờ mã xác nhận' : account.state === 'check_failed' ? 'Chưa xác minh được phiên' : account.state === 'login_open' ? 'Chờ đăng nhập' : account.state === 'saved' || account.state === 'session_saved' ? 'Cần kiểm tra phiên' : 'Chưa kết nối';
function load() { try { return restoreWorkspace(localStorage.getItem(STORAGE)); } catch { return restoreWorkspace(null); } }
const recoveryMode = new URLSearchParams(location.search).get('recovery') === '1';
window.museTransport?.rendererStage?.('workspace');
const initial = load();
function referenceKey(scene: Scene, config: Settings) {
  config=sceneSettings(config,scene);
  return config.r2v || config.output === 'video' ? scene.reference?.id || (config.output === 'video' && config.videoInput === 'image' ? scene.image?.savedId : undefined) : undefined;
}
function matchesRequest(entry: SavedMedia | undefined, scene: Scene, config: Settings) {
  config=sceneSettings(config,scene);
  const previous = entry?.settings;
  if (!entry || !previous || entry.prompt !== scene.prompt || entry.referenceId !== referenceKey(scene, config)) return false;
  if(entry.accountId!==undefined&&config.mode==='muse'&&entry.accountId!==accountForScene(scene,config))return false;
  const keys: (keyof Settings)[] = ['mode', 'output', 'modifier', 'aspectRatio', 'r2v', ...(config.output === 'image' ? ['imageResolution'] as const : ['resolution', 'model', 'duration', 'videoInput'] as const)];
  return keys.every(key => previous[key] === config[key]);
}

function scrollProxyForm(node:HTMLElement|null){node?.scrollIntoView({block:'start'})}
function Modal({ title, eyebrow, children, close, wide = false }: { title: string; eyebrow: string; children: React.ReactNode; close: () => void; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const dialog = ref.current!; const previous = document.activeElement as HTMLElement;
    dialog.showModal(); return () => { dialog.close(); previous?.focus(); };
  }, []);
  return <dialog ref={ref} className={`modal${wide ? ' wide-modal' : ''}`} onCancel={e => { e.preventDefault(); close(); }} onClick={e => { if (e.target === e.currentTarget) close(); }} aria-labelledby="modal-title">
    <header className="modal-head"><div><span className="eyebrow">{eyebrow}</span><h2 id="modal-title">{title}</h2></div><button className="icon-button" aria-label="Đóng" onClick={close}><X size={19}/></button></header>
    {children}
  </dialog>;
}

function App() {
  const [quotaWarnings,setQuotaWarnings]=useState<Record<number,string>>({});
  const accountStateName=(account?:AccountSession)=>account&&quotaWarnings[account.id]
    ? quotaWarnings[account.id]+' · '+sessionName(account) : sessionName(account);

  useEffect(()=>{window.museTransport?.rendererStage?.('interface');window.museTransport?.rendererState?.('ready')},[]);
  const [scenes, setScenes] = useState(()=>createScenes(MAX_SLOTS).map((scene,index)=>initial.scenes[index]||scene));
  const scenesRef = useRef(scenes);
  const lastWorkspaceSave = useRef<{scenes:WorkspaceScene[];settings:Settings}>(undefined);
  const [settings, setSettings] = useState(initial.settings);
  const settingsRef = useRef(settings);
  const museLanes = useRef(1);
  const accountLanes=useRef(new Map<number,number>());
  const sharedAccounts=useRef(new Set<number>());
  const [globalImage, setGlobalImage] = useState<Reference | null>(null);
  const [library, setLibrary] = useState<SavedMedia[]>([]);
  const libraryRef = useRef(library);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryReady,setLibraryReady]=useState(false);
  const [deletingMedia, setDeletingMedia] = useState<string | null>(null);
  const [modal, setModal] = useState<ModalName>(null);
  const [apiConfig,setApiConfig] = useState<{enabled:boolean;listening:boolean;port:number;key:string;address:string;error:string}|null>(null);
  const [apiPort,setApiPort] = useState('8790');
  const [apiBusy,setApiBusy] = useState(false);
  const [apiErrorText,setApiErrorText] = useState('');
  const [apiShowKey,setApiShowKey] = useState(false);
  const clearingAll=useRef(false);
  const automationMutating=useRef(false);
  const automationHandler=useRef<(action:string,data:any)=>Promise<any>>(async()=>{throw apiError(503,'Studio đang tải')});
  const [viewer, setViewer] = useState<{ id: number; media: MediaResult } | null>(null);
  const [viewerNatural, setViewerNatural] = useState(false);
  const [busy, setBusy] = useState(false);
  const [batch, setBatch] = useState(false);
  const [cancelling, setCancelling] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [singleDownloads,setSingleDownloads]=useState(0);
  const singleDownloadsRef=useRef(0);
  const [imageBusy, setImageBusy] = useState(false);
  const [logs, setLogs] = useState<Log[]>([]);
  const [notice, setNotice] = useState('');
  const [importText, setImportText] = useState('');
  const [scriptFiles,setScriptFiles]=useState<QueueFile[]>([]);
  const scriptFilesRef=useRef<QueueFile[]>([]),scriptWrites=useRef(Promise.resolve());
  const [scriptImportSaving,setScriptImportSaving]=useState(false);
  const [scriptQueueLoading,setScriptQueueLoading]=useState(true);
  const [scriptQueueActive,setScriptQueueActive]=useState(false);
  const scriptRun=useRef<{ids:string[];settings:Settings}|null>(null),scriptFeeding=useRef(false);
  const scriptSlots=useRef(new Map<number,string>());
  const queueNeedsFullWrite=useRef(false);
  const [openQueueFiles,setOpenQueueFiles]=useState<Record<string,boolean>>({});
  const [queueHidden,setQueueHidden]=useState(()=>{
    try{return localStorage.getItem('muse.queueHidden')==='1'}catch{return false}
  });
  function toggleQueue(){
    setQueueHidden(!queueHidden);
    try{localStorage.setItem('muse.queueHidden',queueHidden?'0':'1')}catch{/* Keep the in-session choice. */}
  }
  const [queuePages,setQueuePages]=useState<Record<string,number>>({});

  const [importSources,setImportSources]=useState<ScriptFile[]>([]);
  const [importSourceIndex,setImportSourceIndex]=useState(0);
  const [importReading,setImportReading]=useState(false);
  const importReadId=useRef(0);
  const [status, setStatus] = useState<ProviderStatus | null>(null);
  const [connectingId, setConnectingId] = useState<number | null>(null);
  const [sessionRefreshPending,setSessionRefreshPending] = useState(false);
  const [statusLoading, setStatusLoading] = useState(true);
  const [statusError, setStatusError] = useState('');
  const [connectionError, setConnectionError] = useState('');
  const [selectedAccount, setSelectedAccount] = useState(initial.settings.singleAccountId??1);
  const [focusedScene,setFocusedScene]=useState(1);
  const [proxyScene,setProxyScene]=useState<number>();
  const [proxyAccount,setProxyAccount]=useState<number|null>(null);
  const [proxyDraft,setProxyDraft]=useState({enabled:false,server:'',username:'',password:'',replaceCredentials:false});
  const [proxyBusy,setProxyBusy]=useState(false);const [proxyError,setProxyError]=useState('');
  const [accountList, setAccountList] = useState('');
  const [accountImportStart,setAccountImportStart]=useState('1');
  const [autoAssignAccounts,setAutoAssignAccounts]=useState(true);
  const [scenePage,setScenePage]=useState(0);
  const [accountQuery,setAccountQuery]=useState('');
  const accountTable=useRef<HTMLDivElement>(null);
  const [openAccountDetails,setOpenAccountDetails]=useState<Set<number>>(()=>new Set());
  const [markedAccounts,setMarkedAccounts]=useState<Set<number>>(()=>new Set());
  const [accountImportError,setAccountImportError]=useState('');
  const [accountCheckMessage,setAccountCheckMessage]=useState('');
  const [accountFileReading,setAccountFileReading]=useState(false);
  const [savingAccounts,setSavingAccounts]=useState(false);
  const [dataInfo,setDataInfo]=useState<{directory:string;stable:boolean;importSupported:boolean}|null>(null);
  const [dataBusy,setDataBusy]=useState(false);
  const [composerCheck, setComposerCheck] = useState<{ message: string; error?: string; details?: unknown } | null>(null);
  const [diagnosticBusy, setDiagnosticBusy] = useState(false);
  const [diagnostic, setDiagnostic] = useState<{ message: string; error?: string } | null>(null);
  const [diagnosticConsent, setDiagnosticConsent] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const renderJobs = useRef(new Map<number, RenderJob>());
  const renderBatch = useRef<RenderBatch | null>(null);
  const statusPending = useRef(false);
  const imageInput = useRef<HTMLInputElement>(null);
  const batchImageInput = useRef<HTMLInputElement>(null);
  const imageTarget = useRef<number | 'global'>('global');
  const fileInput = useRef<HTMLInputElement>(null);
  const locked = diagnosticBusy || imageBusy || connectingId !== null || libraryLoading || deletingMedia !== null || Boolean(status?.restoringSessions)||proxyBusy||dataBusy;
  const renderLocked = locked || (busy && !renderBatch.current) || cancelling;
  const connectionLocked = locked || [...renderJobs.current.values()].some(job => job.settings.mode === 'muse');
  const activeSlotIds=visibleSlotIds(settings);
  const slotCount=activeSlotIds.length;
  const visibleScenes=visibleWorkspace(scenes,settings);
  const scenePageSize=visibleScenes.length>100?40:Math.max(1,visibleScenes.length);
  const scenePages=Math.max(1,Math.ceil(visibleScenes.length/scenePageSize));
  const currentScenePage=Math.min(scenePage,scenePages-1);
  const sceneCards=visibleScenes.slice(currentScenePage*scenePageSize,(currentScenePage+1)*scenePageSize);
  const accountsById=useMemo(()=>new Map(status?.accounts?.map(account=>[account.id,account])),[status?.accounts]);
  const accountSearch=accountQuery.trim().toLowerCase();
  const filteredAccounts=(status?.accounts||[]).filter(account=>!accountSearch||
    `${account.id} ${account.label}`.toLowerCase().includes(accountSearch));
  const markedProfiles=(status?.accounts||[]).filter(account=>markedAccounts.has(account.id));
  const markedAccountIds=markedProfiles.map(account=>account.id).sort((first,second)=>first-second);
  const accountLineCount=useMemo(()=>accountList.split(/\r\n?|\n/).filter(line=>line.trim()).length,[accountList]);
  const showAccountRange=markedProfiles.length>0&&accountLineCount>markedProfiles.length;
  const accountRangeStart=showAccountRange?Number(accountImportStart):1;
  const accountRangeValid=!showAccountRange||(Number.isInteger(accountRangeStart)&&accountRangeStart>=1&&accountRangeStart<=accountLineCount);
  const accountRangeEnd=Math.min(accountLineCount,accountRangeStart+markedProfiles.length-1);
  const allMatchesMarked=filteredAccounts.length>0&&filteredAccounts.every(account=>markedAccounts.has(account.id));
  const someMatchesMarked=filteredAccounts.some(account=>markedAccounts.has(account.id));
  const pendingLogins=markedProfiles.filter(account=>!hasVerifiedSession(account)&&
    (!account.persistence?.hasSession||['login_open','awaiting_code','check_failed'].includes(account.state)));
  const openLoginWindows=window.museTransport?.openLoginWindows;
  const editingScene=visibleScenes.find(scene=>scene.id===focusedScene)||visibleScenes[0]||scenes[0];
  const editingSettings=sceneSettings(settings,editingScene);
  const syncIds=visibleScenes.filter(scene=>scene.syncSelected!==false).map(scene=>scene.id);
  const standardMode=settings.accountPlanMode==='standard';
  const expandedMode=!standardMode;
  const requestedLanes=standardMode?1:Math.min(MAX_ACCOUNT_LANES,settings.requestedConcurrency??1);
  const selectedAccountIds=accountPool(settings);
  const accountPlanTotal=selectedAccountIds.reduce((sum,id)=>sum+lanesForAccount(settings,id),0);
  const done = visibleScenes.filter(s => s[settings.output]).length;
  const outputLabel = settings.output === 'image' ? 'ảnh' : 'video';
  const enabled = visibleScenes.filter(s => s.enabled).length;
  const parsedSources=useMemo(()=>parseScriptFiles(importSources),[importSources]);
  const parsed = useMemo(()=>importSources.length?parsedSources.flatMap(source=>source.entries):parseScriptEntries(importText),[parsedSources,importSources.length,importText]);
  const expandFileQueue=importSources.length>1&&parsed.length>slotCount&&activeSlotIds.length>0&&activeSlotIds.every((id,index)=>id===index+1);
  const importCapacity=settings.accountMode==='multiple'&&!expandFileQueue?slotCount:MAX_SLOTS;
  const importIds=settings.accountMode==='multiple'&&!expandFileQueue?activeSlotIds:Array.from({length:Math.max(slotCount,Math.min(MAX_SLOTS,parsed.length))},(_,i)=>i+1);
  const canImport = !importReading&&parsed.length > 0 && parsed.length <= importCapacity;
  const usingBrowser = status?.transport === 'browser';
  const embeddedLogin = Boolean(status?.embeddedLogin);
  const loginPlace = embeddedLogin ? 'tab Muse ngay trong tool' : 'cửa sổ Chrome/Edge của chế độ web';
  const runningCount = scenes.filter(scene => scene.status === 'running').length;
  const videoResultCount=new Set([...library.filter(entry=>entry.media.kind==='video').map(entry=>entry.id),...scenes.flatMap(scene=>scene.video?[scene.video.savedId||scene.video.url]:[])]).size;
  const savedResultIds=useMemo(()=>new Set(library.map(entry=>entry.id)),[library]);
  const historyByScene=useMemo(()=>{
    const histories=new Map<number,SavedMedia[]>();
    for(const entry of library){
      if(entry.media.kind!==settings.output)continue;
      const history=histories.get(entry.sceneId);
      if(history)history.push(entry);
      else histories.set(entry.sceneId,[entry]);
    }
    return histories;
  },[library,settings.output]);
  const queueResultsReady=libraryReady&&!scriptQueueLoading&&!recoveryMode;
  const queueResultAvailable=(entry:QueueFile['entries'][number])=>entry.state==='done'&&(!queueResultsReady||Boolean(entry.savedId&&savedResultIds.has(entry.savedId)));
  const clearVideosLocked=recoveryMode||!libraryReady||locked||busy||batch||cancelling||downloading||singleDownloads>0||scriptQueueLoading||scriptImportSaving||importReading||scriptQueueActive||scriptFeeding.current||Boolean(scriptRun.current)||Boolean(controller.current)||renderJobs.current.size>0||Boolean(status?.activeRequests)||Boolean(status?.workerProgress?.some(stage=>stage.active))||clearingAll.current;
  const multipleAccounts = settings.accountMode === 'multiple';
  const accountFor = (id: number) => accountForScene(scenesRef.current.find(scene=>scene.id===id)??{id},settingsRef.current);
  const primaryExecution=status?.accounts?.find(account=>account.id===(settings.singleAccountId??1))?.executionConcurrency||((status?.executionAccountId??1)===(settings.singleAccountId??1)?status?.executionConcurrency||1:1);
  const executionLanes = settings.mode==='demo'||!usingBrowser?slotCount:multipleAccounts?[...new Set(visibleScenes.map(scene=>accountFor(scene.id)))].reduce((sum,id)=>sum+(hasVerifiedSession(status?.accounts?.find(account=>account.id===id))?Math.min(lanesForAccount(settings,id),status?.accounts?.find(account=>account.id===id)?.executionConcurrency||1):0),0):Math.max(1,Math.min(MAX_ACCOUNT_LANES,primaryExecution));
  museLanes.current=!usingBrowser?MAX_SLOTS:Math.max(1,Math.min(MAX_ACCOUNT_LANES,primaryExecution));
  const actualProgress = status?.workerProgress?.filter(stage => stage.batchId === renderBatch.current?.batchId) || [];
  const museAccount = status?.accounts?.find(account => account.id === selectedAccount);
  const primaryAccount = status?.accounts?.find(account => account.id === (settings.singleAccountId??1));
  const balanceAccount = museAccount;
  const sessionVerified = hasVerifiedSession(museAccount);
  const providerReady = settings.mode === 'demo' || Boolean(status?.museConfigured && (!usingBrowser ? !multipleAccounts : multipleAccounts ? status?.multiAccount && status.accounts?.some(hasVerifiedSession) : hasVerifiedSession(primaryAccount)));
  const accountReady = (scene: Scene,config=settingsRef.current) => config.mode==='demo'||Boolean(status?.museConfigured&&(!usingBrowser ? config.accountMode!=='multiple' : hasVerifiedSession(status?.accounts?.find(account=>account.id===accountForScene(scene,config)))));
  const sourceReady = (scene: Scene,config=settingsRef.current) => {config=sceneSettings(config,scene);return config.output!=='video'||config.videoInput!=='image'||Boolean(scene.reference||scene.image)};
  const renderBlocked = !providerReady;
  const connectionProblem = statusLoading ? 'Đang đọc cấu hình kết nối từ máy chủ…' : statusError ? 'Không đọc được cấu hình máy chủ. Kiểm tra cửa sổ chạy tool rồi bấm Đọc cấu hình.' : usingBrowser ? (multipleAccounts ? 'Đăng nhập các tài khoản Muse 01–40. Mỗi ô chạy trên tài khoản đã chọn; ô chưa đăng nhập sẽ được bỏ qua.' : primaryAccount?.connectionMessage) || `Đăng nhập một tài khoản Muse trong ${loginPlace} rồi Kiểm tra phiên. Các ô sử dụng duy nhất phiên này.` : 'Chưa cấu hình adapter Muse riêng. Chọn kết nối trình duyệt trong cấu hình máy chủ để đăng nhập bằng Chrome/Edge.';

  async function refreshStatus(showLoading = true) {
    if (statusPending.current) return;
    statusPending.current = true;
    if (showLoading) setStatusLoading(true);
    setStatusError('');
    try{
      const result=await providerStatus();
      for(const account of result.accounts||[]){
        accountLanes.current.set(account.id,account.executionConcurrency||1);
        if(account.parallelStrategy==='shared-conversation')sharedAccounts.current.add(account.id);
        else if(account.parallelStrategy==='workers')sharedAccounts.current.delete(account.id);
      }
      const currentBatch=renderBatch.current?.batchId;
      setStatus(result);
      if(result.accounts?.some(hasVerifiedSession))setConnectionError('');
      if(currentBatch)pumpRenders();
    }
    catch (e) { setStatus(null); setStatusError(errorInfo(e).raw); }
    finally { setStatusLoading(false); statusPending.current = false; }
  }
  function requireProvider() {
    const config=settingsRef.current;
    if(config.mode==='demo'||(status?.museConfigured&&(!usingBrowser?config.accountMode!=='multiple':config.accountMode==='multiple'?status.accounts?.some(hasVerifiedSession):hasVerifiedSession(primaryAccount))))return true;
    setModal(usingBrowser ? 'accounts' : 'diagnostics'); setNotice(connectionProblem); return false;
  }
  async function selectAccount(id: number) {
    if(connectionLocked)return;
    setSelectedAccount(id);setConnectingId(id);
    try {await accountAction('select',{accountId:id})}catch(error){setNotice(logError(error,'Chọn tài khoản').raw)}finally{setConnectingId(null)}
  }
  async function connectAccount(check=false,id=selectedAccount) {
    if (connectionLocked) return;
    setSelectedAccount(id); setConnectingId(id);
    setConnectionError('');
    if (!check) setComposerCheck(null);
    try {
      const result = await accountAction(check?'check':'connect',{accountId:id});
      setStatus(current => current ? { ...current, accounts: result.accounts } : current);
      const account = result.accounts.find((account: AccountSession) => account.id === id);
      setNotice(account?.connectionMessage || (hasVerifiedSession(account) ? 'Đã xác minh phiên tài khoản Muse đang chọn.' : `Đăng nhập trực tiếp trên trang Muse trong ${loginPlace}, rồi quay về Studio bấm Kiểm tra phiên.`));
    } catch (e) { const info = logError(e, 'Kết nối Muse'); setConnectionError(info.raw); setNotice(info.raw); }
    finally { setConnectingId(null); void refreshStatus(false); }
  }

  async function saveAccounts(){
    if(savingAccounts)return;setSavingAccounts(true);
    try{const result=await accountAction('save');setStatus(current=>current?{...current,accounts:result.accounts}:current);setNotice(`Đã ghi ${result.saved} hồ sơ có dữ liệu phiên trên máy. Xem trạng thái lưu của từng tài khoản.`)}catch(error){setNotice(logError(error,'Lưu tất cả tài khoản').raw)}finally{setSavingAccounts(false)}
  }
  useEffect(()=>{if(modal!=='accounts')return;if(!accountList.trim())setAccountList(status?.accounts?.slice(0,Math.max(0,...status.accounts.filter(account=>account.label&&!/^Muse \d{2,3}$/.test(account.label)).map(account=>account.id))).map(account=>{const lanes=lanesForAccount(settingsRef.current,account.id);return account.label+(lanes>1?'\t'+lanes:'');}).join('\n')||'');void window.museTransport?.dataControl?.('info').then(setDataInfo).catch(()=>{});},[modal]);
  async function importOldData(){if(!window.museTransport?.dataControl||dataBusy)return;setDataBusy(true);try{const result=await window.museTransport.dataControl('import');if(result.restarting)setNotice('Đã sao chép hồ sơ bản cũ. Tool đang mở lại với dữ liệu đã chuyển.')}catch(error){setNotice(logError(error,'Chuyển dữ liệu bản cũ').raw)}finally{setDataBusy(false)}}
  function toggleMatchingAccounts(){
    setMarkedAccounts(current=>{
      const next=new Set(current);
      for(const account of filteredAccounts){
        if(allMatchesMarked)next.delete(account.id);
        else next.add(account.id);
      }
      return next;
    });
  }
  function markAccount(id:number,checked:boolean){
    setMarkedAccounts(current=>{
      const next=new Set(current);
      if(checked)next.add(id);
      else next.delete(id);
      return next;
    });
  }
  function toggleAccountDetails(id:number,open:boolean){
    setOpenAccountDetails(current=>{
      if(current.has(id)===open)return current;
      const next=new Set(current);
      if(open)next.add(id);
      else next.delete(id);
      return next;
    });
  }
  async function checkMarkedAccounts(){
    if(connectionLocked||!markedProfiles.length)return;
    setConnectingId(selectedAccount);
    setAccountCheckMessage('Đang kiểm tra các phiên đã lưu…');
    try{
      const result=await accountAction('check-saved',{accountIds:markedProfiles.map(account=>account.id)});
      setStatus(current=>current?{...current,accounts:result.accounts}:current);
      setAccountCheckMessage(`Đã xác minh ${result.verified}/${result.checked} phiên. ${result.skipped} hồ sơ cần mở đăng nhập.`);
    }catch(error){setAccountCheckMessage(logError(error,'Kiểm tra phiên đã chọn').raw);}
    finally{setConnectingId(null);}
  }
  async function openMarkedLogins(){
    if(connectionLocked||!pendingLogins.length)return;
    if(!openLoginWindows){
      void connectAccount(false,pendingLogins[0].id);
      return;
    }
    if(pendingLogins.length>MAX_LOGIN_WINDOWS){
      setAccountCheckMessage(`Chọn tối đa ${MAX_LOGIN_WINDOWS} hồ sơ cần đăng nhập cùng lúc.`);
      return;
    }
    setConnectingId(selectedAccount);
    setAccountCheckMessage('Đang mở các cửa sổ đăng nhập Muse…');
    try{
      const {opened,failed}=await openLoginWindows(pendingLogins.map(account=>account.id));
      const messages=[];
      if(opened.length)messages.push(`Đã mở ${opened.length} cửa sổ. Nếu Muse có lựa chọn dùng mật khẩu, cuộn xuống trong biểu mẫu để chọn.`);
      if(failed.length)messages.push(`Chưa mở được hồ sơ ${failed.join(', ')}. Kiểm tra mạng hoặc proxy rồi thử lại.`);
      setAccountCheckMessage(messages.join(' ')||'Các hồ sơ đã có phiên Muse.');
    }catch(error){
      setAccountCheckMessage(errorInfo(error).raw.replace(/^Error invoking remote method '[^']+': Error: /,''));
    }finally{setConnectingId(null);void refreshStatus(false);}
  }
  async function readAccountList(file:File){
    setAccountImportError('');
    setAccountFileReading(true);
    try{
      if(file.size>256*1024)throw new Error('Danh sách tài khoản tối đa 256 KB.');
      const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      const plan=parseAccountList(accountLabelsFromText(text));
      setAccountList(plan.labels.map((label,index)=>plan.overrides[index+1]?`${label}\t${plan.overrides[index+1]}`:label).join('\n'));
      setAccountImportStart('1');
      if(autoAssignAccounts&&markedAccountIds.length)await saveAccountLabels(plan,markedAccountIds);
    }catch(error){
      setAccountImportError(error instanceof TypeError?'Chọn tệp TXT mã hóa UTF-8.':errorInfo(error).raw);
    }finally{setAccountFileReading(false);}
  }
  async function pasteAccountLabels(event:React.ClipboardEvent<HTMLTextAreaElement>){
    const text=event.clipboardData.getData('text/plain');
    const {selectionStart,selectionEnd}=event.currentTarget;
    const replacingList=!accountList.trim()||(selectionStart===0&&selectionEnd===accountList.length);
    const autoAssign=autoAssignAccounts&&markedAccountIds.length>0&&replacingList&&Boolean(text.trim());
    if(!text.includes('|')&&!autoAssign)return;
    event.preventDefault();
    setAccountImportError('');
    try{
      const labels=accountLabelsFromText(text);
      setAccountList(replacingList?labels:accountList.slice(0,selectionStart)+labels+accountList.slice(selectionEnd));
      setAccountImportStart('1');
      if(autoAssign)await saveAccountLabels(parseAccountList(labels),markedAccountIds);
    }catch(error){setAccountImportError(errorInfo(error).raw);}
  }
  async function copyProfileEmail(account:AccountSession){
    if(!isAccountEmail(account.label))return;
    try{
      await navigator.clipboard.writeText(account.label);
      setAccountCheckMessage(`Đã sao chép email của hồ sơ ${account.id}.`);
    }catch{setAccountCheckMessage('Không truy cập được bảng nhớ tạm. Bạn có thể chép email từ tên hồ sơ.');}
  }
  function proxyFor(id:number,scene?:number){
    const account=accountsById.get(id)?.proxy;
    return scene?account?.slots?.[scene]:account;
  }
  const editingProxy=proxyAccount===null?undefined:proxyFor(proxyAccount,proxyScene);
  const effectiveProxyScene=editingProxy?.enabled?proxyScene:undefined;
  const effectiveEditingProxy=proxyAccount===null?undefined:proxyFor(proxyAccount,effectiveProxyScene);
  function proxyButton(id:number,scene?:number,picker=false){
    const own=proxyFor(id,scene);
    const proxy=own||proxyFor(id);
    const state=proxy?.enabled?proxy.ipState||'unknown':'off';
    const label=state==='ready'?'Đang hoạt động':state==='error'?'Lỗi kết nối':state==='checking'?'Đang kiểm tra':state==='off'?'Chưa đặt':'Chưa kiểm tra';
    const address=proxy?.server?.replace(/^https?:\/\//,'');
    const title=[label,proxy?.server,proxy?.exitIP,proxyCountryName(proxy?.exitCountry),proxy?.ipError,proxy?.ipCheckedAt&&new Date(proxy.ipCheckedAt).toLocaleString('vi-VN')].filter(Boolean).join(' · ');
    return <button type="button" className={'proxy-badge proxy-'+state}
      aria-label={scene?`Proxy cảnh ${scene}`:picker?`Proxy tài khoản chạy ${id}`:`Proxy Muse ${id}`}
      title={title} disabled={connectionLocked||!proxy?.supported} onClick={()=>openProxy(id,scene)}>
      <i aria-hidden="true"/><span>{scene?(own?'Ô '+scene:'Muse '+String(id).padStart(2,'0'))+' · ':''}{address||'Thêm proxy'}</span>
      {state!=='off'&&<small>{state==='ready'&&proxy?.exitCountry?`${proxy.exitCountry} · ${label}`:label}</small>}
    </button>;
  }
  function openProxy(id:number,scene?:number){
    const proxy=proxyFor(id,scene);
    setProxyScene(scene);setProxyAccount(id);setProxyError('');
    setProxyDraft({enabled:proxy?.enabled||false,server:proxy?.server||'',username:'',password:'',replaceCredentials:false});
    setModal('accounts');
  }
  function closeProxy(){
    setProxyAccount(null);setProxyDraft({enabled:false,server:'',username:'',password:'',replaceCredentials:false});
    setProxyScene(undefined);
  }
  function splitProxy(value:string){
    try{
      const entry=parseProxyLine(value);
      if(entry.username){
        setProxyDraft({enabled:true,...entry,replaceCredentials:true});
        setProxyError('');
        return true;
      }
    }catch{/* Keep incomplete input editable. */}
    return false;
  }
  async function saveProxy(){
    if(proxyAccount===null||connectionLocked)return;
    setProxyBusy(true);setProxyError('');
    try{
      const inline=proxyDraft.enabled&&(/[@|]/.test(proxyDraft.server)||/:\d+:[^:]+:/.test(proxyDraft.server))?parseProxyLine(proxyDraft.server):null;
      const result=await accountAction('proxy',{accountId:proxyAccount,proxyScene,proxy:{
        enabled:proxyDraft.enabled,server:proxyDraft.server,
        ...(inline|| (proxyDraft.replaceCredentials?{username:proxyDraft.username,password:proxyDraft.password}:{}))
      }});
      setStatus(current=>current?{...current,accounts:result.accounts}:current);
      const account=result.accounts.find((row:AccountSession)=>row.id===proxyAccount)?.proxy;
      const saved=proxyScene?account?.slots?.[proxyScene]:account;
      setNotice(saved?.ipError|| (proxyScene?'Đã lưu cấu hình ô '+proxyScene:'Đã lưu proxy. Bấm Kiểm tra phiên để kết nối lại Muse.'));
      closeProxy();
    }catch(error){setProxyError(errorInfo(error).raw)}finally{setProxyBusy(false)}
  }
  async function checkProxyIP(id:number,scene?:number){
    if(connectionLocked)return;setProxyBusy(true);setProxyError('');
    try{
      const result=await accountAction('proxy-ip',{accountId:id,proxyScene:scene});
      setStatus(current=>current?{...current,accounts:result.accounts}:current);
      if(result.proxy.ipState!=='ready'){setNotice(result.proxy.ipError||'Chưa xác nhận được IP proxy.');return;}
      const country=proxyCountryName(result.proxy.exitCountry)||'Chưa xác định quốc gia';
      setNotice(`IP thoát Muse ${id}${scene?` · Ô ${scene}`:''} · ${result.proxy.exitIP} · ${country}`);
    }catch(error){setProxyError(errorInfo(error).raw)}finally{setProxyBusy(false)}
  }
  async function importAccounts() {
    if(connectionLocked||accountFileReading||!accountRangeValid)return;
    setAccountImportError('');
    try{
      await saveAccountLabels(parseAccountList(accountList),markedAccountIds,accountRangeStart);
    }catch(error){setAccountImportError(logError(error,'Nhập tài khoản').raw)}
  }
  async function saveAccountLabels(plan:ReturnType<typeof parseAccountList>,accountIds:number[],start=1){
    const labels=accountIds.length?plan.labels.slice(start-1,start-1+accountIds.length):plan.labels;
    setConnectingId(selectedAccount);
    try{
      const result=await accountAction('import',{
        labels,...(accountIds.length?{accountIds:accountIds.slice(0,labels.length)}:{})
      });
      setStatus(current=>current?{...current,accounts:result.accounts}:current);
      if(accountIds.length){
        setAccountCheckMessage(`Đã gán tên cho ${labels.length} hồ sơ đã chọn.`);
        return;
      }
      applyAccountPlan(plan.labels.map((_,index)=>index+1),1,plan.overrides,'expanded');
      setMarkedAccounts(new Set(plan.labels.map((_,index)=>index+1)));
      setAccountQuery('');accountTable.current?.scrollTo({top:0});setScenePage(0);
      setNotice(`Đã nhập ${plan.labels.length} hồ sơ và bố trí ${plan.total} ô. Đăng nhập hoặc kiểm tra phiên Muse trước khi chạy.`);
    }finally{setConnectingId(null)}
  }

  async function checkComposer() {
    if (connectionLocked || !usingBrowser || !sessionVerified) return;
    setConnectingId(selectedAccount);
    setComposerCheck({ message: 'Đang mở trang luồng để tìm ô Message. Chưa gửi prompt…' });
    try {
      const result = await accountAction('composer',{accountId:selectedAccount});
      setStatus(current => current ? { ...current, accounts: result.accounts } : current);
      setComposerCheck(result.composer);
    } catch (e) { const info = logError(e, 'Kiểm tra ô Message'); setComposerCheck({ message: info.hint, error: info.raw }); }
    finally { setConnectingId(null); void refreshStatus(false); }
  }

  function resizeSlots(count:number,withConcurrency=false) {
    if(!isSlotCount(count)||locked||renderJobs.current.size)return;
    commitSettings({...settingsRef.current,slotCount:count,...(settingsRef.current.accountMode==='multiple'?{multipleSlotIds:Array.from({length:count},(_,i)=>i+1)}:{}),...(withConcurrency?{requestedConcurrency:count}:{})});

  }
  function setVisibleSlots(ids:number[]) {
    if(connectionLocked||busy)return;
    commitSettings({...settingsRef.current,multipleSlotIds:normalizeSlotIds(ids)??[]});
  }
  const parallelCount=Math.min(slotCount,MAX_ACCOUNT_LANES);
  async function runParallel() {
    if(connectionLocked||busy||!requireProvider())return;
    if(multipleAccounts){await run(undefined,undefined,false,'all');return;}
    commitSettings({...settingsRef.current,requestedConcurrency:parallelCount});
    await run(undefined,undefined,false,parallelCount);
  }
  function applyAccountPlan(ids:number[],lanes=requestedLanes,overrides=settingsRef.current.accountLaneOverrides,planMode:'standard'|'expanded'='expanded'){
    if(connectionLocked||busy)return;
    const selected=normalizeAccountIds(ids)||[];
    if(!selected.length){setNotice('Cần chọn ít nhất một tài khoản.');return;}
    const previous=settingsRef.current,standard=planMode==='standard';
    if(standard){lanes=1;overrides={};}
    let layout:ReturnType<typeof accountLayout>;
    try{layout=accountLayout(selected,lanes,overrides)}catch(error){setNotice(errorInfo(error).raw);return;}
    const assignments=new Map(layout.map(item=>[item.id,item.accountId]));
    updateScenes(all=>all.map(scene=>assignments.has(scene.id)?{...(accountForScene(scene,previous)!==assignments.get(scene.id)?invalidate(scene):scene),accountId:assignments.get(scene.id)}:scene));
    const expandedPlan=standard?(previous.accountPlanMode==='standard'?previous.expandedPlan:{accountIds:accountPool(previous),lanes:previous.requestedConcurrency??1,overrides:previous.accountLaneOverrides}):{accountIds:selected,lanes,overrides:normalizeLaneOverrides(overrides)};
    commitSettings({...previous,accountMode:'multiple',accountPlanMode:planMode,expandedPlan,standardAccountIds:standard?selected:previous.standardAccountIds,selectedAccountIds:selected,accountLaneOverrides:normalizeLaneOverrides(overrides),requestedConcurrency:lanes,slotCount:layout.length,multipleSlotIds:layout.map(item=>item.id)});
    setNotice(standard?`Chế độ mặc định: ${selected.length} tài khoản × 1 luồng = ${layout.length} ô.`:`Mục Một tài khoản: ${selected.length} tài khoản × ${lanes} ô, tổng ${layout.length} ô. Giữ prompt và kết quả đã có.`);
  }

  function changeAccountMode(mode:Settings['accountMode']){
    const current=settingsRef.current;
    if(mode==='multiple'){applyAccountPlan(current.standardAccountIds||Array.from({length:10},(_,i)=>i+1),1,{},'standard');return;}
    if(current.expandedPlan){applyAccountPlan(current.expandedPlan.accountIds,current.expandedPlan.lanes,current.expandedPlan.overrides,'expanded');return;}
    changeSettings({accountMode:'single',accountPlanMode:'expanded',requestedConcurrency:1},false);void selectAccount(current.singleAccountId??1);
  }

  async function changeConcurrency(count: number) {
    if(connectionLocked||busy||!isLaneCount(count))return;
    if(standardMode){applyAccountPlan(selectedAccountIds,1,{},'standard');return;}
    if(multipleAccounts){applyAccountPlan(selectedAccountIds,count,{},'expanded');return;}
    resizeSlots(count,true);
    if(settings.mode==='demo'||!usingBrowser||!hasVerifiedSession(primaryAccount))return;
    setConnectingId(settings.singleAccountId??1);
    setComposerCheck({message:`Đang kiểm tra ${count} hội thoại riêng. Chưa gửi prompt tạo nội dung…`});
    try{
      const result=await accountAction('prepare',{concurrency:count,accountId:settings.singleAccountId??1,retryParallel:true});
      accountLanes.current.set(settings.singleAccountId??1,result.executionConcurrency);museLanes.current=result.executionConcurrency;
      setStatus(current=>current?{...current,...result,executionAccountId:settings.singleAccountId??1}:current);
      setComposerCheck({message:result.message||`Đã xác minh ${result.executionConcurrency} ô`,error:result.concurrencyWarning});
    }catch(error){const info=logError(error,'Kiểm tra luồng song song');setComposerCheck({message:info.hint,error:info.raw})}
    finally{setConnectingId(null);void refreshStatus(false)}
  }

  function updateScenes(fn: (current: Scene[]) => Scene[]) {
    const next = fn(scenesRef.current).map(scene => {
      const job = renderJobs.current.get(scene.id);
      return job ? { ...scene, status: (job.started ? 'running' : 'queued') as Status, activeOutput: job.settings.output, enhancing: job.action === 'enhance' && job.started } : scene;
    });
    scenesRef.current = next; setScenes(next);
  }
  function commitSettings(next: Settings) { settingsRef.current = next; setSettings(next); }
  function updateLibrary(fn: (current: SavedMedia[]) => SavedMedia[]) { const next = fn(libraryRef.current); libraryRef.current = next; setLibrary(next); }
  function selectResult(entry: SavedMedia) {
    if (deletingMedia !== null) return;
    changeScene(entry.sceneId, { outputName:entry.media.outputName, [entry.media.kind]: entry.media, status: 'done', error: undefined }, false);
  }
  async function removeResult(entry: SavedMedia) {
    if (downloading || deletingMedia !== null) return;
    setDeletingMedia(entry.id);
    try {
      if (entry.persisted) await deleteMedia(entry.id);
      const remaining = libraryRef.current.filter(item => item.id !== entry.id);
      updateLibrary(() => remaining);
      const kind = entry.media.kind;
      updateScenes(all => all.map(scene => {
        if (scene.id !== entry.sceneId || scene[kind]?.savedId !== entry.id) return scene;
        const media = remaining.find(item => item.sceneId === scene.id && item.media.kind === kind)?.media;
        return { ...scene, [kind]: media, status: settings.output === kind ? media ? 'done' : 'ready' : scene.status };
      }));
      URL.revokeObjectURL(entry.media.url);
    } catch (e) { setNotice(logError(e, 'Xóa kết quả').raw); }
    finally { setDeletingMedia(null); }
  }
  async function clearAllResults() {
    if(recoveryMode)throw apiError(409,'Chế độ khôi phục chưa tải thư viện cũ. Mở lại chế độ thường để quản lý toàn bộ thư viện.');
    if(renderJobs.current.size||controller.current||locked||downloading||clearingAll.current)throw apiError(409,'Đợi tác vụ và lượt tải hoàn tất trước khi xóa thư viện.');
    clearingAll.current=true;setDeletingMedia('all');
    try {const entries=[...libraryRef.current];await clearMedia();setViewer(null);updateLibrary(()=>[]);updateScenes(all=>all.map(scene=>({...scene,image:undefined,video:undefined,status:'ready',error:undefined})));for(const entry of entries)URL.revokeObjectURL(entry.media.url);setNotice(`Đã xóa ${entries.length} ảnh/video trong thư viện tool.`);return {deleted:entries.length};}
    finally{clearingAll.current=false;setDeletingMedia(null)}
  }
  async function clearAllVideoResults(){
    if(clearVideosLocked||singleDownloadsRef.current||renderJobs.current.size||controller.current||scriptRun.current||scriptFeeding.current||clearingAll.current)throw apiError(409,'Đợi tác vụ, hàng chờ và lượt tải hoàn tất trước khi xoá video đã tạo.');
    clearingAll.current=true;setDeletingMedia('all-videos');
    try{
      await scriptWrites.current;
      const videos=libraryRef.current.filter(entry=>entry.media.kind==='video');
      const cached=scenesRef.current.flatMap(scene=>scene.video?[scene.video]:[]);
      const deletedIds=await deleteVideoMedia();
      const count=new Set([...deletedIds,...videos.map(entry=>entry.id),...cached.map(media=>media.savedId||media.url)]).size;
      setViewer(current=>current?.media.kind==='video'?null:current);
      updateLibrary(all=>all.filter(entry=>entry.media.kind!=='video'));
      updateScenes(all=>all.map(scene=>scene.video?{...scene,video:undefined,...(settingsRef.current.output==='video'?{status:'ready' as Status,error:undefined,stopping:false,activeOutput:undefined}: {})}:scene));
      // Stored rows are gone before any video object URL is released. Images,
      // reference images and historical queue entries keep their own data.
      for(const url of new Set([...videos.map(entry=>entry.media.url),...cached.map(media=>media.url)]))if(url.startsWith('blob:'))URL.revokeObjectURL(url);
      setNotice(`Đã xoá ${count} video đã tạo trong toàn bộ thư viện tool. Các mục hàng chờ đã chạy không tự tạo lại.`);
      return {deleted:count};
    }finally{clearingAll.current=false;setDeletingMedia(null)}
  }
  async function downloadOneResult(media:MediaResult,id:number,label:string){
    if(clearingAll.current||deletingMedia!==null)return;
    singleDownloadsRef.current++;setSingleDownloads(singleDownloadsRef.current);
    try{await downloadVideo(media,id)}catch(error){setNotice(logError(error,label).raw)}finally{singleDownloadsRef.current--;setSingleDownloads(singleDownloadsRef.current)}
  }
  async function openAutomation() {
    setModal('api');setApiErrorText('');setApiShowKey(false);
    if(!window.museTransport?.automationControl)return;
    setApiBusy(true);try{const config=await window.museTransport.automationControl('config');setApiConfig(config);setApiPort(String(config.port))}catch(error){setApiErrorText(errorInfo(error).raw)}finally{setApiBusy(false)}
  }
  async function configureAutomation(action:'configure'|'rotate',enabled=false) {
    if(!window.museTransport?.automationControl)return;
    setApiBusy(true);setApiErrorText('');
    try {const config=await window.museTransport.automationControl(action,action==='configure'?{enabled,port:Number(apiPort)}:undefined);setApiConfig(config);setApiPort(String(config.port))}catch(error){setApiErrorText(errorInfo(error).raw);const config=await window.museTransport.automationControl('config').catch(()=>null);if(config)setApiConfig(config)}finally{setApiBusy(false)}
  }
  function mediaSummary(entry: SavedMedia) {return {id:entry.id,batchId:entry.batchId,sceneId:entry.sceneId,outputName:entry.media.outputName,prompt:entry.prompt,createdAt:entry.createdAt,kind:entry.media.kind,mimeType:entry.media.mimeType,demo:entry.media.demo,metadata:entry.media.metadata,download:`/v1/media/${entry.id}`};}
  async function handleAutomation(action:string,data:any) {
    if(libraryLoading||(['status','batch','run'].includes(action)&&(!status||statusLoading)))throw apiError(503,'Studio đang tải thư viện hoặc kết nối. Đợi rồi đọc trạng thái lại.');
    if(action==='status')return {ready:!locked&&!statusLoading,busy:Boolean(controller.current||renderJobs.current.size||connectingId!==null),batchId:renderBatch.current?.batchId??null,slotCount:visibleSlotIds(settingsRef.current).length,requestedConcurrency:settingsRef.current.requestedConcurrency??status?.preferredConcurrency??1,concurrencyWarning:status?.concurrencyWarning??null,settings:{...settingsRef.current},executionConcurrency:settingsRef.current.accountMode==='multiple'?executionLanes:museLanes.current,accounts:status?.accounts?.map(account=>({id:account.id,verified:hasVerifiedSession(account)}))||[],scenes:visibleWorkspace(scenesRef.current,settingsRef.current).map(scene=>({id:scene.id,prompt:scene.prompt,enabled:scene.enabled,status:scene.status,error:scene.error,accountId:accountForScene(scene,settingsRef.current),imageId:scene.image?.savedId,videoId:scene.video?.savedId})),media:libraryRef.current.map(mediaSummary)};
    if(action==='media-list')return {media:libraryRef.current.map(mediaSummary)};
    if(action==='media'){const entry=libraryRef.current.find(entry=>entry.id===data?.id);if(!entry)throw apiError(404,'Không tìm thấy media trong thư viện.');return {base64:entry.media.base64,mimeType:entry.media.mimeType};}
    if(action==='stop'){if(data?.sceneId!==undefined){if(!Number.isInteger(data.sceneId)||data.sceneId<1||data.sceneId>MAX_SLOTS)throw apiError(400,'sceneId phải từ 1 đến 400.');cancelScene(data.sceneId)}else if(renderBatch.current)cancel();return {stopping:true,batchId:renderBatch.current?.batchId??null};}
    if(automationMutating.current||clearingAll.current)throw apiError(409,'Studio đang cập nhật dữ liệu.');
    automationMutating.current=true;
    try{
      if(action==='clear-media')return await clearAllResults();
      if(action==='configure-layout'){
        if(controller.current||renderJobs.current.size||locked||downloading)throw apiError(409,'Đợi tác vụ hiện tại hoàn tất trước khi đổi bố cục.');
        if(!data||typeof data!=='object'||Object.keys(data).some(key=>!['slotCount','requestedConcurrency','accountMode','output'].includes(key)))throw apiError(400,'Thiết lập bố cục không hợp lệ.');
        if(data.slotCount!==undefined&&!isSlotCount(data.slotCount))throw apiError(400,'Chọn 1–500 ô.');
        if(data.requestedConcurrency!==undefined&&!isLaneCount(data.requestedConcurrency))throw apiError(400,'Chọn 1–10 ô mỗi tài khoản.');
        if(data.accountMode!==undefined&&!['single','multiple'].includes(data.accountMode))throw apiError(400,'accountMode không hợp lệ.');
        if(data.output!==undefined&&!['image','video'].includes(data.output))throw apiError(400,'output không hợp lệ.');
        const config:Settings={...settingsRef.current,...data,slotCount:data.slotCount??data.requestedConcurrency??settingsRef.current.slotCount};commitSettings(config);updateScenes(all=>all.map(scene=>({...scene,status:scene[config.output]?'done':'ready',error:undefined})));return handleAutomation('status',{});
      }
      if(action==='set-scene'){
        if(!data||!isSlotCount(data.sceneId)||Object.keys(data).some(key=>!['sceneId','prompt','enabled','sourceMediaId'].includes(key)))throw apiError(400,'Cần sceneId từ 1 đến 400 và các trường prompt/enabled/sourceMediaId.');
        if(locked||downloading)throw apiError(409,'Studio đang cập nhật dữ liệu.');
        if(data.prompt!==undefined&&(typeof data.prompt!=='string'||data.prompt.length>8000))throw apiError(400,'Prompt tối đa 8.000 ký tự.');
        if(data.enabled!==undefined&&typeof data.enabled!=='boolean')throw apiError(400,'enabled phải là boolean.');
        if(data.sceneId>settingsRef.current.slotCount){if(renderJobs.current.size)throw apiError(409,'Đợi các tác vụ trước khi mở rộng bố cục.');commitSettings({...settingsRef.current,slotCount:data.sceneId});}
        const patch:Partial<Scene>={};let changed=false;const current=scenesRef.current.find(scene=>scene.id===data.sceneId)!;
        if(data.prompt!==undefined&&data.prompt!==current.prompt){patch.prompt=data.prompt;changed=true;}
        if(data.enabled!==undefined)patch.enabled=data.enabled;
        if(data.sourceMediaId!==undefined){const entry=data.sourceMediaId===null?null:libraryRef.current.find(entry=>entry.id===data.sourceMediaId&&entry.media.kind==='image');if(data.sourceMediaId!==null&&!entry)throw apiError(404,'Không có ảnh sourceMediaId trong thư viện.');if(entry?.media.base64!==current.reference?.base64){patch.reference=entry?imageReference(entry.media,entry.sceneId):null;changed=true;}}
        changeScene(data.sceneId,patch,changed);return {sceneId:data.sceneId,updated:true,prompt:patch.prompt??current.prompt,enabled:patch.enabled??current.enabled};
      }
      if(action==='run'){
        if(locked||downloading)throw apiError(409,'Studio đang cập nhật dữ liệu.');
        if(data?.output!==undefined){if(!['image','video'].includes(data.output))throw apiError(400,'output không hợp lệ.');commitSettings({...settingsRef.current,output:data.output});}
        if(data?.sceneIds!==undefined&&(!Array.isArray(data.sceneIds)||!data.sceneIds.length||new Set(data.sceneIds).size!==data.sceneIds.length||data.sceneIds.some((id:number)=>!isSlotCount(id)||!visibleSlotIds(settingsRef.current).includes(id))))throw apiError(400,'sceneIds cần là các ô đang mở, không trùng.');
        const result=await run(data?.sceneIds,undefined,true);if(!result)throw apiError(409,'Không có ô sẵn sàng. Kiểm tra prompt, ô đang bật và tài khoản.');return result;
      }
      if(action==='save-media')return await downloadAll(true,data||{});

      if(action!=='batch')throw apiError(404,'Thao tác không hỗ trợ.');
      if(controller.current||renderJobs.current.size||locked||downloading)throw apiError(409,'Studio đang bận. Đợi hoặc dừng bộ hiện tại trước khi gửi bộ mới.');
      const request=parseAutomationBatch(data,settingsRef.current);
      if(request.settings.mode==='muse'&&request.ids.some(id=>!accountReady(scenesRef.current.find(scene=>scene.id===id)??{id} as Scene,request.settings)))throw apiError(409,'Một hoặc nhiều tài khoản của các ô yêu cầu chưa xác minh. Đăng nhập trong Studio trước.');
      let reference:Reference|null=null;
      if(data.referenceImage){const bytes=Uint8Array.from(atob(data.referenceImage.base64),(char:string)=>char.charCodeAt(0));reference=await readImage(new File([bytes],'api-reference',{type:data.referenceImage.mimeType}));}
      if(data.sourceMediaId){const entry=libraryRef.current.find(entry=>entry.id===data.sourceMediaId&&entry.media.kind==='image');if(!entry)throw apiError(404,'sourceMediaId chưa có ảnh trong thư viện.');reference=imageReference(entry.media,entry.sceneId);}
      const next=scenesRef.current.map(scene=>{const index=request.ids.indexOf(scene.id);return index<0?scene:{...invalidate(scene),renderSettings:undefined,enabled:true,prompt:request.prompts[index],outputName:request.entries?.[index]?.outputName,reference};});
      commitSettings(request.settings);updateScenes(()=>next);setModal(null);
      const result=await run(request.ids,next,true);if(!result)throw apiError(409,'Không có cảnh được khởi chạy. Kiểm tra kết nối Studio.');return result;
    }finally{automationMutating.current=false}
  }
  automationHandler.current=handleAutomation;
  useEffect(()=>window.museTransport?.onAutomation?.(async(action,data)=>{try{return {ok:true,result:await automationHandler.current(action,data)}}catch(error){return {ok:false,error:errorInfo(error).raw,status:(error as Error&{status?:number}).status??500}}}),[]);

  function invalidate(scene: Scene, scope: Output | 'both' = 'both'): Scene {
    const next = { ...scene };
    if (scope !== 'image') { releaseVideo(next.video); next.video = undefined; }
    if (scope !== 'video') { releaseVideo(next.image); next.image = undefined; }
    return { ...next, status: next[settings.output] ? 'done' : 'ready', error: undefined };
  }
  function changeScene(id: number, patch: Partial<Scene>, reset = true, scope: Output | 'both' = 'both') { updateScenes(all => all.map(s => s.id === id ? { ...(reset ? invalidate(s, scope) : s), ...patch } : s)); }
  function editCharacter(id:number, patch:Partial<Pick<Scene,'prompt'|'reference'>>){
    const targets=settingsRef.current.syncCharacter&&syncIds.includes(id)?syncIds:[id];
    updateScenes(all=>all.map(scene=>{
      if(!targets.includes(scene.id))return scene;
      const next={...scene,...patch};
      return next.prompt===scene.prompt&&next.reference===scene.reference?scene:{...invalidate(scene),...patch};
    }));
  }
  function toggleCharacterSync(){
    const config=settingsRef.current;
    if(locked)return;
    if(config.syncCharacter){commitSettings({...config,syncCharacter:false});return;}
    if(!syncIds.length)return;
    const source=scenesRef.current.find(scene=>scene.id===editingScene.id)!;
    const sourceSettings=sceneSettings(config,source);
    const reference=source.reference||(sourceSettings.output==='video'&&sourceSettings.videoInput==='image'&&source.image?imageReference(source.image,source.id):null);
    const targets=new Set([...syncIds,source.id]);
    updateScenes(all=>all.map(scene=>{
      if(!targets.has(scene.id))return scene;
      const settings=sceneSettings(config,scene);
      const photo=reference||scene.reference;
      if(scene.prompt===source.prompt&&scene.reference===photo&&settings.r2v)return scene;
      return {...invalidate(scene),prompt:source.prompt,reference:photo,renderSettings:{...renderingSettings(settings),r2v:true}};
    }));
    commitSettings({...config,syncCharacter:true});
    setNotice(reference
      ?`Đã dùng prompt và ảnh nhân vật của ô ${source.id} cho ${targets.size} ô.`
      :`Đã đồng bộ prompt của ô ${source.id}. Chọn ảnh ở một ô trong nhóm để dùng chung ảnh.`);
  }
  function changeSettings(patch: Partial<Settings>, reset = true) {
    if (locked) return;
    if(Object.keys(patch).some(key=>(RENDER_KEYS as readonly string[]).includes(key))){
      if(!visibleSlotIds(settingsRef.current).length)return;
      const targets=settingsRef.current.syncOperations?syncIds:[editingScene.id];
      const scope:Output|'both'=patch.imageResolution?'image':('resolution' in patch||'duration' in patch||'model' in patch||'videoInput' in patch)?'video':'both';
      const next=normalizeSettings({...editingSettings,...patch});
      updateScenes(all=>all.map(scene=>{const previous=renderingSettings(sceneSettings(settingsRef.current,scene));return {...(targets.includes(scene.id)&&reset?invalidate(scene,scope):scene),renderSettings:targets.includes(scene.id)?renderingSettings(next):previous}}));
      // Defaults mirror the editor, while every existing scene retains its own
      // snapshot. Unselected and hidden slots cannot inherit an accidental edit.
      commitSettings({...settingsRef.current,...renderingSettings(next)});return;
    }
    const next = normalizeSettings({ ...settings, ...patch });
    commitSettings(next);
    if (patch.output) { updateScenes(all => all.map(s => ({ ...s, status: s[patch.output!] ? 'done' : 'ready', error: undefined }))); return; }
    if (reset) {
      const scope: Output | 'both' = patch.imageResolution ? 'image' : ('resolution' in patch || 'duration' in patch || 'model' in patch || 'videoInput' in patch) ? 'video' : 'both';
      updateScenes(all => all.map(s => invalidate(s, scope)));
    }
  }
  function imageReference(media: MediaResult, id: number): Reference { return { id: crypto.randomUUID(), name: `Ảnh đã tạo #${id}`, base64: media.base64, mimeType: media.mimeType, url: `data:${media.mimeType};base64,${media.base64}` }; }
  function useImagesForVideo(ids?: number[]) {
    if (locked) return;
    updateScenes(all => all.map(s => { const next = s.image && (ids ? ids.includes(s.id) : visibleSlotIds(settingsRef.current).includes(s.id)) ? { ...invalidate(s, 'video'), renderSettings:{...renderingSettings(sceneSettings(settingsRef.current,s)),videoInput:'image' as const}, reference: imageReference(s.image, s.id) } : s; return { ...next, status: next.video ? 'done' : 'ready', error: undefined }; }));
    commitSettings({ ...settingsRef.current, output: 'video', videoInput: 'image' });
    setNotice('Đã dùng ảnh đã tạo làm đầu vào video. Prompt và ảnh được giữ nguyên.');
  }
  function useReferenceAsFirstFrame(scene:Scene){
    if(locked||!scene.reference)return;
    const config=sceneSettings(settingsRef.current,scene);
    changeScene(scene.id,{renderSettings:{...renderingSettings(config),videoInput:'image'}},true,'video');
    setFocusedScene(scene.id);
  }
  function logError(error: unknown, scene: string) {
    const info = errorInfo(error);
    setLogs(all => [{ ...info, scene, time: new Date().toLocaleTimeString('vi-VN') }, ...all].slice(0, 30));
    return info;
  }
  useEffect(() => { void refreshStatus(); }, []);
  const hasProxy=Boolean(status?.accounts?.some(row=>row.proxy?.enabled||Object.keys(row.proxy?.slots||{}).length));
  useEffect(()=>{
    if(!hasProxy||busy||proxyBusy)return;
    const timer=setInterval(()=>void refreshStatus(false),15000);
    return ()=>clearInterval(timer);
  },[hasProxy,busy,proxyBusy]);
  useEffect(() => { if (!busy&&connectingId===null) return; const timer = setInterval(() => { void refreshStatus(false); }, 1200); return () => clearInterval(timer); }, [busy,connectingId]);
  useEffect(() => {
    if(recoveryMode){setLibraryLoading(false);window.museTransport?.rendererStage?.('ready');return;}
    window.museTransport?.rendererStage?.('media-library');
    let mounted = true;
    void loadMedia().then(entries => {
      if (!mounted) { entries.forEach(entry => URL.revokeObjectURL(entry.media.url)); return; }
      updateLibrary(() => entries);
      updateScenes(all => all.map(scene => {
        const image = entries.find(entry => entry.sceneId === scene.id && entry.media.kind === 'image' && matchesRequest(entry, scene, { ...settings, output: 'image' }))?.media;
        const video = entries.find(entry => entry.sceneId === scene.id && entry.media.kind === 'video' && matchesRequest(entry, { ...scene, image }, { ...settings, output: 'video' }))?.media;
        return { ...scene, image, video, status: (settings.output === 'image' ? image : video) ? 'done' : 'ready' };
      }));
      setLibraryReady(true);
    }).catch(e => { if (mounted) setNotice(`Chưa đọc được kho kết quả: ${errorInfo(e).raw}`); }).finally(() => { if (mounted) {setLibraryLoading(false);window.museTransport?.rendererStage?.('ready');} });
    return () => { mounted = false; libraryRef.current.forEach(entry => URL.revokeObjectURL(entry.media.url)); };
  }, []);
  useEffect(()=>window.museTransport?.onSessionRefresh?.(()=>setSessionRefreshPending(true)),[]);
  useEffect(()=>{
    if(!sessionRefreshPending||!usingBrowser||connectionLocked)return;
    setSessionRefreshPending(false);
    void connectAccount(true);
  },[sessionRefreshPending,usingBrowser,connectionLocked,selectedAccount]);
  useEffect(() => {
    if (!usingBrowser || busy || diagnosticBusy || connectingId !== null || (sessionVerified && !status?.restoringSessions && !['accounts', 'diagnostics'].includes(modal || ''))) return;
    const timer = setInterval(() => { void refreshStatus(false); }, 3000);
    return () => clearInterval(timer);
  }, [usingBrowser, modal, busy, diagnosticBusy, connectingId, sessionVerified,status?.restoringSessions]);
  useEffect(() => {
    const previous=lastWorkspaceSave.current;
    // Progress, media and other transient updates do not change the saved
    // workspace. Avoid rewriting hundreds of prompts as each clip arrives.
    if(previous?.settings===settings&&previous.scenes.length===scenes.length&&scenes.every((scene,index)=>{
      const saved=previous.scenes[index];
      return scene.prompt===saved.prompt&&scene.outputName===saved.outputName&&scene.enabled===saved.enabled&&
        scene.syncSelected===saved.syncSelected&&scene.renderSettings===saved.renderSettings&&scene.accountId===saved.accountId;
    }))return;
    const savedScenes=scenes.map(({prompt,outputName,enabled,syncSelected,renderSettings,accountId})=>({prompt,outputName,enabled,syncSelected,renderSettings,accountId}));
    lastWorkspaceSave.current={scenes:savedScenes,settings};
    try { localStorage.setItem(STORAGE, JSON.stringify({version:1,settings,scenes:savedScenes})); }
    catch { setNotice('Trình duyệt không lưu được phiên. Hãy xuất dự án JSON để giữ kịch bản.'); }
  }, [scenes, settings]);
  useEffect(() => { if (!notice) return; const timer = setTimeout(() => setNotice(''), 7000); return () => clearTimeout(timer); }, [notice]);
  useEffect(() => () => { controller.current?.abort(); renderJobs.current.forEach(job => job.control.abort()); scenesRef.current.forEach(s => { releaseVideo(s.video); releaseVideo(s.image); }); }, []);

  function applyImage(image: Reference, target: number | 'global') {
    if (target === 'global') {
      setGlobalImage(image);
      if (settings.autoSync)applyReference(image);
      setNotice(settings.autoSync ? 'Đã gán ảnh theo lựa chọn đồng bộ hiện tại.' : 'Đã chọn ảnh chung. Bấm Áp dụng để gán cho các ô đang chọn.');
    } else applyReference(image,target);
  }
  function applyReference(image:Reference|null,target?:number){if(!visibleSlotIds(settingsRef.current).length)return;if(target!==undefined){editCharacter(target,{reference:image});return;}const ids=settingsRef.current.syncOperations?syncIds:[editingScene.id];updateScenes(all=>all.map(scene=>ids.includes(scene.id)?{...invalidate(scene),reference:image}:scene))}
  function synchronizeNow(){if(locked||!settingsRef.current.syncOperations)return;const config=renderingSettings(editingSettings);updateScenes(all=>all.map(scene=>syncIds.includes(scene.id)?{...invalidate(scene),renderSettings:config,reference:editingScene.reference,...(settingsRef.current.syncCharacter?{prompt:editingScene.prompt}:{})}:scene));setNotice(`Đã đồng bộ cài đặt và ảnh của ô ${editingScene.id} cho ${syncIds.length} ô đã chọn.`)}
  async function chooseImage(target: number | 'global') {
    if (locked) return;
    imageTarget.current = target; imageInput.current?.click();
  }
  async function handleImage(file?: File) {
    if (!file || locked) return;
    const target = imageTarget.current;
    setImageBusy(true);
    try { applyImage(await readImage(file), target); }
    catch (e) { setNotice(errorInfo(e).raw); }
    finally { setImageBusy(false); }
  }
  async function importImages(files:File[]){
    if(!files.length||locked||busy)return;
    const targets=visibleWorkspace(scenesRef.current,settingsRef.current).filter(scene=>scene.enabled);
    if(!targets.length)return;
    const byName=new Intl.Collator('vi',{numeric:true});
    const ordered=files.sort((a,b)=>byName.compare(a.name,b.name));
    const references=new Map<number,Reference>();
    const invalid:string[]=[];
    setImageBusy(true);
    try{
      for(const [index,file] of ordered.slice(0,targets.length).entries()){
        try{references.set(targets[index].id,await readImage(file));}
        catch{invalid.push(`ô ${targets[index].id} (${file.name})`);}
      }
      updateScenes(all=>all.map(scene=>{
        const reference=references.get(scene.id);
        return reference?{...invalidate(scene),reference}:scene;
      }));
      const excess=Math.max(0,ordered.length-targets.length);
      const problems=invalid.length
        ?` Giữ nguyên ${invalid.length} ô có ảnh lỗi hoặc quá 8 MB. Kiểm tra ${invalid.slice(0,3).join(', ')}${invalid.length>3?', …':'.'}`
        :'';
      setNotice(`Đã nhập ${references.size} ảnh theo tên tệp.${problems}${excess?` Còn ${excess} ảnh vì thiếu ô đang bật.`:''}`);
    }finally{setImageBusy(false);}
  }
  useEffect(()=>{let disposed=false;void loadScriptQueue().then(files=>{if(!disposed){scriptFilesRef.current=files;setScriptFiles(files);}}).catch(error=>setNotice(errorInfo(error).raw)).finally(()=>{if(!disposed)setScriptQueueLoading(false)});return()=>{disposed=true}},[]);
  function changeScriptQueue(change:(files:QueueFile[])=>QueueFile[],publishAfterSave=false){
    if(clearingAll.current)return Promise.resolve();
    const previous=scriptFilesRef.current,next=change(previous);scriptFilesRef.current=next;if(!publishAfterSave)setScriptFiles(next);
    const saved=scriptWrites.current.then(async()=>{await saveScriptQueue(next,queueNeedsFullWrite.current?[]:previous);queueNeedsFullWrite.current=false;});
    scriptWrites.current=saved.catch(error=>{queueNeedsFullWrite.current=true;scriptRun.current=null;setScriptQueueActive(false);setNotice('Không lưu được hàng chờ; đã ngừng nạp thêm prompt. '+errorInfo(error).raw);});
    return publishAfterSave?saved.then(()=>setScriptFiles(scriptFilesRef.current)):saved;
  }
  function editQueueEntry(id:string,patch:Partial<QueueFile['entries'][number]>){return changeScriptQueue(files=>files.map(file=>({...file,entries:file.entries.map(entry=>entry.id===id?{...entry,...patch}:entry)})));}
  async function finishQueueEntry(job:RenderJob,state:'done'|'error'|'cancelled'|'pending',error?:string,savedId?:string){
    if(!job.scriptEntryId)return;scriptSlots.current.delete(job.scene.id);
    await editQueueEntry(job.scriptEntryId,{state,error,savedId}).catch(()=>{});
  }
  async function downloadQueueResults(fileIds?:string[]){
    if(downloading||libraryLoading||clearingAll.current||deletingMedia!==null)return;setDownloading(true);
    try{
      const completed=scriptFilesRef.current.filter(file=>fileIds?fileIds.includes(file.id):file.selected).flatMap(file=>file.entries.filter(entry=>entry.selected&&entry.state==='done'));
      const saved=new Map(libraryRef.current.map(item=>[item.id,item]));
      const entries=completed.filter(entry=>entry.savedId&&saved.has(entry.savedId));
      const missing=completed.length-entries.length;
      if(!entries.length)throw Error(missing?'Các kết quả đã chọn đã xoá hoặc không còn trong thư viện tool. Prompt được giữ và không tự chạy lại.':'Chưa có kết quả hoàn tất trong mục đã chọn.');
      let total=0;
      for(const kind of ['image','video'] as const){const matching=entries.filter(entry=>saved.get(entry.savedId!)!.media.kind===kind);for(let offset=0;offset<matching.length;offset+=20){
        const items=matching.slice(offset,offset+20).map((entry,index)=>({id:offset+index+1,media:{...saved.get(entry.savedId!)!.media,outputName:entry.outputName}}));
        const result=await downloadMediaBatch(items,kind);if(result.cancelled)return;total+=items.length;
      }}
      setNotice(`Đã tải ${total} kết quả đã chọn, gồm cả các nhóm trước.${missing?` Bỏ qua ${missing} kết quả đã xoá hoặc không còn trong thư viện.`:''} Tệp giữ tên theo TXT/SRT; nhóm lớn chia thư mục để tải ổn định.`);
    }catch(error){setNotice(errorInfo(error).raw);}finally{setDownloading(false)}
  }
  function pauseScriptQueue(){scriptRun.current=null;setScriptQueueActive(false);setNotice('Đã ngừng nạp thêm prompt. Các ô đã nhận vẫn tiếp tục; prompt chưa chạy được giữ trong hàng chờ.');}
  async function addScriptQueue(andRun=false){
    if(clearingAll.current||importReading||scriptImportSaving||scriptQueueLoading||!parsed.length)return;
    const files=queueFiles(importSources.length?importSources:[{name:'Kịch bản dán vào.txt',text:importText}]);
    const before=scriptFilesRef.current;setScriptImportSaving(true);
    try{await changeScriptQueue(old=>[...old,...files],true);setModal(null);setNotice(`Đã lưu đủ ${parsed.length} prompt trong ${files.length} tệp. Giữ nguyên ${slotCount} ô; chọn tệp hoặc prompt cần chạy.`);if(andRun)startScriptQueue(files.map(file=>file.id));}catch{scriptFilesRef.current=before;setScriptFiles(before);}finally{setScriptImportSaving(false)}
  }
  function startScriptQueue(fileIds?:string[]){
    if(clearingAll.current||renderLocked||scriptQueueLoading||!requireProvider())return;
    const chosen=scriptFilesRef.current.filter(file=>fileIds?fileIds.includes(file.id):file.selected).flatMap(file=>file.entries.filter(entry=>entry.selected&&entry.state==='pending').map(entry=>entry.id));
    if(!chosen.length){setNotice('Chọn tệp và prompt chưa chạy trong hàng chờ.');return;}
    if(scriptRun.current){scriptRun.current.ids=[...new Set([...scriptRun.current.ids,...chosen])];setNotice('Đã thêm các prompt đã chọn vào lượt hàng chờ đang chạy.');return;}
    scriptRun.current={ids:chosen,settings:{...settingsRef.current}};setScriptQueueActive(true);void feedScriptQueue();
  }
  async function feedScriptQueue(){
    if(clearingAll.current||scriptFeeding.current||!scriptRun.current)return;
    const plan=scriptRun.current;
    // Refill a window only after its jobs finish. Never replace a running card.
    if(renderJobs.current.size)return;
    const chosenIds=new Set(plan.ids);const pending=scriptFilesRef.current.flatMap(file=>file.entries).filter(entry=>chosenIds.has(entry.id)&&entry.state==='pending');
    if(!pending.length){scriptRun.current=null;setScriptQueueActive(false);pumpRenders();return;}
    const slots=visibleWorkspace(scenesRef.current,plan.settings).filter(scene=>scene.enabled&&accountReady(scene,plan.settings)&&
      (plan.settings.output!=='video'||!renderBatch.current?.videoQuotaAccounts.has(accountForScene(scene,plan.settings))));
    if(!slots.length){
      const quotaBlocked=Boolean(plan.settings.output==='video'&&renderBatch.current?.videoQuotaAccounts.size);
      pauseScriptQueue();pumpRenders();
      if(!quotaBlocked)setNotice('Chưa có ô bật và tài khoản sẵn sàng. Toàn bộ prompt còn lại vẫn được giữ.');
      return;
    }
    scriptFeeding.current=true;
    try{
      const assignments=slots.slice(0,pending.length).map((scene,index)=>({scene,entry:pending[index]}));
      const ids=assignments.map(item=>item.scene.id);
      const next=scenesRef.current.map(scene=>{const item=assignments.find(value=>value.scene.id===scene.id);return item?{...invalidate(scene),prompt:item.entry.prompt,outputName:item.entry.outputName,status:'ready' as Status,error:undefined}:scene;});
      if(assignments.some(item=>!sourceReady(next.find(scene=>scene.id===item.scene.id)!,plan.settings))){pauseScriptQueue();setNotice('Chọn ảnh nguồn cho các ô trước khi chạy hàng chờ ở chế độ Từ ảnh. Prompt vẫn được giữ.');return;}
      for(const item of assignments)scriptSlots.current.set(item.scene.id,item.entry.id);
      await changeScriptQueue(files=>files.map(file=>({...file,entries:file.entries.map(entry=>{const item=assignments.find(value=>value.entry.id===entry.id);return item?{...entry,state:'running',slotId:item.scene.id,error:undefined}:entry})})));
      if(scriptRun.current!==plan){for(const item of assignments)scriptSlots.current.delete(item.scene.id);await changeScriptQueue(files=>files.map(file=>({...file,entries:file.entries.map(entry=>assignments.some(item=>item.entry.id===entry.id)?{...entry,state:'pending'}:entry)})));return;}
      updateScenes(all=>all.map(scene=>assignments.some(item=>item.scene.id===scene.id)?next.find(item=>item.id===scene.id)!:scene));
      const accepted=await run(ids,scenesRef.current,false,undefined,plan.settings);
      if(!accepted&&scriptRun.current===plan)pauseScriptQueue();
      // Preflight failures have no renderOne callback; retain the failed entries
      // explicitly rather than dropping them or retrying a provider refusal.
      for(const item of assignments)if(scriptSlots.current.has(item.scene.id)&&!renderJobs.current.has(item.scene.id)){scriptSlots.current.delete(item.scene.id);await editQueueEntry(item.entry.id,{state:'error',error:scenesRef.current.find(scene=>scene.id===item.scene.id)?.error||'Chưa gửi prompt. Kiểm tra tài khoản và ô trước khi chạy lại.'});}
    }catch(error){for(const [slot,id]of scriptSlots.current)if(plan.ids.includes(id)&&!renderJobs.current.has(slot))scriptSlots.current.delete(slot);pauseScriptQueue();setNotice(errorInfo(error).raw);}finally{scriptFeeding.current=false;if(!renderJobs.current.size&&scriptRun.current)void feedScriptQueue();else if(!renderJobs.current.size)pumpRenders();}
  }
  function beginBatch() {
    if (!renderBatch.current) {
      const control = new AbortController(); controller.current = control;
      renderBatch.current = { control, batchId: crypto.randomUUID(), completed: 0, failed: 0, cancelled: 0, loginRequired: false, videoQuotaAccounts:new Map(), preparations:new Map(), preparationQueue:new MediaQueue(3) };
      setBusy(true); setCancelling(false);
    }
    return renderBatch.current;
  }
  function pumpRenders() {
    const batch = renderBatch.current;
    if (!batch) return;
    const jobs = renderJobs.current;
    for(const job of jobs.values()){
      if(job.started||job.action!=='render'||job.settings.output!=='video'||!batch.videoQuotaAccounts.has(job.accountId))continue;
      jobs.delete(job.scene.id);
      batch.failed++;
      const error=batch.videoQuotaAccounts.get(job.accountId)==='MUSE_VIDEO_LIMIT'?'MUSE_VIDEO_LIMIT_QUEUED: Muse đã báo hết lượt tạo video. Ô này chưa gửi.':'MUSE_VIDEO_WEEKLY_LIMIT_QUEUED: Muse đã báo hết hạn mức video 7 ngày. Ô này chưa gửi.';
      void finishQueueEntry(job,'pending');
      changeScene(job.scene.id,{status:'error',error,activeOutput:undefined,stopping:false},false);
    }
    const rows=[...jobs.values()];
    const active=rows.filter(job=>job.started);
    const sharedComposer=(job:RenderJob)=>job.settings.mode==='muse'&&usingBrowser&&
      sharedAccounts.current.has(job.accountId)&&!proxyFor(job.accountId,job.scene.id)?.enabled;
    const ready=(job:RenderJob)=>!job.preparing&&!job.started&&!job.control.signal.aborted;
    const start=(group:RenderJob[])=>{
      for(const item of group){item.started=true;active.push(item);}
      for(const item of group)void renderOne(item,batch);
    };
    for(const job of rows){
      if(active.length>=MAX_SLOTS||batch.control.signal.aborted)break;
      if(!ready(job))continue;
      const browser=job.settings.mode==='muse'&&usingBrowser;
      const accountActive=browser?active.filter(item=>item.settings.mode==='muse'&&item.accountId===job.accountId):[];
      if(accountActive.some(item=>(item.action==='recover')!==(job.action==='recover')))continue;
      const lanes=job.action==='recover'?MAX_ACCOUNT_LANES:Math.min(job.requestedLanes??lanesForAccount(job.settings,job.accountId),accountLanes.current.get(job.accountId)??1);
      const room=browser?lanes-accountActive.length:1;
      if(room<1)continue;
      if(job.action==='recover'||!sharedComposer(job)){start([job]);continue;}
      if(job.action!=='render'){
        if(!accountActive.length)start([job]);
        continue;
      }
      if(accountActive.some(item=>item.action==='enhance'))continue;
      // The shared composer schedules the reference groups itself. Admit the
      // whole wave now so the next upload needn't wait for a UI status poll.
      const group=rows.filter(item=>ready(item)&&item.accountId===job.accountId&&item.action==='render'&&
        item.settings.output===job.settings.output&&sharedComposer(item)).slice(0,Math.min(room,MAX_SLOTS-active.length));
      const submissionGroup={id:crypto.randomUUID(),size:group.length};
      for(const item of group)item.submissionGroup=submissionGroup;
      start(group);
    }
    if (jobs.size) return;
    if(scriptRun.current){if(!scriptFeeding.current)void feedScriptQueue();return;}
    setNotice(batch.control.signal.aborted ? 'Đã dừng các tác vụ. Yêu cầu Muse đã nhận có thể vẫn được tính phí.' : batch.loginRequired ? 'Có cảnh cần đăng nhập Muse lại. Kết nối lại rồi chạy phần chưa hoàn tất.' : `Đã xử lý: ${batch.completed} hoàn tất, ${batch.failed} lỗi, ${batch.cancelled} đã dừng.`+
      (batch.videoQuotaAccounts.size?` Muse ${[...batch.videoQuotaAccounts.keys()].join(', ')} đã báo hết lượt tạo video. Prompt còn chờ được giữ.`:''));
    renderBatch.current = null; controller.current = null;
    setBusy(false); setBatch(false); setCancelling(false); void refreshStatus(false);
  }
  async function renderOne(job: RenderJob, batch: RenderBatch) {
    const { scene, control, settings: config } = job;
    let finalStatus: Status = 'ready'; let failure: string | undefined;let savedResultId:string|undefined;
    const expires=job.deadline??performance.now()+UI_WAIT_LIMIT_MS;const budget=<T,>(work:(signal:AbortSignal)=>Promise<T>)=>{const remaining=expires-performance.now();return remaining>0?withinDeadline(work,control.signal,remaining):Promise.reject<T>(new Error('MUSE_WAIT_LIMIT: Đã hết giới hạn 250 giây kể từ lúc bắt đầu lượt. Chưa gửi thêm lệnh tạo.'));};
    changeScene(scene.id, { status: 'running', stopping: false, error: undefined }, false);
    try {
      control.signal.throwIfAborted();
      if (job.action === 'enhance') {
        const prompt = await budget(signal=>enhancePrompt(scene.prompt, config.mode, signal, { deadline:expires,batchId: batch.batchId, sceneId: scene.id, accountId: job.accountId, accountMode: config.accountMode, outputName:scene.outputName,submissionGroup:job.submissionGroup }));
        control.signal.throwIfAborted();
        if (scenesRef.current.find(value => value.id === scene.id)?.prompt === scene.prompt) editCharacter(scene.id, { prompt });
        else setNotice('Prompt đã đổi trong lúc AI xử lý; tool giữ nội dung bạn đang sửa.');
      } else {
        const reference = scene.reference || (config.output === 'video' && config.videoInput === 'image' && scene.image ? imageReference(scene.image, scene.id) : null);
        const generate = config.output === 'image' ? generateImage : generateVideo;
        const context={deadline:expires,batchId:batch.batchId,sceneId:scene.id,accountId:job.accountId,accountMode:config.accountMode,outputName:scene.outputName,submissionGroup:job.submissionGroup};
        const media=await budget(signal=>job.action==='recover'?recoverGeneratedMedia(scene.prompt,config,signal,context):generate(scene.prompt,reference,config,signal,context));
        if (control.signal.aborted) { releaseVideo(media); throw new DOMException('Đã dừng', 'AbortError'); }
        if(job.action==='render'&&config.mode==='muse'&&config.output==='video'&&!batch.videoQuotaAccounts.has(job.accountId)){
          setQuotaWarnings(old=>{
            if(!old[job.accountId])return old;
            const next={...old};delete next[job.accountId];return next;
          });
        }
        const id = crypto.randomUUID();savedResultId=id;
        const entry: SavedMedia = { id, batchId: batch.batchId, sceneId: scene.id, accountId: job.accountId, prompt: scene.prompt, createdAt: new Date().toISOString(), persisted: true, media: { ...media, savedId: id }, settings: config, referenceId: referenceKey(scene, config) };
        updateScenes(all => all.map(current => current.id === scene.id && matchesRequest(entry, current, { ...settingsRef.current, output: config.output }) ? { ...current, [config.output]: entry.media } : current));
        try { await budget(()=>saveMedia(entry)); } catch (e) { entry.persisted = false; logError(e, `Lưu kết quả #${scene.id}`); }
        updateLibrary(all => [entry, ...all]);
      }
      batch.completed++;
    } catch (e) {
      if (control.signal.aborted) { finalStatus = 'cancelled'; batch.cancelled++; }
      else {
        const info = logError(e, `${job.action === 'enhance' ? 'Enhance' : config.output === 'image' ? 'Ảnh' : 'Video'} #${scene.id}`);
        failure = info.raw; finalStatus = 'error'; batch.failed++;
        if(job.action==='render'&&config.output==='video'&&/^MUSE_VIDEO_(?:WEEKLY_)?LIMIT(?:_QUEUED)?:/.test(info.raw)){
          const code=info.raw.split(':')[0].replace(/_QUEUED$/,'');
          batch.videoQuotaAccounts.set(job.accountId,code);
          setQuotaWarnings(old=>({...old,[job.accountId]:code==='MUSE_VIDEO_WEEKLY_LIMIT'?'Hết lượt video (7 ngày)':'Hết lượt video'}));
        }
        if (/MUSE_LOGIN_REQUIRED/.test(info.raw)) batch.loginRequired = true;
        if (/MUSE_SHARED_CONVERSATION|MUSE_PARALLEL_UNVERIFIED|MUSE_PARALLEL_PREPARE_FAILED|MUSE_PARALLEL_LIMIT|MUSE_SUBMIT_NOT_ACKNOWLEDGED/.test(info.raw)) {
          museLanes.current=1;accountLanes.current.set(job.accountId,1);sharedAccounts.current.delete(job.accountId);
          setStatus(current=>current?{...current,executionConcurrency:1,concurrencyWarning:'Không chạy được song song; tự chuyển các ô còn lại sang từng luồng một.'}:current);
          void refreshStatus(false);
        }
      }
    } finally {
      await finishQueueEntry(job,/^MUSE_VIDEO_(?:WEEKLY_)?LIMIT_QUEUED:/.test(failure||'')?'pending':finalStatus==='ready'?'done':finalStatus==='cancelled'?'cancelled':'error',failure,savedResultId);
      renderJobs.current.delete(scene.id);
      updateScenes(all => all.map(current => current.id === scene.id ? { ...current, enhancing: false, activeOutput: undefined, stopping: false,
        status: settingsRef.current.output === config.output && finalStatus !== 'ready' ? finalStatus : current[settingsRef.current.output] ? 'done' : 'ready',
        error: settingsRef.current.output === config.output ? failure : undefined } : current));
      pumpRenders();
    }
  }
  async function run(ids?: number[], override?: Scene[], external=false,concurrency?:number|'all',queueConfig?:Settings) {
    if (clearingAll.current||renderLocked || (controller.current && !renderBatch.current) || renderBatch.current?.control.signal.aborted || !requireProvider()) return;
    const initialDeadline=renderJobs.current.size?undefined:performance.now()+UI_WAIT_LIMIT_MS;
    const config = { ...(queueConfig||settingsRef.current) };
    const source = visibleWorkspace(override || scenesRef.current,config);
    const targets = source.filter(scene => !renderJobs.current.has(scene.id) && (!scriptSlots.current.has(scene.id)||Boolean(queueConfig)) && scene.enabled && scene.prompt.trim() && sourceReady(scene,config) && accountReady(scene,config) && (ids ? ids.includes(scene.id) : !scene[config.output] || !matchesRequest(libraryRef.current.find(entry => entry.id === scene[config.output]?.savedId), scene, config)));
    if (!targets.length) return setNotice('Không có ô trống cần tạo; các ô đang chạy được giữ nguyên.');
    const byAccount=new Map<number,Scene[]>();
    for(const scene of targets){
      const accountId=accountForScene(scene,config);
      const group=byAccount.get(accountId);
      if(group)group.push(scene);
      else byAccount.set(accountId,[scene]);
    }
    const requested=concurrency==='all'?(config.accountMode==='single'?Math.min(MAX_ACCOUNT_LANES,targets.length):undefined):concurrency;
    if(requested!==undefined&&config.accountMode==='single')config.requestedConcurrency=requested;
    const wantedByAccount=new Map([...byAccount].map(([accountId,scenes])=>[accountId,concurrency==='all'
      ?Math.min(MAX_ACCOUNT_LANES,scenes.length):config.accountPlanMode==='standard'?1:requested??lanesForAccount(config,accountId)]));
    const desired=concurrency==='all'?Math.max(...wantedByAccount.values()):
      config.accountPlanMode==='standard'?1:requested??config.requestedConcurrency??1;
    const startedBatch=beginBatch();
    // Reserve scenes synchronously, before preparing a session. Other cards can
    // join this batch immediately, while duplicate clicks keep the existing job.
    for(const [accountId,group] of byAccount)for(const scene of group)
      renderJobs.current.set(scene.id,{accountId,requestedLanes:wantedByAccount.get(accountId),scene,settings:sceneSettings(config,scene),action:'render',control:new AbortController(),started:false,preparing:true,scriptEntryId:scriptSlots.current.get(scene.id)});
    setBatch(renderJobs.current.size>1);
    updateScenes(all=>all.map(scene=>targets.some(target=>target.id===scene.id)?{...scene,status:'queued',stopping:false,error:undefined}:scene));
    setNotice(`${multipleAccounts ? 'Chỉ chạy các ô đã xác minh tài khoản. ' : ''}Đã thêm ${targets.length} cảnh ${config.output === 'image' ? 'ảnh' : 'video'}. Tác vụ giữ prompt và thiết lập tại lúc bấm Tạo.`);
    if(config.mode==='muse'&&usingBrowser){
      const accountIds=[...byAccount.keys()];
      const largeQueue=accountIds.length>40;
      for(const accountId of accountIds)if(!startedBatch.preparations.has(accountId)){
        const wanted=wantedByAccount.get(accountId)!;
        const accountScenes=byAccount.get(accountId)!;
        const references=new Set(accountScenes.map(scene=>referenceKey(scene,config)));
        const prepare=async (signal:AbortSignal)=>{
          const preferIndependent=wanted>1&&references.size>1;
          const prepared=await accountAction('prepare',{
            accountId,concurrency:wanted,preferIndependent,
            ...(concurrency!==undefined&&wanted>1?{retryFallback:true}:{})
          },signal);
          accountLanes.current.set(accountId,prepared.executionConcurrency);
          const strategy=prepared.parallelStrategy||prepared.accounts?.find((account:AccountSession)=>account.id===accountId)?.parallelStrategy;
          if(strategy==='shared-conversation')sharedAccounts.current.add(accountId);
          else sharedAccounts.current.delete(accountId);
          if(config.accountMode==='single')museLanes.current=prepared.executionConcurrency;
          setStatus(current=>current?{...current,...(prepared.accounts?{accounts:prepared.accounts}:{}),concurrencyWarning:prepared.concurrencyWarning}:current);
          return {accountId,lanes:prepared.executionConcurrency};
        };
        const preparation=(largeQueue
          // Time waiting for a preparation slot is queue time. Each account
          // gets its own deadline when its preparation starts.
          ? startedBatch.preparationQueue.run(()=>withinDeadline(prepare,startedBatch.control.signal,UI_WAIT_LIMIT_MS),startedBatch.control.signal)
          : withinDeadline(signal=>startedBatch.preparationQueue.run(()=>prepare(signal),signal),
              startedBatch.control.signal,initialDeadline?Math.max(1,initialDeadline-performance.now()):UI_WAIT_LIMIT_MS))
          .catch(error=>({accountId,lanes:0,error:logError(error,`Chuẩn bị Muse ${accountId}`).raw}));
        startedBatch.preparations.set(accountId,preparation);
      }
      // Start each verified account as soon as its own preparation completes.
      const all=await Promise.all(accountIds.map(async accountId=>{
        const result=await startedBatch.preparations.get(accountId)!;
        if(renderBatch.current!==startedBatch)return {lanes:0,ids:[]};
        const group=byAccount.get(accountId)!.filter(scene=>renderJobs.current.has(scene.id));
        if(result.lanes>0){
          accountLanes.current.set(accountId,result.lanes);
          const wave=group.slice(0,result.lanes);
          if(!sharedAccounts.current.has(accountId)){
            if(!largeQueue&&initialDeadline&&wave.length===1)renderJobs.current.get(wave[0].id)!.deadline=initialDeadline;
            const independent=wave.filter(scene=>!proxyFor(accountId,scene.id)?.enabled);
            if(independent.length>1){
              const submissionGroup={id:crypto.randomUUID(),size:independent.length};
              for(const scene of independent)renderJobs.current.get(scene.id)!.submissionGroup=submissionGroup;
            }
          }
          for(const scene of group)renderJobs.current.get(scene.id)!.preparing=false;
        }else{
          for(const scene of group){
            renderJobs.current.delete(scene.id);
            if(startedBatch.control.signal.aborted){
              startedBatch.cancelled++;
              changeScene(scene.id,{status:'cancelled',stopping:false},false);
            }else{
              startedBatch.failed++;
              changeScene(scene.id,{status:'error',error:'error' in result?result.error:'MUSE_COMPOSER_NOT_READY'},false);
            }
          }
        }
        pumpRenders();
        return {lanes:result.lanes,ids:result.lanes>0?group.map(scene=>scene.id):[]};
      }));
      const sceneIds=all.flatMap(result=>result.ids);
      if(sceneIds.length)return {batchId:startedBatch.batchId,sceneIds,
        executionConcurrency:all.reduce((total,result)=>total+result.lanes,0),requestedConcurrency:desired};
      return;
    }
    for(const scene of targets){const job=renderJobs.current.get(scene.id);if(job)job.preparing=false;}
    pumpRenders();
    return {batchId:startedBatch.batchId,sceneIds:targets.map(scene=>scene.id),executionConcurrency:targets.length,requestedConcurrency:desired};
  }
  async function attachLocalVideo(scene:Scene,file:File){
    if(locked||busy)return;
    const label=file.name.match(/\bCLIP[ _-]*(\d{3})[ _-][a-f0-9]{8}\b/i);
    if(label&&Number(label[1])!==scene.id){
      setNotice('Tệp có nhãn ô '+Number(label[1])+', không gán vào ô '+scene.id+'.');return;
    }
    const settings=sceneSettings(settingsRef.current,scene);
    if(settings.output!=='video')return;
    setDataBusy(true);
    try{
      const media=await readSavedVideo(file,settings);
      const id=crypto.randomUUID();
      const entry:SavedMedia={id,batchId:crypto.randomUUID(),sceneId:scene.id,accountId:accountForScene(scene,settings),prompt:scene.prompt,
        createdAt:new Date().toISOString(),persisted:true,settings,referenceId:referenceKey(scene,settings),
        media:{...media,outputName:scene.outputName,savedId:id}};
      try{await saveMedia(entry)}catch(error){releaseVideo(media);throw error}
      updateLibrary(all=>[entry,...all]);
      updateScenes(all=>all.map(current=>current.id===scene.id&&matchesRequest(entry,current,settingsRef.current)
        ?{...current,video:entry.media,status:'done',error:undefined}:current));
      setNotice('Đã lưu video của ô '+scene.id+' vào thư viện. Không gửi yêu cầu tạo mới.');
    }catch(error){setNotice(errorInfo(error).raw)}finally{setDataBusy(false)}
  }
  function recoverExisting(ids?:number[]){
    if(clearingAll.current||renderLocked||!usingBrowser||!status?.canRecoverMedia||settingsRef.current.mode!=='muse')return;
    const config={...settingsRef.current};
    const targets=visibleWorkspace(scenesRef.current,config).filter(scene=>!renderJobs.current.has(scene.id)&&scene.enabled&&scene.prompt.trim()&&accountReady(scene)&&(ids?ids.includes(scene.id):!scene[config.output]));
    if(!targets.length){setNotice('Chọn đúng tài khoản và các ô có prompt cần nhận lại.');return;}
    beginBatch();
    for(const scene of targets)renderJobs.current.set(scene.id,{accountId:accountForScene(scene,config),scene,settings:sceneSettings(config,scene),action:'recover',control:new AbortController(),started:false});
    setBatch(renderJobs.current.size>1);updateScenes(all=>all.map(scene=>targets.some(target=>target.id===scene.id)?{...scene,status:'queued',error:undefined}:scene));
    setNotice('Chỉ nhận lại tệp đã tạo từ cuộc trò chuyện Muse đang mở; không gửi prompt hoặc lệnh tạo mới.');pumpRenders();
  }
  function cancelScene(id: number) {
    const job = renderJobs.current.get(id); const batch = renderBatch.current;
    if (!job || !batch || job.control.signal.aborted) return;
    job.control.abort();
    if (job.started) changeScene(id, { stopping: true }, false);
    else {
      void finishQueueEntry(job,'cancelled');
      renderJobs.current.delete(id); batch.cancelled++;
      changeScene(id, { status: 'cancelled', stopping: false, activeOutput: undefined, enhancing: false }, false); pumpRenders();
    }
  }
  async function enhance(scene: Scene) {
    if (clearingAll.current||renderLocked || renderJobs.current.has(scene.id) || !scene.prompt.trim() || !accountReady(scene) || settingsRef.current.mode === 'demo' || !requireProvider()) return;
    beginBatch();
    renderJobs.current.set(scene.id, { accountId: accountFor(scene.id), scene, settings: sceneSettings(settingsRef.current,scene), action: 'enhance', control: new AbortController(), started: false });
    setBatch(renderJobs.current.size > 1); updateScenes(all => all); pumpRenders();
  }
  function cancel() {
    scriptRun.current=null;setScriptQueueActive(false);
    setCancelling(true); controller.current?.abort();
    for (const id of [...renderJobs.current.keys()]) cancelScene(id);
  }
  async function downloadAll(external=false,selection?:{batchId?:string;output?:Output;sceneIds?:number[]}) {
    if(downloading||libraryLoading||clearingAll.current||deletingMedia!==null){if(external)throw apiError(409,'Đang cập nhật hoặc lưu kết quả. Đợi tác vụ hoàn tất.');return;}
    const kind=selection?.output??settingsRef.current.output;
    if(!['image','video'].includes(kind))throw apiError(400,'output phải là image hoặc video.');
    if(selection?.batchId&&!/^[a-f0-9-]{36}$/i.test(selection.batchId))throw apiError(400,'batchId không hợp lệ.');
    if(selection?.sceneIds&&(!Array.isArray(selection.sceneIds)||selection.sceneIds.some(id=>!isSlotCount(id))))throw apiError(400,'sceneIds phải từ 1 đến 400.');
    setDownloading(true);
    try {
      const unique=new Map<number,MediaResult>();
      if(selection?.batchId){for(const entry of libraryRef.current)if(entry.batchId===selection.batchId&&entry.media.kind===kind&&!unique.has(entry.sceneId))unique.set(entry.sceneId,entry.media);}
      else for(const scene of visibleWorkspace(scenesRef.current,settingsRef.current))if(scene[kind])unique.set(scene.id,{...scene[kind]!,outputName:scene.outputName});
      const items=[...unique].filter(([id])=>!selection?.sceneIds||selection.sceneIds.includes(id)).sort(([a],[b])=>a-b).map(([id,media])=>({id,media}));
      if(!items.length)throw apiError(404,'Chưa có kết quả phù hợp để lưu. Đọc trạng thái bộ trước.');
      const range=await downloadMediaBatch(items,kind);
      if(range.cancelled){setNotice('Đã hủy chọn thư mục lưu.');return {cancelled:true,count:0};}
      setNotice(`Đã lưu ${items.length} ${kind==='image'?'ảnh':'video'} vào thư mục${range.numberedCount?` · số ${range.first}–${range.last}`:' theo tên prompt'}.`);
      return {cancelled:false,count:items.length,folder:range.folder,first:range.first,last:range.last,sceneIds:items.map(item=>item.id)};
    }catch(error){setNotice(logError(error,'Tải bộ kết quả').raw);if(external)throw error;}
    finally{setDownloading(false)}
  }
  function importScenes(andRun: boolean) {
    if (clearingAll.current||!canImport || locked || (andRun && !requireProvider())) return;
    const config=settingsRef.current;
    const ids=importIds;
    const original=visibleSlotIds(config),pattern=original.map(id=>accountForScene(scenesRef.current.find(scene=>scene.id===id)??{id},config));
    const next=scenesRef.current.map(scene=>{const index=ids.indexOf(scene.id);return index<0?scene:{...invalidate(scene),prompt:parsed[index]?.prompt||'',outputName:parsed[index]?.outputName,...(expandFileQueue&&config.accountMode==='multiple'&&scene.id>config.slotCount&&pattern.length?{accountId:pattern[index%pattern.length]}:{})};});
    if(parsed.length>config.slotCount&&(config.accountMode!=='multiple'||expandFileQueue))commitSettings({...config,slotCount:parsed.length,...(config.accountMode==='multiple'?{multipleSlotIds:ids}:{})});
    updateScenes(() => next); setModal(null);
    setNotice(`Đã nạp ${parsed.length} cảnh (${parsed.filter(entry=>entry.outputName).length} tên tệp). ${Math.max(0,ids.length - parsed.length)} ô đang hiện còn lại được để trống.`);
    if (andRun) void run(ids.filter(id=>next.find(scene=>scene.id===id)?.prompt.trim()), next);
  }
  function standaloneImport(text:string){importReadId.current++;setImportReading(false);setImportSources([]);setImportSourceIndex(0);setImportText(text);}
  function editImport(text:string){if(importSources.length)setImportSources(all=>all.map((source,index)=>index===importSourceIndex?{...source,text}:source));else setImportText(text);}
  async function importFiles(files?:FileList|null){
    if(clearingAll.current)return;
    if(!files?.length)return;
    const request=++importReadId.current;setImportReading(true);
    try{const sources=await readScriptFiles(Array.from(files));if(request!==importReadId.current)return;setImportSources(sources);setImportSourceIndex(0);setImportText('');setNotice(`Đã đọc ${sources.length} tệp. Kiểm tra thứ tự và toàn bộ prompt trước khi nạp.`);}
    catch(error){if(request===importReadId.current)setNotice(errorInfo(error).raw);}
    finally{if(request===importReadId.current)setImportReading(false)}
  }
  function sceneErrorReport(scene:Scene){const accountId=accountForScene(scene,settingsRef.current);const stage=status?.workerProgress?.filter(row=>row.sceneId===scene.id&&row.output===settingsRef.current.output&&(row.accountId===undefined||row.accountId===accountId)).at(-1);return JSON.stringify({version:status?.version||'unknown',time:new Date().toISOString(),output:settingsRef.current.output,sceneId:scene.id,accountId:accountForScene(scene,settingsRef.current),requestedConcurrency:settingsRef.current.requestedConcurrency,executionConcurrency:status?.accounts?.find(account=>account.id===accountForScene(scene,settingsRef.current))?.executionConcurrency,phase:stage?.phase,previousPhase:stage?.previousPhase,submitted:stage?.submitted,sentAt:stage?.sentAt,submittedAt:stage?.submittedAt,observation:stage?.observation,error:scene.error},null,2)}
  async function copySceneError(scene:Scene){
    const text=sceneErrorReport(scene);
    try{if(window.museTransport?.copyError)await window.museTransport.copyError(text);else await navigator.clipboard.writeText(text);setNotice(`Đã sao chép lỗi ô ${scene.id}.`)}catch{downloadSceneError(scene);setNotice('Đã tải báo cáo lỗi TXT vì không ghi được clipboard.')}
  }
  function downloadSceneError(scene:Scene){const url=URL.createObjectURL(new Blob([sceneErrorReport(scene)],{type:'text/plain;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download=`Muse-error-scene-${scene.id}.txt`;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
  async function diagnose() {
    if (controller.current || !diagnosticConsent || !requireProvider() || (multipleAccounts&&!sessionVerified)) return;
    setDiagnosticBusy(true); setDiagnostic(null);
    const control = new AbortController(); controller.current = control;
    const started = performance.now();
    try {
      const testSettings = normalizeSettings({ ...settings, duration: 4, resolution: '360p', imageResolution: '2k', videoInput: 'text', modifier: '', r2v: false });
      const generate = settings.output === 'image' ? generateImage : generateVideo;
      const video = await generate('A calm ocean at sunrise, gentle waves, cinematic composition.', null, testSettings, control.signal, {batchId:crypto.randomUUID(),sceneId:selectedAccount,accountId:multipleAccounts?selectedAccount:(settings.singleAccountId??1),accountMode:settings.accountMode});
      releaseVideo(video);
      const requestLabel = settings.output === 'image' ? 'ảnh 2K' : `${testSettings.duration}s · ${testSettings.resolution}`;
      const actualLabel = video.metadata ? ` Muse trả về ${video.metadata.width}×${video.metadata.height}${typeof video.metadata.duration === 'number' ? `, ${video.metadata.duration.toFixed(1)}s` : ''}.` : '';
      setDiagnostic({ message: `${settings.mode === 'demo' ? 'Luồng kiểm thử' : 'Render thử'} hoàn tất sau ${((performance.now() - started) / 1000).toFixed(1)} giây. Yêu cầu ${requestLabel}.${actualLabel} Số dư xem trên bảng tài khoản; GPU: chưa có thông tin.` });
    } catch (e) { const info = logError(e, 'Chẩn đoán'); setDiagnostic({ message: info.hint, error: info.raw }); }
    finally { controller.current = null; setDiagnosticBusy(false); setCancelling(false); void refreshStatus(); }
  }
  function exportProject() {
    const blob = new Blob([JSON.stringify({ version: 1, settings, scenes: scenes.map(({ prompt, outputName, enabled, syncSelected, renderSettings, accountId }) => ({ prompt, outputName, enabled, syncSelected, renderSettings, accountId })) }, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = 'muse-studio-project.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  async function restoreProject(file?: File) {
    if (!file || locked) return;
    if (file.size > 16 * 1024 * 1024) return setNotice('Dự án tối đa 16 MB.');
    try { const text = await file.text(); const value = JSON.parse(text);
      if (value.version !== 1 || !Array.isArray(value.scenes) || !isSlotCount(value.scenes.length)) throw new Error('Dự án không đúng định dạng Muse Studio v1 (tối đa 500 cảnh).');
      const restored = restoreWorkspace(text); updateScenes(all => { all.forEach(s => { releaseVideo(s.video); releaseVideo(s.image); }); return createScenes(MAX_SLOTS).map((scene,index)=>restored.scenes[index]||scene); }); commitSettings(restored.settings); setGlobalImage(null); setNotice('Đã mở dự án. Chọn lại ảnh tham chiếu; video và ảnh không lưu trong JSON.');
    } catch (e) { setNotice(errorInfo(e).raw); }
  }
  const connection = multipleAccounts && usingBrowser ? `Muse · ${status?.accounts?.filter(account=>selectedAccountIds.includes(account.id)).filter(hasVerifiedSession).length || 0}/${selectedAccountIds.length} tài khoản đã xác minh` : settings.mode === 'demo' ? 'Kiểm thử · không dùng AI' : usingBrowser ? (hasVerifiedSession(primaryAccount) ? 'Muse · Đã xác minh' : 'Muse · Chưa xác minh') : status?.museConfigured ? 'Đã khai báo adapter Muse' : 'Chưa kết nối Muse AI';
  const composerFeedback = composerCheck && <div className="composer-feedback" role="status"><p>{composerCheck.message}</p>{(composerCheck.error || composerCheck.details) ? <details><summary>Chi tiết trang luồng</summary><pre>{composerCheck.error || JSON.stringify(composerCheck.details, null, 2)}</pre></details> : null}</div>;

  return <div className="app-shell">
    {recoveryMode&&<aside className="recovery-banner" role="status"><strong>Chế độ khôi phục Studio</strong><p>Ảnh/video đã lưu chưa được tải vào giao diện. Tài khoản, kịch bản và thư viện cũ được giữ. Đóng ứng dụng rồi mở Muse AI Studio.exe để trở về chế độ thường.</p></aside>}
    <input ref={imageInput} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={e => { void handleImage(e.target.files?.[0]); e.target.value = ''; }}/>
    <input ref={batchImageInput} type="file" accept="image/png,image/jpeg,image/webp" multiple hidden onChange={e => { const files=Array.from(e.currentTarget.files||[]);e.currentTarget.value='';void importImages(files); }}/>
    <input ref={fileInput} type="file" accept=".txt,.srt" multiple hidden onChange={e => { void importFiles(e.target.files); e.target.value = ''; }}/>
    <header className="topbar">
      <div className="studio-tabs" aria-label="Loại nội dung"><button disabled={locked} aria-pressed={settings.output === 'video'} onClick={() => changeSettings({ output: 'video' })}><Video size={17}/>Tạo video</button><button disabled={locked} aria-pressed={settings.output === 'image'} onClick={() => changeSettings({ output: 'image' })}><ImagePlus size={17}/>Tạo ảnh hàng loạt</button><span>MUSE AI STUDIO · ẢNH / VIDEO</span></div>
      <div className="actions-row">
        <button className="button primary" title={renderBlocked ? connectionProblem : `Thêm các ô còn trống · ${executionLanes} luồng xử lý`} disabled={renderLocked || !enabled || renderBlocked || !visibleScenes.some(scene => scene.enabled && scene.prompt.trim() && !renderJobs.current.has(scene.id) && sourceReady(scene) && accountReady(scene) && (!scene[settings.output] || !matchesRequest(libraryRef.current.find(entry => entry.id === scene[settings.output]?.savedId), scene, settings)))} onClick={() => void run(undefined,undefined,false,'all')}><Play size={17} fill="currentColor"/>TẠO {slotCount} {outputLabel.toLocaleUpperCase('vi')}</button>
        {parallelCount>1&&<button className="button" disabled={connectionLocked||busy||renderBlocked||!enabled} onClick={()=>void runParallel()}><Play size={17}/>{multipleAccounts?'TẠO SONG SONG':`TẠO SONG SONG ${parallelCount} Ô`}</button>}
        {busy && <button className="button danger" onClick={cancel} disabled={cancelling}><Square size={16}/>{cancelling ? 'Đang dừng…' : batch ? 'Dừng tất cả luồng' : 'Dừng tác vụ'}</button>}
        <button className="button" title="Lưu các kết quả đang chọn vào một thư mục thường, tự đánh số tiếp" disabled={!done || downloading || libraryLoading} onClick={() => void downloadAll()}><Download size={17}/>{downloading ? 'Đang lưu thư mục…' : `Tải tất cả (${done}/${slotCount})`}</button>
        <button className="button" disabled={downloading} onClick={() => void chooseExportDirectory().then(result => { if (!result.cancelled) setNotice(`Đã chọn nơi lưu: ${result.name}`); }).catch(error => setNotice(logError(error,'Chọn thư mục').raw))}><FolderOpen size={17}/>Thư mục lưu</button>
        <button className="button" disabled={locked} onClick={() => setModal('import')}><FileText size={18}/>Nhập TXT / SRT</button>
        <button className="button" disabled={locked||busy||!enabled} title="Gán ảnh theo thứ tự tên tệp vào các ô đang bật" onClick={()=>batchImageInput.current?.click()}><ImagePlus size={18}/>Nhập ảnh hàng loạt</button>
        <button className="button" onClick={() => setModal('accounts')}><Users size={19}/>Tài khoản Muse</button>
        <button className="button" onClick={()=>void openAutomation()}><Link2 size={17}/>Cổng API</button><button className="button danger" disabled={recoveryMode||!library.length||busy||locked||downloading} onClick={()=>setModal('clear-media')}><Trash2 size={16}/>Xóa toàn bộ</button>
        <button className="button diagnostic-button" onClick={() => setModal('diagnostics')}><ShieldPlus size={19}/>Chẩn đoán API</button>
        <span className={`connection-pill ${settings.mode === 'demo' ? 'is-demo' : providerReady ? 'connected' : ''}`} title="Mở Chẩn đoán API để cấu hình kết nối"><i/>{connection}</span>
      </div>
      <div className="settings-row">
        {settings.output === 'video' && <><label className="setting model-setting"><span>MODEL:</span><select aria-label="Model AI" disabled={locked} value={editingSettings.model} onChange={e => changeSettings({ model: e.target.value as Settings['model'] })}>{MUSE_MODELS.map(model => <option key={model} value={model}>{model}</option>)}</select></label><div className="setting"><span>NGUỒN:</span><div className="segmented"><button disabled={locked} aria-pressed={editingSettings.videoInput === 'text'} onClick={() => changeSettings({ videoInput: 'text' })}>Từ prompt</button><button disabled={locked} aria-pressed={editingSettings.videoInput === 'image'} onClick={() => changeSettings({ videoInput: 'image' })}>Từ ảnh</button></div></div></>}
        <div className="setting"><span>KHUNG:</span><div className="segmented">{(['16:9', '9:16'] as const).map(ratio => <button key={ratio} disabled={locked} aria-pressed={editingSettings.aspectRatio === ratio} onClick={() => changeSettings({ aspectRatio: ratio })}>{ratio}</button>)}</div></div>
        {settings.output === 'video' ? <><label className="setting"><span>THỜI LƯỢNG:</span><select aria-label="Thời lượng" value={editingSettings.duration} disabled={locked || editingSettings.model !== 'Omni 1.1 Flash'} onChange={e => changeSettings({ duration: Number(e.target.value) })}>{[4, 6, 8, 10].map(n => <option key={n} value={n}>{n} giây</option>)}</select></label><label className="setting"><span>ĐỘ NÉT VIDEO:</span><select aria-label="Chất lượng" value={editingSettings.resolution} disabled={locked} onChange={e => changeSettings({ resolution: e.target.value as Settings['resolution'] })}><option value="360p">360p (Thử nhanh)</option><option value="720p">720p · HD</option><option value="1080p">1080p · Full HD</option><option value="2k">2K · 2560×1440</option><option value="4k">4K · 3840×2160</option></select></label></> : <label className="setting"><span>ĐỘ NÉT ẢNH:</span><select aria-label="Độ nét ảnh" value={editingSettings.imageResolution} disabled={locked} onChange={e => changeSettings({ imageResolution: e.target.value as Settings['imageResolution'] })}><option value="2k">2K · 2560px cạnh dài</option><option value="4k">4K · 3840px cạnh dài</option></select></label>}
        <div className="setting sync-setting"><label className="checkbox-label"><input type="checkbox" checked={editingSettings.r2v} disabled={locked} onChange={e => changeSettings({ r2v: e.target.checked })}/>Đồng nhất nhân vật</label><button className="micro-button" disabled={locked} onClick={() => void chooseImage('global')}>+ Chọn ảnh</button></div>
      </div>
    </header>

    <main>
      {renderBlocked && <section className="connection-warning" aria-label="Cần kết nối tạo video"><CircleAlert size={20}/><div><strong>{settings.mode === 'muse' && statusLoading ? 'Đang kiểm tra kết nối' : 'Chưa thể tạo ảnh/video AI'}</strong><p>{connectionProblem}</p><p>Kịch bản và ảnh vẫn có thể chỉnh sửa. Tạo ảnh/video và AI Enhance sẽ bật sau khi có kết nối phù hợp.</p></div><button className="button" onClick={() => setModal(usingBrowser ? 'accounts' : 'diagnostics')}>{usingBrowser ? 'Kết nối tài khoản Muse' : 'Xem cách kết nối'}</button></section>}
      {status?.restoringSessions&&<p className="transport-note" role="status">Đang khôi phục các phiên Muse đã lưu trên máy… Không cần nhập lại email nếu phiên còn hiệu lực.</p>}
      {usingBrowser && settings.mode === 'muse' && <p className="transport-note">Muse nhận mô hình, thời lượng và tỉ lệ dưới dạng yêu cầu trong prompt. Ảnh/video hiển thị kích thước thật; nếu Muse trả thấp hơn 2K/4K, tool sẽ ghi Chưa đạt yêu cầu.</p>}
      {settings.mode === 'demo' && <div className="demo-banner"><FlaskConical size={16}/>CHẾ ĐỘ KIỂM THỬ · Dùng tệp mẫu 640×360 có nhãn. Không tạo nội dung AI từ prompt hoặc ảnh.</div>}
      <section className="account-mode-bar" aria-label="Lựa chọn chế độ tài khoản">
        <label>Chế độ tài khoản <select aria-label="Chế độ tài khoản" disabled={connectionLocked||busy} value={expandedMode?'single':'multiple'} onChange={e=>changeAccountMode(e.target.value as Settings['accountMode'])}><option value="single">Một tài khoản</option><option value="multiple" disabled={!status?.multiAccount}>Nhiều tài khoản · mỗi tài khoản 1 luồng</option></select></label>
        {status?.multiAccount&&<label>Số tài khoản <input type="number" aria-label="Số tài khoản chạy" min={1} max={MAX_ACCOUNTS} value={selectedAccountIds.length} disabled={connectionLocked||busy} onChange={e=>{const count=Number(e.target.value);if(count>=1&&count<=MAX_ACCOUNTS&&Number.isInteger(count))applyAccountPlan(Array.from({length:count},(_,i)=>i+1),requestedLanes,standardMode?{}:settingsRef.current.accountLaneOverrides,standardMode?'standard':'expanded')}}/></label>}
        <label>Ô chạy / tài khoản <select aria-label="Ô chạy mỗi tài khoản" disabled={connectionLocked||busy} value={requestedLanes} onChange={e=>void changeConcurrency(Number(e.target.value))}>{(standardMode?[1]:Array.from({length:MAX_ACCOUNT_LANES},(_,i)=>i+1)).map(n=><option key={n} value={n}>{n} ô</option>)}</select></label>
        <label>Số ô <select aria-label="Số ô" disabled={locked||busy} value={slotCount} onChange={e=>resizeSlots(Number(e.target.value))}>{[...new Set([...STREAM_OPTIONS,slotCount])].sort((a,b)=>a-b).map(count=><option key={count} value={count}>{count} ô</option>)}</select></label>
        <button className="button" onClick={()=>setModal('accounts')}><Users size={17}/>Quản lý tài khoản</button>
        {embeddedLogin&&status?.multiAccount&&<button className="button" disabled={connectionLocked||busy||!visibleScenes.length}
          onClick={()=>setModal('proxy-import')}><FileText size={16}/>Nhập proxy TXT</button>}
        {expandedMode&&selectedAccountIds.length===1&&status?.multiAccount&&<label>Tài khoản chạy mọi ô <select aria-label="Tài khoản chạy mọi ô" disabled={connectionLocked} value={selectedAccountIds[0]} onChange={e=>{const id=Number(e.target.value);if(multipleAccounts)applyAccountPlan([id],requestedLanes,{},'expanded');else changeSettings({singleAccountId:id,expandedPlan:{accountIds:[id],lanes:requestedLanes}},false);void selectAccount(id)}}>{status.accounts?.map(account=><option key={account.id} value={account.id}>{String(account.id).padStart(2,'0')} · {account.label}</option>)}</select></label>}
      </section>
      {expandedMode&&status?.multiAccount&&<section className="account-pool-picker" aria-label="Chọn tài khoản tham gia"><strong>{selectedAccountIds.length} tài khoản · {accountPlanTotal} ô song song yêu cầu</strong><p className="small muted">Trong mục Một tài khoản, đang yêu cầu {requestedLanes} ô mỗi tài khoản. Có thể chọn riêng 1–10 ô ở từng tài khoản bên dưới.</p><div className="preset-row"><button className="micro-button" disabled={connectionLocked||busy} onClick={()=>applyAccountPlan(Array.from({length:10},(_,i)=>i+1),6,{})}>10 tài khoản × 6 ô</button><button className="micro-button" disabled={connectionLocked||busy} onClick={()=>applyAccountPlan(selectedAccountIds,requestedLanes,{})}>Đồng bộ số ô cả nhóm</button></div><div className="visible-slot-options">{Array.from({length:MAX_ACCOUNTS},(_,i)=>i+1).map(id=><div className="account-plan-item" key={id}><label><input type="checkbox" aria-label={`Chọn tài khoản chạy ${id}`} checked={selectedAccountIds.includes(id)} disabled={connectionLocked||busy} onChange={e=>applyAccountPlan(e.target.checked?[...selectedAccountIds,id]:selectedAccountIds.filter(value=>value!==id))}/>{status?.accounts?.find(account=>account.id===id)?.label||`Muse ${id}`}</label>{selectedAccountIds.includes(id)&&<select aria-label={`Ô chạy tài khoản ${id}`} disabled={connectionLocked||busy} value={lanesForAccount(settings,id)} onChange={e=>applyAccountPlan(selectedAccountIds,requestedLanes,{...settingsRef.current.accountLaneOverrides,[id]:Number(e.target.value)})}>{Array.from({length:10},(_,i)=><option key={i+1} value={i+1}>{i+1} ô</option>)}</select>}{embeddedLogin&&proxyButton(id,undefined,true)}</div>)}</div></section>}

      {multipleAccounts&&<section className="visible-slot-picker" aria-label="Chọn ô tài khoản hiển thị"><strong>Chọn ô tài khoản cần chạy</strong><p>Chỉ các ô được tích mới hiện và nhận TXT/SRT, theo thứ tự số ô. Bỏ tích giữ nguyên prompt, kết quả và tài khoản của ô.</p><div className="preset-row"><button className="micro-button" disabled={connectionLocked||busy} onClick={()=>setVisibleSlots(Array.from({length:settings.slotCount},(_,i)=>i+1))}>Hiện tất cả {settings.slotCount} ô</button><button className="micro-button" disabled={connectionLocked||busy} onClick={()=>setVisibleSlots([])}>Ẩn tất cả ô</button></div><div className="visible-slot-options">{scenes.slice(0,Math.max(40,settings.slotCount)).map(scene=><label key={scene.id}><input type="checkbox" aria-label={`Hiện ô ${scene.id}`} checked={activeSlotIds.includes(scene.id)} disabled={connectionLocked||busy} onChange={e=>setVisibleSlots(e.target.checked?[...activeSlotIds,scene.id]:activeSlotIds.filter(id=>id!==scene.id))}/><span>Ô {String(scene.id).padStart(2,'0')} · {status?.accounts?.find(account=>account.id===accountFor(scene.id))?.label??`Muse ${accountFor(scene.id)}`}</span></label>)}</div><small>Đang chọn {slotCount} ô: {activeSlotIds.join(', ')||'chưa chọn ô nào'}.</small></section>}

      <section className="single-account-panel" aria-label="Một tài khoản Muse và số dư">
        <div><span className="eyebrow">{standardMode?'MẶC ĐỊNH · MỖI TÀI KHOẢN MỘT LUỒNG':'MỘT TÀI KHOẢN · MỞ RỘNG CHẠY SONG SONG'}</span><h2>{multipleAccounts?`${selectedAccountIds.length} tài khoản · ${slotCount} ô`:`Một tài khoản · ${slotCount} cảnh`}</h2><p>{standardMode?'Mỗi tài khoản giữ cố định một luồng.':`Mục Một tài khoản: yêu cầu ${requestedLanes} ô mỗi tài khoản; các lựa chọn riêng được áp dụng theo từng hồ sơ.`} Hiện đã xác minh {executionLanes} ô sẵn sàng; các ô còn lại chờ đến lượt. Tool chuẩn bị hội thoại riêng trước khi gửi prompt.</p><div className="concurrency-controls"><label htmlFor="muse-concurrency">Số luồng mỗi tài khoản:</label><select id="muse-concurrency" disabled={connectionLocked||busy} value={requestedLanes} onChange={e=>void changeConcurrency(Number(e.target.value))}>{(standardMode?[1]:Array.from({length:10},(_,i)=>i+1)).map(n=><option key={n} value={n}>{n} · Yêu cầu song song</option>)}</select>{usingBrowser&&!multipleAccounts&&<button className="micro-button" disabled={connectionLocked||!hasVerifiedSession(primaryAccount)} onClick={()=>void changeConcurrency(requestedLanes)}>Kiểm tra luồng</button>}<small>{standardMode?'Giữ cố định 1 tài khoản = 1 luồng; 10 tài khoản = 10 luồng.':'Chọn số tài khoản và số ô trong mục Một tài khoản. Ví dụ 10 tài khoản × 6 ô = 60 ô.'}</small></div></div>
        <div className="single-account-controls">{status?.multiAccount && <label>Tài khoản đang chọn <select aria-label="Tài khoản đang chọn" disabled={connectionLocked} value={selectedAccount} onChange={e=>void selectAccount(Number(e.target.value))}>{status.accounts?.map(account=><option key={account.id} value={account.id}>{String(account.id).padStart(2,'0')} · {account.label}</option>)}</select></label>}<strong className={providerReady ? 'mint' : 'muted'}>{usingBrowser ? accountStateName(museAccount) : connection}</strong><button className="button" disabled={connectionLocked || !usingBrowser} onClick={() => void connectAccount()}><Link2 size={15}/>{connectingId !== null ? 'Đang kết nối…' : embeddedLogin ? 'Đăng nhập Muse trong tool' : 'Kết nối Muse'}</button><button className="micro-button" disabled={connectionLocked || !usingBrowser} onClick={() => void connectAccount(true)}>Kiểm tra phiên</button><button className="micro-button" disabled={connectionLocked || !usingBrowser || !sessionVerified} onClick={() => void checkComposer()}>Kiểm tra ô Message</button><p className="connection-feedback" role="status">{connectingId !== null ? 'Đang kiểm tra phiên Muse…' : connectionError || museAccount?.connectionMessage || (hasVerifiedSession(museAccount) ? 'Phiên Muse đã được xác minh.' : 'Hoàn tất đăng nhập trong tab Muse rồi quay về Studio để tự kết nối.')}</p>{composerFeedback}</div>
        <div className="balance-card" data-testid="account-balance"><span>SỐ DƯ TÀI KHOẢN MUSE</span><strong>{settings.mode === 'demo' ? 'Chế độ kiểm thử' : balanceAccount?.balance ? `${balanceAccount.balance.valueText} ${balanceAccount.balance.unit}` : 'Chưa đọc được'}</strong><small>{balanceAccount?.balance ? `Đọc lúc ${new Date(balanceAccount.balance.observedAt).toLocaleTimeString('vi-VN')}` : 'Không tự suy đoán token hoặc credit'}</small><button className="micro-button" disabled={connectionLocked || !usingBrowser || !hasVerifiedSession(museAccount)} onClick={() => void connectAccount(true)}><RefreshCw size={12}/>Cập nhật số dư</button></div>
      </section>
      {usingBrowser&&status?.concurrencyWarning&&<div className="demo-banner" role="status"><CircleAlert size={17}/>{status.concurrencyWarning} Tool giữ đủ {slotCount} ô; số luồng thực tế: {executionLanes}.</div>}
      <section className="character-banner" aria-label="Đồng nhất nhân vật">
        <button className={`global-image ${globalImage ? 'has-image' : ''}`} disabled={locked} onClick={() => void chooseImage('global')} aria-label={globalImage ? 'Đổi ảnh nhân vật chung' : 'Tải ảnh nhân vật chung'}>
          {globalImage?.url ? <img src={globalImage.url} alt="Ảnh nhân vật chung"/> : <><ImagePlus size={22}/><span>{globalImage ? 'Đổi ảnh' : 'Tải ảnh NV'}</span></>}
        </button>
        <div className="character-copy"><h1><ScanFace size={22}/>ẢNH THAM CHIẾU NHÂN VẬT / ẢNH ĐẦU VÀO <span className="tag">R2V Reference</span></h1><p>{globalImage ? globalImage.name : 'Chọn ảnh chân dung để giữ nhân vật, hoặc ảnh nguồn cho video. Bỏ Đồng nhất nhân vật để Muse tạo độc lập theo từng prompt.'}</p>{globalImage && <div className="image-actions"><button disabled={locked} onClick={() => void chooseImage('global')}>Đổi ảnh khác</button><button disabled={locked} onClick={() => { const old = globalImage; setGlobalImage(null); updateScenes(all => all.map(s => s.reference?.id === old.id ? { ...invalidate(s), reference: null } : s)); }}>Gỡ ảnh chung</button></div>}</div>
        <label className="auto-sync"><input type="checkbox" disabled={locked} checked={settings.autoSync} onChange={e => { changeSettings({ autoSync: e.target.checked }, false); if (e.target.checked && globalImage) applyReference(globalImage); }}/><span><b>Bật đồng nhất tự động</b><small>{settings.autoSync ? 'Đang bật R2V khung' : 'Gán ảnh thủ công'}</small></span></label>
        <button className="button apply-all" disabled={locked || !globalImage} onClick={() => { applyReference(globalImage); setNotice('Đã gán ảnh chung theo lựa chọn đồng bộ.'); }}><Users size={18}/>Áp dụng cho {settings.syncOperations?syncIds.length:1} cảnh</button>
      </section>

      <section className="workstation-heading">
        <div className="studio-icon"><Video size={23}/></div><div className="heading-copy"><h2>{slotCount}-SLOT {settings.output === 'image' ? 'IMAGE' : 'VIDEO'} WORKSTATION <span className="tag">MUSE STUDIO ENGINE</span></h2><p>Điều phối {slotCount} phân cảnh · Model yêu cầu: <span>{settings.output === 'image' ? 'Muse tạo ảnh' : settings.model}</span> · Gửi yêu cầu và ảnh đến Muse; tính năng khả dụng do Muse quyết định.</p></div>
        <div className="progress-box"><span>{busy ? `${runningCount}/${slotCount} luồng đang chạy` : 'Tiến độ tạo:'}</span><div className="progress-track" role="progressbar" aria-label="Tiến độ tạo" aria-valuemin={0} aria-valuemax={slotCount} aria-valuenow={done}><div style={{ width: `${done / Math.max(1,slotCount) * 100}%` }}/></div><b>{done}/{slotCount}</b></div>
      </section>

      {scriptFiles.length>0&&<section className="script-file-queue" data-collapsed={queueHidden} aria-label="Hàng chờ TXT SRT"><div className="preset-row"><strong>Hàng chờ TXT / SRT · {scriptFiles.reduce((sum,file)=>sum+file.entries.length,0)} prompt · dùng {slotCount} ô hiện có</strong>
        <button type="button" className="micro-button" aria-expanded={!queueHidden} aria-controls="script-queue-body" onClick={toggleQueue}>{queueHidden?'Hiện hàng chờ':'Ẩn hàng chờ'}</button>
        {scriptQueueActive&&<button className="button" onClick={pauseScriptQueue}>Ngừng nạp thêm prompt</button>}
        </div>
        <div id="script-queue-body" hidden={queueHidden}><div className="preset-row"><button className="button primary" disabled={renderLocked||renderBlocked} onClick={()=>startScriptQueue()}>Chạy mục đã chọn</button><button className="button" disabled={downloading||libraryLoading} onClick={()=>void downloadQueueResults()}>Tải kết quả đã chọn</button><button className="micro-button" onClick={()=>void changeScriptQueue(files=>files.map(file=>({...file,selected:true})))}>Chọn tất cả tệp</button><button className="micro-button" onClick={()=>void changeScriptQueue(files=>files.map(file=>({...file,selected:false})))}>Bỏ chọn tệp</button></div><p className="small muted">Lần lượt nạp đủ prompt theo số ô đang mở. Kết quả cũ giữ trong thư viện. Lỗi hoặc tệp đã tạo không tự chạy lại. Chọn riêng từng prompt bên trong mỗi tệp.</p>{scriptFiles.map(file=>{const page=queuePages[file.id]||0,pending=file.entries.filter(entry=>entry.state==='pending').length,finished=file.entries.filter(queueResultAvailable).length,removed=queueResultsReady?file.entries.filter(entry=>entry.state==='done'&&!queueResultAvailable(entry)).length:0,failed=file.entries.filter(entry=>entry.state==='error'||entry.state==='cancelled').length;return <details className="queue-file" key={file.id} onToggle={event=>{if(event.target===event.currentTarget){const open=event.currentTarget.open;setOpenQueueFiles(value=>({...value,[file.id]:open}));}}}><summary><input type="checkbox" aria-label={`Chọn tệp ${file.name}`} checked={file.selected} onClick={event=>event.stopPropagation()} onChange={event=>void changeScriptQueue(files=>files.map(value=>value.id===file.id?{...value,selected:event.target.checked}:value))}/><strong>{file.name}</strong><span>{file.entries.length} prompt · {pending} chưa chạy · {finished} xong · {failed} lỗi/dừng{removed?` · ${removed} đã xoá/không còn kết quả`:''}</span></summary><div className="preset-row"><button className="button" aria-label={`Chạy tệp ${file.name}`} disabled={renderLocked||renderBlocked||!pending} onClick={()=>startScriptQueue([file.id])}>Chạy tệp này</button><button className="button" aria-label={`Tải kết quả tệp ${file.name}`} disabled={downloading||libraryLoading||!finished} onClick={()=>void downloadQueueResults([file.id])}>Tải kết quả tệp</button><button className="micro-button" onClick={()=>void changeScriptQueue(files=>files.map(value=>value.id===file.id?{...value,entries:value.entries.map(entry=>({...entry,selected:true}))}:value))}>Chọn cả tệp</button><button className="micro-button" onClick={()=>void changeScriptQueue(files=>files.map(value=>value.id===file.id?{...value,entries:value.entries.map(entry=>({...entry,selected:false}))}:value))}>Bỏ chọn prompt</button><button className="micro-button" disabled={!failed||scriptQueueActive||busy} title="Kiểm tra lịch sử Muse trước; thao tác này cho phép gửi lệnh tạo mới đối với mục lỗi đã chọn." onClick={()=>void changeScriptQueue(files=>files.map(value=>value.id===file.id?{...value,entries:value.entries.map(entry=>entry.selected&&['error','cancelled'].includes(entry.state)?{...entry,state:'pending',error:undefined}:entry)}:value))}>Đưa mục lỗi đã chọn về chờ</button></div>{openQueueFiles[file.id]&&file.entries.slice(page*50,(page+1)*50).map(entry=><div className="queue-entry" key={entry.id}><input type="checkbox" aria-label={`Chọn prompt ${entry.index} của ${file.name}`} checked={entry.selected} disabled={entry.state==='running'} onChange={event=>void editQueueEntry(entry.id,{selected:event.target.checked})}/><span><strong>[{entry.index}] {entry.outputName||'Tự đánh số khi tải'}</strong><small>{entry.state==='done'&&queueResultsReady&&!queueResultAvailable(entry)?'Đã xoá/không còn kết quả':({pending:'Chưa chạy',running:'Đang xử lý',done:'Hoàn tất',error:'Lỗi · cần kiểm tra',cancelled:'Đã dừng'})[entry.state]}</small><details><summary>Xem prompt</summary><p>{entry.prompt}</p>{entry.error&&<pre>{entry.error}</pre>}</details></span></div>)}{file.entries.length>50&&<div className="preset-row"><button className="micro-button" disabled={!page} onClick={()=>setQueuePages(value=>({...value,[file.id]:page-1}))}>Trang trước</button><span>{page+1}/{Math.ceil(file.entries.length/50)}</span><button className="micro-button" disabled={(page+1)*50>=file.entries.length} onClick={()=>setQueuePages(value=>({...value,[file.id]:page+1}))}>Trang sau</button></div>}</details>})}
        </div>
      </section>}
      {busy && usingBrowser && <p className="transport-note" role="status">Tool: {actualProgress.filter(stage => stage.active && !stage.submitted).length} ô đang chuẩn bị/chờ · {actualProgress.filter(stage => stage.submitted).length} prompt đã hiển thị trên trang Muse. Các ô đang chạy: {runningCount}. Muse quyết định thời gian xử lý và trả kết quả.</p>}
      <section className="sync-controls" aria-label="Đồng bộ thao tác">
        <button className={`button ${settings.syncOperations?'primary':''}`} aria-pressed={settings.syncOperations} onClick={()=>changeSettings({syncOperations:!settings.syncOperations},false)} disabled={locked}>Đồng bộ thao tác: {settings.syncOperations?'BẬT':'TẮT'}</button>
        <button className={`button ${settings.syncCharacter?'primary':''}`} aria-pressed={Boolean(settings.syncCharacter)} disabled={locked||(!settings.syncCharacter&&!syncIds.length)} onClick={toggleCharacterSync}>Đồng bộ prompt và ảnh: {settings.syncCharacter?'BẬT':'TẮT'}</button>
        <label>Ô đang chỉnh <select aria-label="Ô đang chỉnh" value={editingScene.id} onChange={e=>{const id=Number(e.target.value);setFocusedScene(id);setScenePage(Math.floor(visibleScenes.findIndex(scene=>scene.id===id)/scenePageSize));}}>{visibleScenes.map(scene=><option key={scene.id} value={scene.id}>Ô {String(scene.id).padStart(2,'0')}</option>)}</select></label>
        <span>{settings.syncOperations?`Cài đặt và ảnh áp dụng cho ${syncIds.length} ô đã chọn.`:`Cài đặt và ảnh chỉ áp dụng ô ${editingScene.id}.`}</span>
        <button className="micro-button" disabled={locked} onClick={()=>updateScenes(all=>all.map(scene=>activeSlotIds.includes(scene.id)?{...scene,syncSelected:true}:scene))}>Chọn tất cả</button><button className="micro-button" disabled={locked} onClick={()=>updateScenes(all=>all.map(scene=>activeSlotIds.includes(scene.id)?{...scene,syncSelected:false}:scene))}>Bỏ chọn</button>
        <button className="button" disabled={locked||!settings.syncOperations||!syncIds.length} onClick={synchronizeNow}>Đồng bộ ngay từ ô {editingScene.id}</button>
        <button className="button" disabled={renderLocked||!settings.syncOperations||!syncIds.length||renderBlocked} onClick={()=>void run(syncIds,undefined,false,'all')}>Tạo ô đã chọn</button><button className="button danger" disabled={!settings.syncOperations||!syncIds.some(id=>renderJobs.current.has(id))} onClick={()=>syncIds.forEach(cancelScene)}>Dừng ô đã chọn</button>
        <button className="button danger" disabled={clearVideosLocked||!videoResultCount} title="Xoá mọi bản video trong thư viện tool, gồm cả ô đang ẩn và các lượt tạo trước" onClick={()=>{if(!clearVideosLocked)setModal('clear-videos')}}><Trash2 size={16}/>Xoá tất cả video đã tạo</button>
        {usingBrowser&&status?.canRecoverMedia&&<button className="button" disabled={renderLocked} title="Chỉ lấy tệp đã tạo trong Muse, không gửi lệnh tạo mới" onClick={()=>recoverExisting()}>Nhận lại từ Muse</button>}
      </section>
      {settings.output === 'image' && visibleScenes.some(s => s.image) && <div className="image-batch-actions"><button className="button" disabled={locked} onClick={() => useImagesForVideo()}><Video size={16}/>Chuyển bộ ảnh đã tạo sang video</button><span>Giữ ảnh và prompt, dùng ảnh đã tạo làm khung hình đầu.</span></div>}
      {scenePages>1&&<div className="preset-row" aria-label="Trang các ô"><button className="button" disabled={!currentScenePage} onClick={()=>setScenePage(currentScenePage-1)}>Trang ô trước</button><span>Trang {currentScenePage+1} / {scenePages} · {slotCount} ô</span><button className="button" disabled={currentScenePage+1>=scenePages} onClick={()=>setScenePage(currentScenePage+1)}>Trang ô sau</button></div>}
      <section className="scene-grid" aria-label="Các ô ảnh và video">{!slotCount&&<p>Chọn các ô tài khoản ở trên để nhập kịch bản và chạy.</p>}{sceneCards.map(scene => {
        const currentSettings=sceneSettings(settings,scene);
        const stage=actualProgress.find(stage=>stage.sceneId===scene.id&&stage.active);
        const media = scene[settings.output];
        const history = historyByScene.get(scene.id)||[];
        const sceneBusy = scene.status === 'running' || scene.status === 'queued';
        const needsSource = settings.output === 'video' && currentSettings.videoInput === 'image' && !scene.reference && !scene.image;
        const quality = media ? meetsResolution(media) : null;
        const preferRecovery=usingBrowser&&status?.canRecoverMedia&&Boolean(scene.error&&/MUSE_NO_VIDEO|MUSE_VIDEO_MISMATCH|MUSE_VIDEO_PREVIEW|MUSE_VIDEO_NOT_ATTACHED|MUSE_BATCH_UNMATCHED|MUSE_MEDIA_UNREADABLE|MUSE_TIMEOUT|MUSE_WAIT_LIMIT|MUSE_RECOVER_/.test(scene.error));
        return <article key={scene.id} className={`scene-card ${!scene.enabled ? 'disabled-card' : ''} status-${scene.status}`} data-testid={`scene-${scene.id}`}>
          <header className="scene-header"><span className="scene-number">#{String(scene.id).padStart(2, '0')}</span><span className={`status-badge ${scene.status}`}>{scene.status === 'running' && <LoaderCircle className="spin" size={10}/>}{statusNames[scene.status]}</span><label className="scene-enable"><input type="checkbox" aria-label={`Bật cảnh ${scene.id}`} checked={scene.enabled} disabled={locked} onChange={e => changeScene(scene.id, { enabled: e.target.checked }, false)}/>Bật</label><span className="same-account-tag" title={status?.accounts?.find(account=>account.id===accountFor(scene.id))?.label}>{`Muse ${String(accountFor(scene.id)).padStart(2,'0')}`}</span></header>
          <div className="card-content">{scene.outputName&&<h3 className="scene-title" title={scene.outputName}>[{scene.id}] {scene.outputName}</h3>}<div className="scene-sync"><label><input type="checkbox" aria-label={`Chọn đồng bộ cảnh ${scene.id}`} checked={scene.syncSelected!==false} disabled={locked} onChange={e=>changeScene(scene.id,{syncSelected:e.target.checked},false)}/>Đồng bộ</label><button className="micro-button" aria-label={`Chỉnh cài đặt ô ${scene.id}`} aria-pressed={editingScene.id===scene.id} onClick={()=>setFocusedScene(scene.id)}>Chỉnh ô</button></div><p className="scene-config">{currentSettings.aspectRatio} · {settings.output==='image'?currentSettings.imageResolution.toUpperCase():`${currentSettings.resolution.toUpperCase()} · ${currentSettings.duration}s`}</p>{multipleAccounts&&status?.multiAccount&&<label className="scene-account-selector">Tài khoản Muse <select aria-label={`Tài khoản cảnh ${scene.id}`} value={accountFor(scene.id)} disabled={connectionLocked} onChange={e=>changeScene(scene.id,{accountId:Number(e.target.value)})}>{status.accounts?.map(account=><option key={account.id} value={account.id}>{String(account.id).padStart(2,'0')} · {account.label} · {accountStateName(account)}</option>)}</select></label>}{embeddedLogin&&proxyButton(accountFor(scene.id),scene.id)}{multipleAccounts && settings.mode==='muse' && !accountReady(scene) && <p className="source-note red">Chưa xác minh Muse {String(accountFor(scene.id)).padStart(2,'0')}. <button className="micro-button" disabled={connectionLocked} onClick={()=>void connectAccount(false,accountFor(scene.id))}>Đăng nhập</button></p>}
            {settings.mode==='muse'&&quotaWarnings[accountFor(scene.id)]&&<strong className="source-note red" role="status">Muse {accountFor(scene.id)} · {quotaWarnings[accountFor(scene.id)]}</strong>}
            {stage&&<p className="worker-phase" role="status">{({'preparing':'Chuẩn bị luồng','checking-session':'Kiểm tra phiên','opening-page':'Tải trang Muse','waiting-editor':'Chuẩn bị ô Message','waiting-attachment':'Chờ Muse dọn ảnh của lượt đã gửi','cancelled-provider':'Đã dừng ô · chờ Muse kết thúc tác vụ đã nhận','waiting-serial':'Tự chuyển tuần tự · chờ đến lượt','waiting-slot':'Chờ ô trống trên tài khoản','waiting-cohort':'Đã sẵn sàng · chờ các ô cùng lượt để gửi đồng thời','waiting-composer':'Đang chờ ô soạn Muse','waiting-provider':'Chờ Muse kết thúc lượt trước','sending':'Đang gửi prompt','submitted':'Đã gửi yêu cầu · chờ tệp mới, tối đa 250 giây','reply-received':'Muse đã trả lời · đang kiểm tra kết quả','timeout':'Hết thời gian chờ Muse','recovering':'Nhận lại tệp đã tạo · không gửi prompt','downloading':'Đang tải kết quả'} as Record<string,string>)[stage.phase]||stage.phase}{stage.startedAt?` · ${Math.max(0,Math.floor((Date.now()-stage.startedAt)/1000))}s`:''}</p>}
            <div className="video-preview">{media ? <>{media.kind === 'image' ? <button className="image-open" aria-label={`Xem ảnh cảnh ${scene.id}`} onClick={() => { setViewerNatural(false); setViewer({ id: scene.id, media:{...media,outputName:scene.outputName} }); }}><img className="generated-image" loading="lazy" decoding="async" src={media.url} alt={`Ảnh kết quả cảnh ${scene.id}`}/></button> : <video src={media.url} controls playsInline preload="none" aria-label={`Video cảnh ${scene.id}`}/>} {media.demo && <span className="preview-label">{media.kind === 'image' ? 'ẢNH KIỂM THỬ' : 'CLIP KIỂM THỬ'}</span>}</> : <div className="empty-video">{scene.status === 'running' ? <LoaderCircle className="spin" size={25}/> : settings.output === 'image' ? <ImagePlus size={23}/> : <Clapperboard size={23}/>}<span>{scene.status === 'running' ? scene.enhancing ? 'Đang trau chuốt prompt…' : settings.mode==='demo'?'Đang tạo bản kiểm thử…':stage?.phase==='downloading'?'Đang tải tệp từ Muse…':stage?.phase==='recovering'?'Đang nhận lại tệp từ Muse…':'Đang chờ tệp mới từ Muse…' : scene.status === 'queued' ? (renderJobs.current.get(scene.id)?.preparing ? 'Đang chuẩn bị luồng Muse…' : 'Chờ luồng trống…') : scene.status === 'error' ? `Tạo ${outputLabel} thất bại` : !scene.enabled ? 'Cảnh đã tắt' : `Chưa khởi tạo ${outputLabel}`}</span>{scene.status === 'running' && <small>Có thể mất vài phút</small>}</div>}</div>
            {sceneBusy&&stage?.observation&&<div className="scene-observation">{!stage.observation.recoveryOnly&&stage.observation.batchSize&&<p>Một yêu cầu Muse · {stage.observation.batchSize} prompt · tối đa 250 giây</p>}<p>{stage.observation.visibleVideos||stage.observation.visibleImages?`Phát hiện ${settings.output==='video'?stage.observation.visibleVideos:stage.observation.visibleImages} nguồn ${outputLabel} mới của lượt này`:stage.observation.assistantReplies?'Muse đã trả lời nhưng chưa thấy video/ảnh phù hợp.':'Chưa thấy phản hồi tạo nội dung.'}</p>{stage.observation.reply&&<details><summary>Phản hồi gần nhất của Muse</summary><pre>{stage.observation.reply}</pre></details>}<button className="micro-button" aria-label={`Sao chép trạng thái cảnh ${scene.id}`} onClick={()=>void copySceneError(scene)}><Copy size={13}/>Sao chép trạng thái</button><button className="micro-button" aria-label={`Tải trạng thái TXT cảnh ${scene.id}`} onClick={()=>downloadSceneError(scene)}><Download size={13}/>Tải trạng thái TXT</button></div>}
            {history.length > 0 && <details className="media-history"><summary>Kết quả đã lưu ({history.length})</summary><div className="history-grid">{history.map((entry, index) => <div className={`history-entry ${entry.id === media?.savedId ? 'selected' : ''}`} key={entry.id}>
              <button className="history-select" disabled={deletingMedia !== null} aria-label={`Xem bản ${history.length - index} cảnh ${scene.id}`} aria-pressed={entry.id === media?.savedId} title={entry.media.outputName||entry.prompt} onClick={() => selectResult(entry)}>{entry.media.kind === 'image' ? <img src={entry.media.url} alt={`Bản ${history.length - index} cảnh ${scene.id}`} loading="lazy"/> : <Film size={25}/>}<span>Bản {history.length - index}{entry.media.demo ? ' · Kiểm thử' : ''}</span></button>
              <small>{new Date(entry.createdAt).toLocaleString('vi-VN')}</small>{!entry.persisted && <small className="red">Chưa lưu trên ổ đĩa · hãy tải ngay</small>}<p title={entry.prompt}>{entry.prompt}</p>
              <div className="history-actions"><button aria-label={`Tải bản ${history.length - index} cảnh ${scene.id}`} disabled={deletingMedia!==null} onClick={() => void downloadOneResult(entry.media,scene.id,'Tải kết quả')}><Download size={12}/>Tải</button><button disabled={downloading || deletingMedia !== null} aria-label={`Xóa bản ${history.length - index} cảnh ${scene.id}`} onClick={() => void removeResult(entry)}><Trash2 size={12}/>Xóa</button></div>
            </div>)}</div></details>}
            {media?.metadata && <p className="video-metadata">Muse trả về: {media.metadata.width}×{media.metadata.height}{typeof media.metadata.duration === 'number' ? ` · ${media.metadata.duration.toFixed(1)} giây` : ''}</p>}
            {quality !== null && <p className={`quality-result ${quality ? 'mint' : 'red'}`}>{quality ? 'Kích thước đạt' : 'Chưa đạt yêu cầu'} {media?.requestedResolution?.toUpperCase()}</p>}
            {media?.referenceCompressed && <p className="source-note">Ảnh đầu vào đã nén dưới 8 MB; ảnh gốc được giữ.</p>}
            {media?.kind === 'image' && <button className="micro-button animate-image" disabled={locked} onClick={() => useImagesForVideo([scene.id])}><Video size={12}/>Dùng ảnh này tạo video</button>}
            <div className="reference-box"><div className="reference-heading"><ScanFace size={19}/><span>{settings.output === 'video' && currentSettings.videoInput === 'image' ? 'Ảnh đầu vào:' : 'Ảnh nhân vật:'}</span>{scene.reference && <button className="remove-image" aria-label={`Gỡ ảnh cảnh ${scene.id}`} disabled={locked} onClick={() => applyReference(null,scene.id)}><X size={12}/></button>}</div>
              {scene.reference ? <button className="scene-image" disabled={locked} aria-label={`Đổi ảnh cảnh ${scene.id}`} title={scene.reference.name} onClick={() => void chooseImage(scene.id)}><img src={scene.reference.url} alt={`Nhân vật cảnh ${scene.id}`}/><span>{scene.reference.id === globalImage?.id ? 'Ảnh chung · đã đồng bộ' : 'Ảnh riêng'}<small>{scene.reference.name}</small></span></button> : <button className="select-image" disabled={locked} onClick={() => void chooseImage(scene.id)}><ImagePlus size={18}/>+ Chọn ảnh nhân vật</button>}
              {globalImage && scene.reference?.id !== globalImage.id && <button className="paste-image" disabled={locked} onClick={() => applyReference(globalImage,scene.id)}><Copy size={10}/>Dùng ảnh chung</button>}
              {needsSource && <p className="source-note red">Cần ảnh đầu vào để tạo video từ ảnh.</p>}
              {!currentSettings.r2v && settings.output === 'image' && <p className="source-note">Theo prompt độc lập · không gửi ảnh nhân vật.</p>}
              {settings.output==='video'&&scene.reference&&<p className="source-note">{currentSettings.videoInput==='image'?'Dùng ảnh này làm khung đầu.':'Gửi ảnh này làm tham chiếu nhân vật.'}</p>}
              {settings.output==='video'&&scene.reference&&currentSettings.videoInput==='text'&&
                <button className="micro-button" disabled={locked||sceneBusy} onClick={()=>useReferenceAsFirstFrame(scene)}>Dùng làm khung hình đầu</button>}
            </div>
            <div className="prompt-label"><label htmlFor={`prompt-${scene.id}`}>Kịch bản Prompt:</label><button disabled={renderLocked || sceneBusy || !accountReady(scene) || settings.mode === 'demo' || !scene.prompt.trim() || !scene.enabled} onClick={() => void enhance(scene)} title="Dịch và trau chuốt prompt bằng AI">{scene.enhancing ? <LoaderCircle size={18} className="spin"/> : <WandSparkles size={19}/>}AI Enhance</button></div>
            <label className="scene-output-name">Tên tệp ảnh/video<input aria-label={`Tên tệp cảnh ${scene.id}`} value={scene.outputName||''} maxLength={160} disabled={locked} onChange={e=>changeScene(scene.id,{outputName:e.target.value},false)} placeholder="Để trống: tự đánh số khi tải"/></label>
            <textarea id={`prompt-${scene.id}`} aria-label={`Kịch bản cảnh ${scene.id}`} disabled={locked || scene.enhancing} maxLength={8000} value={scene.prompt} onChange={e => editCharacter(scene.id, { prompt: e.target.value })}
              onBlur={e=>{
                const value=e.currentTarget.value.trim();
                if(!/^#?\d{1,12}[.):\-][ \t]+/.test(value))return;
                const entries=parseScriptEntries(value);
                if(entries.length===1&&entries[0].outputName){editCharacter(scene.id,{prompt:entries[0].prompt});changeScene(scene.id,{outputName:entries[0].outputName},false);}
              }} placeholder="Nhập mô tả phân cảnh…"/>
            {!!scene.video&&settings.output==='video'&&usingBrowser&&status?.canRecoverMedia&&!scene.error&&<div className="error-actions">
              <button className="micro-button" disabled={renderLocked||sceneBusy||!accountReady(scene)||!scene.enabled||!scene.prompt.trim()} onClick={()=>recoverExisting([scene.id])}>Nhận lại video của ô này</button>
              <label className="micro-button upload-project">Thay bằng video đã tải<input type="file" hidden aria-label={`Thay video cảnh ${scene.id}`} accept=".mp4,.webm,.mov" disabled={locked||busy} onChange={e=>{const file=e.target.files?.[0];e.target.value='';if(file)void attachLocalVideo(scene,file)}}/></label>
            </div>}
            {scene.error && <div className="scene-error"><span><CircleAlert size={13}/>{errorInfo(scene.error).hint}</span><details><summary>Mã lỗi gốc</summary><pre tabIndex={0}>{scene.error}</pre></details><div className="error-actions"><button className="micro-button" aria-label={`Sao chép lỗi cảnh ${scene.id}`} onClick={()=>void copySceneError(scene)}><Copy size={13}/>Sao chép lỗi</button><button className="micro-button" aria-label={`Tải lỗi TXT cảnh ${scene.id}`} onClick={()=>downloadSceneError(scene)}><Download size={13}/>Tải lỗi TXT</button>{usingBrowser&&status?.canRecoverMedia&&<button className="micro-button" disabled={renderLocked} aria-label={`Nhận lại cảnh ${scene.id} từ Muse`} onClick={()=>recoverExisting([scene.id])}>Nhận lại từ Muse · không tạo mới</button>}{settings.output==='video'&&<label className="micro-button upload-project">Chọn video đã tải cho ô {scene.id}
              <input type="file" hidden aria-label={`Chọn video đã tải cho ô ${scene.id}`} accept=".mp4,.webm,.mov" disabled={locked||busy}
                onChange={e=>{const file=e.target.files?.[0];e.target.value='';if(file)void attachLocalVideo(scene,file)}}/>
            </label>}{usingBrowser&&status?.canRecoverMedia&&<button className="micro-button" disabled={renderLocked} aria-label={`Tạo mới cảnh ${scene.id}`} onClick={()=>void run([scene.id])}>Tạo mới cảnh này</button>}</div></div>}
          </div>
          <footer className="card-footer">{scene.status === 'running' || scene.status === 'queued' ? <button className="scene-run scene-stop" disabled={scene.stopping || cancelling} aria-label={`Dừng cảnh ${scene.id}`} onClick={() => cancelScene(scene.id)}>{scene.stopping ? <LoaderCircle className="spin" size={15}/> : <Square size={15}/>} {scene.stopping ? 'Đang dừng…' : scene.status === 'queued' ? 'Hủy cảnh chờ' : 'Dừng cảnh này'}</button> : <button className={`scene-run ${media ? 'has-result' : ''}`} disabled={renderLocked || (scriptSlots.current.has(scene.id)&&!renderJobs.current.has(scene.id)) || !accountReady(scene) || !scene.enabled || !scene.prompt.trim() || needsSource} onClick={() => preferRecovery?recoverExisting([scene.id]):void run([scene.id])}>{media || scene.status === 'error' ? <RefreshCw size={15}/> : <Play size={15}/>} {preferRecovery ? 'Nhận lại từ Muse' : media ? 'Tạo lại cảnh' : scene.status === 'error' ? 'Thử lại cảnh này' : 'Tạo cảnh này'}</button>}{media && <button className="download-one" title={`Tải cảnh ${scene.id}`} aria-label={`Tải cảnh ${scene.id}`} disabled={deletingMedia!==null} onClick={() => void downloadOneResult({...media,outputName:scene.outputName},scene.id,'Tải tệp')}><Download size={16}/></button>}</footer>
        </article>;
      })}</section>
      <footer className="workspace-footer"><span><i/>Tự lưu kịch bản trên trình duyệt <span className="footer-divider">/</span> Ảnh & video lưu trên máy trong từng ô</span><div><label className={`footer-button ${locked ? 'muted' : ''}`}><Upload size={13}/>Mở dự án<input type="file" accept=".json" hidden disabled={locked} onChange={e => { void restoreProject(e.target.files?.[0]); e.target.value = ''; }}/></label><button onClick={exportProject}><Download size={13}/>Xuất dự án JSON</button></div></footer>
    </main>
    {notice && <div className="toast" role="status"><CircleAlert size={17}/><span>{notice}</span><button aria-label="Đóng thông báo" onClick={() => setNotice('')}><X size={15}/></button></div>}

    {modal==='clear-media'&&<Modal title="Xóa toàn bộ ảnh/video đã lưu?" eyebrow="THƯ VIỆN TRÊN MÁY" close={()=>setModal(null)}><div className="modal-body"><p>Sẽ xóa {library.length} kết quả ảnh/video và lịch sử trong thư viện tool. Kịch bản, ảnh tham chiếu và tài khoản được giữ.</p><p className="muted">Các tệp đã tải ra thư mục máy tính vẫn còn. Không thể khôi phục kết quả đã xóa trong tool.</p></div><footer className="modal-footer"><button className="button" disabled={locked} onClick={()=>setModal(null)}>Hủy</button><button className="button danger" disabled={busy||locked||downloading} onClick={()=>void clearAllResults().then(()=>setModal(null)).catch(error=>setNotice(errorInfo(error).raw))}>Xác nhận xóa toàn bộ</button></footer></Modal>}
    {modal==='clear-videos'&&<Modal title="Xoá tất cả video đã tạo?" eyebrow="TOÀN BỘ THƯ VIỆN VIDEO TRONG TOOL" close={()=>{if(!clearingAll.current)setModal(null)}}><div className="modal-body"><p>Sẽ xoá {videoResultCount} kết quả video, gồm mọi bản lưu ở tất cả ô, tài khoản và lượt tạo, kể cả ô đang ẩn và kết quả trong hàng chờ TXT/SRT.</p><p>Prompt, tên tệp, ảnh đã tạo, ảnh tham chiếu và tài khoản được giữ. Các mục hàng chờ đã chạy không tự tạo lại.</p><p className="muted">Các tệp đã tải ra thư mục máy tính và lịch sử trên Muse vẫn còn. Không thể khôi phục video đã xoá trong thư viện tool.</p></div><footer className="modal-footer"><button className="button" disabled={deletingMedia!==null} onClick={()=>setModal(null)}>Hủy</button><button className="button danger" disabled={clearVideosLocked||!videoResultCount} onClick={()=>void clearAllVideoResults().then(()=>setModal(null)).catch(error=>setNotice(errorInfo(error).raw))}>Xác nhận xoá tất cả video</button></footer></Modal>}
    {modal==='api'&&<Modal title="Cổng API cho công cụ bên ngoài" eyebrow="CÙNG MÁY TÍNH" close={()=>{setModal(null);setApiShowKey(false)}}><div className="modal-body"><p>Công cụ trên cùng máy tính có thể gửi bộ prompt/TXT/SRT, đọc tiến độ, dừng và tải ảnh/video bằng HTTP. Studio phải đang mở và tài khoản Muse đã xác minh.</p>{!window.museTransport?.automationControl?<p className="muted">Mở bản desktop Muse AI Studio.exe để bật cổng điều khiển.</p>:<><label className="field-label">Cổng <input aria-label="Cổng API" type="number" min="1024" max="65535" value={apiPort} disabled={apiBusy} onChange={e=>setApiPort(e.target.value)}/></label><div className="preset-row"><button className="button primary" disabled={apiBusy} onClick={()=>void configureAutomation('configure',true)}>Bật / Áp dụng cổng</button><button className="button danger" disabled={apiBusy||!apiConfig?.listening} onClick={()=>void configureAutomation('configure',false)}>Tắt cổng API</button></div><p className={apiConfig?.listening?'mint':'muted'} role="status">{apiBusy?'Đang cập nhật…':apiConfig?.listening?'API đang mở':'API đang tắt'} · {apiConfig?.address??'http://127.0.0.1:8790'}</p><label className="field-label">Khóa truy cập <input aria-label="Khóa API" readOnly type={apiShowKey?'text':'password'} value={apiConfig?.key??''}/></label><div className="preset-row"><button className="button" disabled={!apiConfig||apiBusy} onClick={()=>setApiShowKey(value=>!value)}>{apiShowKey?'Ẩn khóa':'Hiện khóa'}</button><button className="button" disabled={!apiConfig||apiBusy} onClick={()=>void navigator.clipboard.writeText(apiConfig!.key).then(()=>setNotice('Đã sao chép khóa API.')).catch(()=>setApiErrorText('Không sao chép được. Bấm Hiện khóa để chép thủ công.'))}>Sao chép khóa</button><button className="button" disabled={apiBusy} onClick={()=>void configureAutomation('rotate')}>Đổi khóa API</button></div><div className="preset-row"><button className="button" disabled={!apiConfig||apiBusy} onClick={()=>void navigator.clipboard.writeText(`[mcp_servers.muse_studio]\nurl = "${apiConfig!.address}/mcp"\nbearer_token_env_var = "MUSE_STUDIO_KEY"\ntool_timeout_sec = 600\n`).then(()=>setNotice('Đã sao chép cấu hình MCP. Thêm vào config.toml của Codex và đặt biến MUSE_STUDIO_KEY trên máy.')).catch(()=>setApiErrorText('Không sao chép được cấu hình. Xem MCP-CODEX.md.'))}>Sao chép cấu hình Codex MCP</button></div><p className="small muted">MCP: {apiConfig?.address??'http://127.0.0.1:8790'}/mcp · Codex cùng máy có thể đọc/sửa ô, tạo/dừng và lưu kết quả. Chọn Thư mục lưu trước khi nhờ trợ lý tải bộ. Xem MCP-CODEX.md trong gói mã nguồn MIT.</p><p className="small muted">Dùng header Authorization: Bearer &lt;khóa&gt;. Khóa cho phép điều khiển Studio; giữ trong cấu hình của công cụ kết nối. Cổng chỉ lắng nghe 127.0.0.1.</p><pre className="api-example">{`GET /v1/status\nPOST /v1/batches\n{ "output": "image", "prompts": ["Một khu rừng lúc bình minh", "Ngôi làng trên núi"] }\n\nGET /v1/media\nGET /v1/media/<id>\nPOST /v1/stop`}</pre><p className="small muted">Hướng dẫn và ví dụ PowerShell/Python có trong API-AUTOMATION.md của gói đầy đủ. Dùng Idempotency-Key riêng cho mỗi bộ để tránh gửi trùng khi thử kết nối lại.</p></>}{(apiErrorText||apiConfig?.error)&&<p className="red" role="alert">{apiErrorText||apiConfig?.error}</p>}</div><footer className="modal-footer"><button className="button" onClick={()=>setModal(null)}>Đóng</button></footer></Modal>}
    {modal === 'import' && <Modal title="Nhập kịch bản thông minh" eyebrow="SCRIPT IMPORT / 40 SCENES" close={() => setModal(null)}>
      <div className="modal-body"><p className="small mint">Nhiều prompt hơn số ô: dùng Lưu tất cả vào hàng chờ hoặc Chạy theo số ô hiện có. Tool giữ đủ nội dung, không cần mở thêm ô. Có thể chọn riêng tệp hoặc prompt trong bảng hàng chờ.</p><p className="muted">TXT: mỗi dòng hoặc mỗi đoạn là một cảnh. SRT: mỗi khối phụ đề là một cảnh, tự bỏ số thứ tự và timestamp. Tối đa 500 cảnh.</p><div className="preset-row"><button className="button" disabled={importReading} onClick={() => standaloneImport(ADVENTURE.join('\n\n'))}><Film size={16}/>Điện ảnh phiêu lưu</button><button className="button" disabled={importReading} onClick={() => standaloneImport(RUNWAY.join('\n\n'))}><WandSparkles size={16}/>Thời trang Runway</button><button className="button" onClick={() => fileInput.current?.click()}><Upload size={16}/>Chọn TXT / SRT</button></div>
        <p className="small muted">Có thể chọn nhiều TXT và SRT cùng một lần. Tệp được xếp theo tên có xét số: 1, 2, 10. Mỗi tệp được đọc riêng để giữ tên và đầy đủ prompt.</p>
        {importReading&&<p role="status">Đang đọc các tệp kịch bản…</p>}
        {importSources.length>0&&<div className="import-files"><strong>{importSources.length} tệp · {parsed.length} prompt</strong><label>Tệp đang chỉnh sửa <select aria-label="Tệp TXT/SRT đang chỉnh sửa" disabled={importReading} value={importSourceIndex} onChange={e=>setImportSourceIndex(Number(e.target.value))}>{parsedSources.map((source,index)=><option key={index} value={index}>{String(index+1).padStart(2,'0')} · {source.name} · {source.entries.length} prompt</option>)}</select></label></div>}
        <textarea className="import-text" aria-label="Nội dung TXT / SRT" disabled={importReading} value={importSources[importSourceIndex]?.text??importText} onChange={e => editImport(e.target.value)} placeholder={'Dán kịch bản hoặc phụ đề vào đây…\n\n1\n00:00:00,000 --> 00:00:04,000\nMột người thám hiểm bước vào ngôi đền cổ.'}/>
        <p className="small muted">TXT dạng “001. Nội dung” tạo tệp 001.png hoặc 001.mp4. Để đặt tên riêng, dùng “Tên tệp: Bình minh | Prompt: Nội dung”. Vẫn hỗ trợ tiêu đề [1], [2] và SRT.</p>{parsed.some(entry=>entry.outputName)&&<details className="import-name-preview"><summary>Tên tệp nhận được ({parsed.filter(entry=>entry.outputName).length})</summary><ol>{parsed.slice(0,40).map((entry,index)=><li key={index}>{entry.outputName||'Tự đánh số khi tải'}</li>)}</ol></details>}<div className="import-count"><b className={!canImport&&parsed.length ? 'red' : 'mint'}>{parsed.length}/{importCapacity} cảnh</b><span>{parsed.length>MAX_SLOTS?'Có hơn 500 cảnh. Chọn ít tệp hơn trước khi nạp; tool giữ nguyên đầy đủ nội dung.':expandFileQueue?`Nạp đủ ${parsed.length} prompt sẽ mở thêm ô xếp hàng; số tài khoản và số luồng mỗi tài khoản được giữ nguyên.`:multipleAccounts?`Đã chọn ${slotCount} ô (${activeSlotIds.join(', ')}). ${parsed.length>slotCount?'Kịch bản vượt số ô đã chọn. Chọn thêm ô hoặc rút gọn; không tự bỏ cảnh.':'Chỉ các ô này nhận nội dung, các ô ẩn được giữ nguyên.'}`:parsed.length > MAX_SLOTS ? 'Có hơn 500 cảnh. Rút gọn trước khi nạp, không tự cắt bỏ nội dung.' : parsed.length < slotCount ? 'Các ô còn lại sẽ được để trống.' : `Nạp sẽ mở ${Math.max(slotCount,parsed.length)} ô.`}</span></div>
        <div className="script-preview">{parsed.slice(0, MAX_SLOTS).map((text, i) => <div key={i}><span>#{String(importIds[i]??'—').padStart(2, '0')}</span><p>{text.outputName&&<strong className="script-entry-name">{text.outputName}</strong>}{text.prompt}</p></div>)}</div><p className="small muted">Nạp kịch bản sẽ thay prompt và xóa kết quả ảnh/video đang chọn; lịch sử đã lưu được giữ. Giữ ảnh tham chiếu và tài khoản.</p>
      </div><footer className="modal-footer"><button className="button" onClick={() => setModal(null)}>Đóng</button><button className="button" disabled={importReading||scriptImportSaving||scriptQueueLoading||!parsed.length} onClick={()=>void addScriptQueue(false)}>Lưu tất cả vào hàng chờ</button><button className="button primary" disabled={importReading||scriptImportSaving||scriptQueueLoading||!parsed.length||renderLocked||renderBlocked} onClick={()=>void addScriptQueue(true)}>Chạy theo số ô hiện có</button><button className="button" disabled={!canImport || locked} onClick={() => importScenes(false)}>Nạp vào Studio</button><button className="button primary" disabled={!canImport || locked || renderBlocked} onClick={() => importScenes(true)}><Play size={15}/>Nạp & Chạy các cảnh</button></footer>
    </Modal>}

    {viewer && <Modal title={`Xem ảnh cảnh ${viewer.id}`} eyebrow="ẢNH KẾT QUẢ" wide close={() => setViewer(null)}>
      <div className={`viewer-canvas ${viewerNatural ? 'natural' : ''}`}><img src={viewer.media.url} alt={`Ảnh lớn cảnh ${viewer.id}`}/></div>
      <footer className="modal-footer"><span className="small muted">{viewer.media.metadata ? `${viewer.media.metadata.width}×${viewer.media.metadata.height}` : 'Ảnh đã tạo'}</span><button className="button" aria-pressed={viewerNatural} onClick={() => setViewerNatural(value => !value)}>{viewerNatural ? 'Vừa cửa sổ' : 'Kích thước gốc'}</button><button className="button primary" disabled={deletingMedia!==null} onClick={() => void downloadOneResult(viewer.media,viewer.id,'Tải ảnh đang xem')}><Download size={15}/>Tải ảnh đang xem</button></footer>
    </Modal>}

    {(modal==='proxy-import'||modal==='account-proxy-import')&&<Modal
      title={modal==='account-proxy-import'?'Nhập proxy cho hồ sơ đã chọn':'Nhập proxy theo thứ tự ô'}
      eyebrow="PROXY TXT" wide close={()=>{if(!proxyBusy)setModal(modal==='account-proxy-import'?'accounts':null)}}>
      <ProxyImport disabled={connectionLocked||busy} scope={modal==='account-proxy-import'?'account':'scene'}
        targets={modal==='account-proxy-import'
          ?markedProfiles.map(account=>({accountId:account.id,label:account.label||'Muse '+account.id,previous:account.proxy?.server}))
          :visibleScenes.map(scene=>{
            const accountId=accountForScene(scene,settings);
            return {accountId,proxyScene:scene.id,label:status?.accounts?.find(row=>row.id===accountId)?.label||'Muse '+accountId,
              previous:proxyFor(accountId,scene.id)?.server};
          })} apply={async rows=>{
        setProxyBusy(true);
        const forAccounts=modal==='account-proxy-import';
        try{
          const result=await accountAction('proxy-import',{rows:rows.map(({accountId,proxyScene,proxy})=>({accountId,proxyScene,proxy}))});
          setStatus(current=>current?{...current,accounts:result.accounts}:current);
          const message=`Đã gán proxy cho ${rows.length} ${forAccounts?'hồ sơ':'ô'}. Đang kiểm tra IP.`;
          setNotice(message);
          if(forAccounts)setAccountCheckMessage(message);
          setModal(forAccounts?'accounts':null);
        }finally{setProxyBusy(false)}
      }}/>
    </Modal>}
    {modal === 'accounts' && <Modal title="Quản lý tài khoản Muse" eyebrow="HỒ SƠ MUSE" wide close={() => {setModal(null);setProxyAccount(null);setProxyDraft({enabled:false,server:'',username:'',password:'',replaceCredentials:false})}}>
      <div className="modal-body">
        {proxyAccount!==null&&<section key={proxyAccount+'-'+proxyScene} ref={scrollProxyForm} className="proxy-form" aria-label={`Proxy tài khoản ${proxyAccount}`}><h3>Proxy Muse {String(proxyAccount).padStart(2,'0')} {proxyScene?'· Ô '+proxyScene:''}</h3>
        {effectiveEditingProxy?.ipError&&<p className="red">{effectiveEditingProxy.ipError}</p>}
        {proxyScene!==undefined&&!effectiveProxyScene&&effectiveEditingProxy?.enabled&&<p className="small muted">Ô này dùng proxy của hồ sơ Muse {proxyAccount}.</p>}
        <label className="proxy-ip-field">IP thoát<input readOnly aria-label="IP proxy đang chọn" value={effectiveEditingProxy?.exitIP||'Chưa kiểm tra'}/></label>
        <label className="proxy-ip-field">Quốc gia theo IP<input readOnly aria-label="Quốc gia proxy đang chọn" value={proxyCountryName(effectiveEditingProxy?.exitCountry)||'Chưa xác định'}/></label>
        <button className="micro-button" disabled={connectionLocked||!effectiveEditingProxy?.enabled} onClick={()=>void checkProxyIP(proxyAccount,effectiveProxyScene)}>Kiểm tra IP proxy đã lưu</button><p className="small muted">{proxyScene?'Chỉ áp dụng cho ô này của tài khoản đã chọn. Tắt để dùng proxy tài khoản: '+(proxyFor(proxyAccount)?.server||'chưa đặt'):'Áp dụng cho các ô chưa đặt proxy riêng. Khi lưu, Studio kiểm tra IP thoát và quốc gia theo IP.'}</p><label className="checkbox-label"><input type="checkbox" aria-label="Bật proxy" checked={proxyDraft.enabled} disabled={proxyBusy} onChange={e=>setProxyDraft({...proxyDraft,enabled:e.target.checked})}/>Bật proxy riêng</label><label className="field-label">Địa chỉ proxy<input aria-label="Địa chỉ proxy" disabled={proxyBusy||!proxyDraft.enabled} value={proxyDraft.server} onChange={e=>setProxyDraft({...proxyDraft,server:e.target.value})} autoComplete="off" spellCheck={false}
          onPaste={e=>{const value=e.clipboardData.getData('text');if(splitProxy(value))e.preventDefault()}}
          onBlur={e=>splitProxy(e.currentTarget.value)}
          placeholder="host:port:user:pass hoặc user:pass@host:port"/></label><label className="checkbox-label"><input type="checkbox" aria-label="Thay tài khoản proxy" checked={proxyDraft.replaceCredentials} disabled={proxyBusy||!proxyDraft.enabled} onChange={e=>setProxyDraft({...proxyDraft,replaceCredentials:e.target.checked})}/>Đăng nhập proxy / đổi thông tin đã lưu</label>{proxyDraft.replaceCredentials&&<><label className="field-label">Tên đăng nhập proxy<input aria-label="Tên đăng nhập proxy" autoComplete="off" value={proxyDraft.username} disabled={proxyBusy} onChange={e=>setProxyDraft({...proxyDraft,username:e.target.value})}/></label><label className="field-label">Mật khẩu proxy<input aria-label="Mật khẩu proxy" type="password" autoComplete="new-password" value={proxyDraft.password} disabled={proxyBusy} onChange={e=>setProxyDraft({...proxyDraft,password:e.target.value})}/></label></>}<p className="small muted">Bỏ “Thay tài khoản proxy” để giữ thông tin đã lưu ở cùng địa chỉ. HTTP/HTTPS hỗ trợ đăng nhập. SOCKS5 dùng không mật khẩu. Thông tin lưu được mã hóa trên máy.</p>{proxyError&&<p className="red" role="alert">{proxyError}</p>}<div className="preset-row"><button className="button primary" disabled={proxyBusy||connectionLocked} onClick={()=>void saveProxy()}>Lưu proxy</button><button className="button" disabled={proxyBusy} onClick={closeProxy}>Đóng proxy</button></div></section>}
<div className="info-note"><Users size={18}/><span>Hỗ trợ 500 hồ sơ Muse và tối đa 500 ô trong một bố cục. Mỗi tài khoản đặt 1–10 luồng. Phiên đăng nhập được lưu riêng trên máy.</span></div>
        {embeddedLogin&&<section className="account-persistence"><strong>Hồ sơ đã lưu: {status?.accounts?.filter(account=>account.persistence?.hasSession).length||0}</strong><p className="small muted">Tự lưu tất cả hồ sơ sau đăng nhập và khôi phục khi mở lại. Email nhập trong danh sách là nhãn; mỗi tài khoản cần có phiên đăng nhập hợp lệ.</p><div className="preset-row"><button className="button primary" disabled={savingAccounts} onClick={()=>void saveAccounts()}>{savingAccounts?'Đang lưu…':'Lưu tất cả tài khoản'}</button>{dataInfo?.importSupported&&<button className="button" disabled={busy||dataBusy||Boolean(status?.restoringSessions)} onClick={()=>void importOldData()}>{dataBusy?'Đang chuyển dữ liệu…':'Chuyển dữ liệu bản cũ'}</button>}<button className="micro-button" onClick={()=>void window.museTransport?.dataControl?.('open')}>Mở nơi lưu tài khoản</button></div>{dataInfo&&<p className="small muted">Nơi lưu: {dataInfo.directory}{dataInfo.stable?' · Giữ nguyên khi đổi thư mục cài tool.':''}</p>}<p className="small muted">Để chuyển từ bản cũ: đóng bản cũ, bấm Chuyển dữ liệu bản cũ, chọn thư mục có EXE cũ. Bản mới tự mở lại; dữ liệu gốc được giữ.</p></section>}
        <div className="single-account-dialog"><strong className={providerReady ? 'mint' : 'muted'}>{usingBrowser ? accountStateName(museAccount) : connection}</strong><p className="muted">Đang chọn Muse {String(selectedAccount).padStart(2,'0')}. Đăng nhập trên trang Muse trong {loginPlace}, bấm Về Studio rồi Kiểm tra phiên. Muse có thể giới hạn số tác vụ đồng thời hoặc hạn mức của tài khoản.</p>{usingBrowser && <div className="preset-row"><button className="button primary" disabled={connectionLocked} onClick={() => void connectAccount()}><Link2 size={16}/>{embeddedLogin ? 'Đăng nhập Muse trong tool' : 'Mở cửa sổ Muse'}</button><button className="button" disabled={connectionLocked} onClick={() => void connectAccount(true)}>Kiểm tra phiên Muse</button><button className="button" disabled={connectionLocked || !sessionVerified} onClick={() => void checkComposer()}>Kiểm tra ô Message</button></div>}{composerFeedback}</div>
        {status?.multiAccount&&<>
          <div className="account-import">
            <label className="field-label" htmlFor="account-list">Nhập danh sách tài khoản</label>
            <p className="small muted">Mỗi dòng một email hoặc tên hồ sơ. Dòng có dấu | chỉ lấy email ở cột đầu. Tích hồ sơ để gán tên theo số hồ sơ tăng dần. Khi tạo danh sách mới, có thể thêm số luồng sau phím Tab.</p>
            <textarea id="account-list" aria-label="Danh sách tài khoản" rows={8} disabled={connectionLocked||accountFileReading}
              value={accountList} onChange={event=>{setAccountList(event.target.value);setAccountImportStart('1');setAccountImportError('');}} onPaste={event=>void pasteAccountLabels(event)}
              placeholder={'taikhoan1@example.com\ntaikhoan2@example.com'}/>
            {showAccountRange&&<div className="preset-row account-import-range">
              <label htmlFor="account-import-start">Bắt đầu từ dòng</label>
              <input id="account-import-start" type="number" min={1} max={accountLineCount} step={1} value={accountImportStart}
                disabled={connectionLocked||accountFileReading} aria-invalid={!accountRangeValid} aria-describedby="account-import-range"
                onChange={event=>{setAccountImportStart(event.target.value);setAccountImportError('');}}/>
              <span id="account-import-range" className="small muted" aria-live="polite">{accountRangeValid
                ?`Gán dòng ${accountRangeStart}–${accountRangeEnd} trong ${accountLineCount} dòng vào ${accountRangeEnd-accountRangeStart+1} hồ sơ theo số tăng dần.`
                :`Nhập số dòng từ 1 đến ${accountLineCount}.`}</span>
            </div>}
            <div className="preset-row">
              <label className="button upload-project">Nhập TXT<input type="file" aria-label="Tệp tài khoản TXT" accept=".txt,.tsv" hidden
                disabled={connectionLocked||accountFileReading} onChange={event=>{
                  const file=event.currentTarget.files?.[0];event.currentTarget.value='';if(file)void readAccountList(file);
                }}/></label>
              <button className="button" disabled={connectionLocked||accountFileReading||!accountList.trim()||!accountRangeValid} onClick={()=>void importAccounts()}>{markedProfiles.length?'Gán tên vào hồ sơ đã chọn':'Lưu danh sách'}</button>
              <label className="checkbox-label"><input type="checkbox" checked={autoAssignAccounts} disabled={connectionLocked||accountFileReading}
                onChange={event=>setAutoAssignAccounts(event.target.checked)}/>Tự gán khi chọn tệp hoặc dán cả danh sách</label>
            </div>
            {accountImportError&&<p role="alert" className="red">{accountImportError}</p>}
          </div>
          <div className="preset-row account-list-toolbar">
            <label className="checkbox-label"><input type="checkbox" checked={allMatchesMarked}
              ref={node=>{if(node)node.indeterminate=someMatchesMarked&&!allMatchesMarked;}}
              disabled={!filteredAccounts.length||connectionLocked||accountFileReading} onChange={toggleMatchingAccounts}/>Chọn tất cả kết quả</label>
            <button className="micro-button" disabled={!markedProfiles.length||connectionLocked||accountFileReading} onClick={()=>setMarkedAccounts(new Set())}>Bỏ chọn hồ sơ</button>
            <span>{markedProfiles.length} hồ sơ đã chọn</span>
            <button className="button" disabled={!markedProfiles.length||connectionLocked} onClick={()=>void checkMarkedAccounts()}>Kiểm tra phiên đã chọn</button>
            <button className="button" disabled={!pendingLogins.length||connectionLocked} onClick={()=>void openMarkedLogins()}>{openLoginWindows?'Đăng nhập hồ sơ đã chọn':'Mở hồ sơ cần đăng nhập'}</button>
            {openLoginWindows&&<small className="muted">Tối đa {MAX_LOGIN_WINDOWS} cửa sổ đăng nhập</small>}
            {embeddedLogin&&<button className="button" disabled={!markedProfiles.length||connectionLocked}
              onClick={()=>setModal('account-proxy-import')}>Nhập proxy TXT cho hồ sơ đã chọn</button>}
          </div>
          {accountCheckMessage&&<p role="status" className="small muted">{accountCheckMessage}</p>}
          <div className="preset-row">
            <label>Tìm tài khoản <input aria-label="Tìm tài khoản" value={accountQuery} onChange={event=>{
              setAccountQuery(event.target.value);accountTable.current?.scrollTo({top:0});
            }}/></label>
            <span aria-live="polite">{filteredAccounts.length} hồ sơ{accountSearch?` / ${accountsById.size}`:''}</span>
          </div>
          <div className="account-grid" ref={accountTable} role="region" aria-label="Danh sách hồ sơ Muse" tabIndex={0}>
            <div className="account-row account-row-labels" aria-hidden="true"><span/><span>Hồ sơ</span><span>Phiên Muse</span><span>Proxy</span><span>Thao tác</span></div>
            {filteredAccounts.map(account=><article className="account-item"
              data-selected={markedAccounts.has(account.id)} key={account.id}>
              <div className="account-row">
                <input type="checkbox" aria-label={`Chọn hồ sơ Muse ${account.id}`} checked={markedAccounts.has(account.id)}
                  disabled={connectionLocked||accountFileReading} onChange={event=>markAccount(account.id,event.target.checked)}/>
                <strong className="profile-label" title={account.label}>
                  <span className="muted">#{String(account.id).padStart(2,'0')}</span> <span>{account.label}</span>
                </strong>
                <small className={quotaWarnings[account.id]?'red':hasVerifiedSession(account)?'mint':'muted'}>{accountStateName(account)}</small>
                {proxyButton(account.id)}
                <div className="account-row-actions">
                  <button className="micro-button" aria-label={`${account.state==='awaiting_code'?'Nhập mã':'Đăng nhập'} Muse ${account.id}`} disabled={connectionLocked}
                    onClick={()=>void connectAccount(false,account.id)}>{account.state==='awaiting_code'?'Nhập mã':'Đăng nhập'}</button>
                  <button className="micro-button" aria-label={`Kiểm tra Muse ${account.id}`} disabled={connectionLocked}
                    onClick={()=>void connectAccount(true,account.id)}>Kiểm tra</button>
                </div>
              </div>
              <details className="account-row-details" open={openAccountDetails.has(account.id)}
                onToggle={event=>toggleAccountDetails(account.id,event.currentTarget.open)}>
                <summary aria-label={`Chi tiết Muse ${account.id}`}>Chi tiết</summary>
                {openAccountDetails.has(account.id)&&<div className="account-detail-grid">
                  {isAccountEmail(account.label)&&<button className="micro-button" aria-label={`Sao chép email Muse ${account.id}`}
                    onClick={()=>void copyProfileEmail(account)}>Sao chép email</button>}
                  <small>{account.balance?`${account.balance.valueText} ${account.balance.unit}`:'Chưa đọc được số dư'}</small>
                  <small className={account.persistence?.hasSession?'mint':'muted'}>{account.persistence?.hasSession?
                    (account.persistence.savedAt?`Đã lưu · ${new Date(account.persistence.savedAt).toLocaleString('vi-VN')}`:'Đã lưu trên máy'):'Chưa có bản lưu phiên mã hóa'}</small>
                  <label className="proxy-ip-field">IP thoát<input readOnly aria-label={`IP proxy ${account.id}`}
                    value={account.proxy?.exitIP||(account.proxy?.ipState==='checking'?'Đang kiểm tra…':'Chưa kiểm tra')}/></label>
                  <label className="proxy-ip-field">Quốc gia theo IP<input readOnly aria-label={`Quốc gia proxy ${account.id}`}
                    value={proxyCountryName(account.proxy?.exitCountry)||'Chưa xác định'}/></label>
                  <button className="micro-button" aria-label={`Kiểm tra IP proxy ${account.id}`} disabled={connectionLocked||!account.proxy?.enabled}
                    onClick={()=>void checkProxyIP(account.id)}>Kiểm tra IP</button>
                  {account.proxy?.ipCheckedAt&&<small>{new Date(account.proxy.ipCheckedAt).toLocaleString('vi-VN')}</small>}
                  {account.proxy?.ipError&&<small className="red">{account.proxy.ipError}</small>}
                  {account.persistenceMessage&&<small className="red">{account.persistenceMessage}</small>}
                  {account.concurrencyWarning&&<small className="mint">{account.concurrencyWarning}</small>}
                </div>}
              </details>
            </article>)}
          </div>
        </>}

        <label className="field-label" htmlFor="global-modifier">Chỉ thị chất lượng toàn cục <span className="tag">GLOBAL PROMPT MODIFIER</span></label><textarea id="global-modifier" className="bulk-text" disabled={locked} maxLength={2000} value={editingSettings.modifier} onChange={e => changeSettings({ modifier: e.target.value })} placeholder="cinematic lighting, photorealistic, professional 35mm lens…"/><p className="small muted">Nối vào cuối mọi prompt tạo ảnh/video. Thay đổi chỉ thị sẽ xóa kết quả cũ để tránh dùng video không còn khớp kịch bản.</p>
      </div><footer className="modal-footer"><span className="small muted">{enabled}/{slotCount} cảnh đang bật · Tự lưu</span><button className="button primary" onClick={() => setModal(null)}><Check size={16}/>Hoàn tất</button></footer>
    </Modal>}

    {modal === 'diagnostics' && <Modal title="Chẩn đoán & kết nối API" eyebrow="CONNECTION / HEALTH / ERROR LOG" close={() => setModal(null)}>
      <div className="modal-body"><label className="field-label" htmlFor="provider-mode">Kết nối tạo video</label><select id="provider-mode" className="provider-select" disabled={locked} value={settings.mode} onChange={e => { const mode = e.target.value as Mode; changeSettings({ mode }); setDiagnostic(null); setDiagnosticConsent(false); }}><option value="muse">{usingBrowser ? embeddedLogin ? 'Muse AI · Đăng nhập trong tool' : 'Muse AI · Trình duyệt ngoài (chế độ web)' : 'Muse AI · Adapter riêng'}</option><option value="demo">Kiểm thử giao diện · Không tạo video AI</option></select>
        <div className="connection-details"><Link2 size={18}/><div><strong>{connection}</strong><p>{settings.mode === 'muse' ? usingBrowser ? 'Cầu nối trình duyệt không chính thức. Đăng nhập một phiên Muse. Chọn 1–10 ô mỗi tài khoản. Với nhiều ô, tool giữ sẵn từng trang New chat, nhập đủ prompt rồi gửi cùng lượt, không đợi video trước. Nếu không chạy được song song, tool tự chuyển tài khoản đó sang từng luồng một và giữ đủ các ô. Kết quả được ghép theo từng yêu cầu. Mô hình/thời lượng là yêu cầu bằng lời, không bảo đảm Muse cung cấp đúng mọi thiết lập.' : 'Đang dùng adapter Muse riêng trong cấu hình máy chủ. Quyền tài khoản, mô hình và ảnh tham chiếu do adapter đó xử lý.' : 'Clip màu có nhãn TEST CLIP dùng để kiểm tra phát, tải và hàng đợi. Không đọc nội dung prompt, không thay cho video AI.'}</p></div></div>
        {renderBlocked && <div className="setup-help"><h3>Kết nối tài khoản để tạo ảnh/video</h3>{usingBrowser ? <><ol><li>{embeddedLogin ? 'Bấm Đăng nhập Muse trong tool; không cần cài Chrome riêng.' : 'Chạy start.bat để dùng bản desktop đăng nhập ngay trong tool. Chế độ web dùng Chrome/Edge ngoài.'}</li><li>Mở Tài khoản Muse, đăng nhập một lần cho các ô ở chế độ một tài khoản.</li><li>Đăng nhập Muse trong {loginPlace}. Quay lại Studio và bấm Kiểm tra phiên.</li><li>Khi phiên được xác minh, tạo thử một cảnh trước khi chạy hàng loạt.</li></ol><button className="button" onClick={() => setModal('accounts')}>Mở tài khoản Muse</button></> : <p>Chưa có adapter riêng. Để đăng nhập trực tiếp bằng trình duyệt, đặt MUSE_TRANSPORT=browser trong .env rồi khởi động lại máy chủ.</p>}<p className="small muted">Phiên lưu cục bộ trong hồ sơ riêng. Không gửi mật khẩu/cookie trong chat. Chế độ kiểm thử chỉ phát clip mẫu có nhãn.</p>{statusError && <pre>{statusError}</pre>}</div>}
        <div className="diagnostic-stats"><div><span>TRẠNG THÁI</span><b>{diagnosticBusy ? 'Đang kiểm tra…' : busy ? 'Đang có tác vụ' : 'Chờ kiểm tra'}</b></div><div><span>TOKEN / CREDIT</span><b>{balanceAccount?.balance ? `${balanceAccount.balance.valueText} ${balanceAccount.balance.unit}` : 'Chưa đọc được'}</b></div><div><span>GPU</span><b>Không được API cung cấp</b></div></div>
        <label className="checkbox-label consent"><input type="checkbox" checked={diagnosticConsent} disabled={locked} onChange={e => setDiagnosticConsent(e.target.checked)}/><span>{settings.mode === 'demo' ? 'Tôi muốn chạy clip kiểm thử giao diện.' : `Tôi đồng ý gửi một yêu cầu render thử (${settings.output === 'image' ? '1 ảnh 2K' : settings.model === 'Omni 1.1 Flash' ? '4s / 360p' : '8s / 360p'}), có thể tính phí theo tài khoản AI.`}</span></label>
        <div className="preset-row"><button className="button primary" disabled={!diagnosticConsent || locked || renderBlocked} onClick={() => void diagnose()}>{diagnosticBusy ? <LoaderCircle size={17} className="spin"/> : <Activity size={17}/>}Kiểm tra render thực tế</button><button className="button" disabled={locked || statusLoading} onClick={() => void refreshStatus()}><RefreshCw size={15}/>Đọc cấu hình</button>{diagnosticBusy && <button className="button danger" onClick={cancel}><Square size={15}/>Dừng chờ</button>}</div>
        {diagnostic && <div className={`diagnostic-result ${diagnostic.error ? 'failed' : ''}`} role="status"><p>{diagnostic.message}</p>{diagnostic.error && <pre>{diagnostic.error}</pre>}</div>}
        <div className="log-heading"><h3>Nhật ký lỗi gần nhất <span>{logs.length}</span></h3><button disabled={!logs.length} onClick={() => setLogs([])}><Trash2 size={13}/>Xóa nhật ký</button></div><div className="error-log">{logs.length ? logs.map((log, i) => <details key={i}><summary><span>{log.time}</span>{log.scene}<ChevronDown size={13}/></summary><p>{log.hint}</p><pre>{log.raw}</pre></details>) : <p className="muted">Chưa có lỗi được ghi nhận trong phiên này.</p>}</div>
      </div><footer className="modal-footer"><span className="small muted">Phiên Muse lưu trong hồ sơ riêng trên máy; không lưu trong dự án JSON.</span><button className="button" onClick={() => setModal(null)}>Đóng</button></footer>
    </Modal>}
  </div>;
}

class StudioBoundary extends React.Component<{children:React.ReactNode},{failed:boolean}>{
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true}}
  componentDidCatch(){window.museTransport?.rendererState?.('error')}
  render(){return this.state.failed?<main role="alert"><h1>Chưa mở được Studio</h1><p>Giao diện gặp lỗi. Tải lại để thử lại; dữ liệu đã lưu được giữ.</p><button onClick={()=>location.reload()}>Tải lại Studio</button></main>:this.props.children}
}
createRoot(document.getElementById('root')!).render(<StudioBoundary><App/></StudioBoundary>);
