import {MAX_ACCOUNTS,MAX_SLOTS,isLaneCount} from '../limits.mjs';

export const isAccountEmail=(value:string|undefined):value is string=>
  typeof value==='string'&&value.length<=120&&/^[^@\s,|;:\x00-\x1f]+@[a-z0-9.-]+$/i.test(value);

export function accountLabelsFromText(text:string){
  return text.replace(/^\uFEFF/,'').split(/\r\n?|\n/).map((line,index)=>{
    const delimiter=line.indexOf('|');
    if(delimiter===-1)return line;
    const email=line.slice(0,delimiter).trim();
    if(!isAccountEmail(email)){
      throw new Error(`Dòng ${index+1} cần có email hợp lệ trước dấu |.`);
    }
    return email;
  }).join('\n');
}

export function parseAccountList(text:string){
  const lines=text.replace(/^\uFEFF/,'').split(/\r\n?|\n/);
  const labels:string[]=[];
  const overrides:Record<string,number>={};
  const used=new Set<string>();
  let total=0;
  for(const [index,line] of lines.entries()){
    if(!line.trim())continue;
    const [name,count,...extra]=line.split('\t');
    const label=name.trim();
    const lanes=count===undefined||!count.trim()?1:Number(count);
    if(!label||(label.includes('@')&&!/^(?:[^@\s,]+\s+)*[^@\s,]+@[a-z0-9.-]+$/i.test(label))||label.length>120||/[|;:\x00-\x1f]/.test(label)||extra.length||
      (count?.trim()&&!/^\d+$/.test(count.trim()))||!isLaneCount(lanes)){
      throw new Error(`Dòng ${index+1} cần tên hoặc email, và có thể thêm số luồng 1–10 sau phím Tab.`);
    }
    if(used.has(label.toLowerCase()))throw new Error(`Tên hoặc email bị trùng ở dòng ${index+1}.`);
    used.add(label.toLowerCase());
    labels.push(label);
    if(lanes!==1)overrides[labels.length]=lanes;
    total+=lanes;
  }
  if(!labels.length||labels.length>MAX_ACCOUNTS)throw new Error(`Nhập từ 1 đến ${MAX_ACCOUNTS} tài khoản.`);
  if(total>MAX_SLOTS)throw new Error(`Danh sách yêu cầu ${total} luồng. Giảm tổng số xuống tối đa ${MAX_SLOTS}.`);
  return {labels,overrides,total};
}
