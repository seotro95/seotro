const typedBytes=Uint8Array as typeof Uint8Array & {
  fromBase64?(text:string):Uint8Array<ArrayBuffer>;
};

export function decodeMediaBytes(base64:string):Uint8Array<ArrayBuffer>{
  if(typedBytes.fromBase64)return typedBytes.fromBase64(base64);
  const decoded=atob(base64);
  const bytes=new Uint8Array(decoded.length);
  for(let index=0;index<decoded.length;index++)bytes[index]=decoded.charCodeAt(index);
  return bytes;
}
