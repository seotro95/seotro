export type ProxyEntry={server:string;username:string;password:string};
export type ProxyTarget={accountId:number;proxyScene?:number};
const invalid=()=>new Error('Cần host:port hoặc host:port:user:pass với cổng từ 1 đến 65535.');
export function parseProxyLine(raw:string):ProxyEntry{
  let text=raw.trim().replace(/^(["'])(.*)\1$/,'$2').trim();
  if(!text||text.length>2200||/[\r\n\0]/.test(text))throw invalid();
  const protocol=text.match(/^([a-z][a-z0-9+.-]*):\/\//i);
  const scheme=protocol?.[1].toLowerCase()||'http';
  if(!['http','https','socks5'].includes(scheme))throw new Error('Chỉ hỗ trợ HTTP, HTTPS và SOCKS5.');
  text=text.slice(protocol?.[0].length||0);
  let username='',password='';
  // Match the endpoint first so that @ and : in a trailing password are preserved.
  const columns=text.match(/^(\[[\da-f:]+\]|[\w.-]+)\s*\|\s*(\d+)\s*\|\s*([^|]+)\|(.+)$/i);
  if(columns)text=columns[1]+':'+columns[2]+':'+columns[3].trim()+':'+columns[4].trim();
  const suffix=text.match(/^(\[[\da-f:]+\]|[\w.-]+):(\d+):([^:]+):(.+)$/i);
  if(suffix){
    text=suffix[1]+':'+suffix[2];username=suffix[3];password=suffix[4];
  }else if(text.includes('@')){
    const at=text.lastIndexOf('@'),auth=text.slice(0,at),colon=auth.indexOf(':');
    if(colon<1||colon===auth.length-1)throw invalid();
    try{username=decodeURIComponent(auth.slice(0,colon));password=decodeURIComponent(auth.slice(colon+1))}catch{throw invalid()}
    text=text.slice(at+1);
  }
  const endpoint=text.match(/^(\[[\da-f:]+\]|[\w.-]+):(\d{1,5})\/?$/i);
  if(!endpoint||Number(endpoint[2])<1||Number(endpoint[2])>65535||username.length>512||password.length>1024||/[\r\n\0]/.test(username+password))throw invalid();
  if(scheme==='socks5'&&username)throw new Error('SOCKS5 không hỗ trợ đăng nhập trong Chromium. Hãy dùng HTTP/HTTPS.');
  let url:URL;
  try{url=new URL(scheme+'://'+text)}catch{throw invalid()}
  if(!url.hostname||url.hostname.length>253||url.hostname.includes('..'))throw invalid();
  return {server:scheme+'://'+url.hostname+':'+Number(endpoint[2]),username,password};
}
export function planProxies(text:string,targets:ProxyTarget[]){
  const ordered=[...targets].sort((a,b)=>(a.proxyScene??a.accountId)-(b.proxyScene??b.accountId));
  const rows:Array<ProxyTarget & {line:number;proxy:ProxyEntry}>=[];
  const errors:string[]=[];
  let count=0;
  for(const [i,raw] of text.split(/\r\n?|\n/).entries()){
    const line=raw.trim();
    if(!line||line.startsWith('#')||line.startsWith('//'))continue;
    const target=ordered[count++];
    if(!target)continue;
    try{rows.push({...target,line:i+1,proxy:parseProxyLine(line)})}
    catch(error){errors.push('Dòng '+(i+1)+' · '+(error as Error).message)}
  }
  if(!count)errors.push('Tệp không có proxy.');
  return {rows,errors,count};
}
