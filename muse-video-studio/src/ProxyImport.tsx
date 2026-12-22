import {useState} from 'react';
import {planProxies,type ProxyTarget} from './proxy-import.ts';

type Target=ProxyTarget & {label:string;previous?:string};
type Plan=ReturnType<typeof planProxies>;
export function ProxyImport({targets,disabled,apply,scope='scene'}:{targets:Target[];disabled:boolean;scope?:'scene'|'account';apply:(rows:Plan['rows'])=>Promise<void>}){
  const [plan,setPlan]=useState<Plan>();
  const [error,setError]=useState('');
  const [reading,setReading]=useState(false);
  const accountScope=scope==='account';
  const [autoApply,setAutoApply]=useState(accountScope);
  const [saving,setSaving]=useState(false);
  const unit=accountScope?'hồ sơ':'ô';
  const byId=new Map(targets.map(row=>[row.proxyScene??row.accountId,row]));
  async function save(current:Plan){
    if(disabled||current.errors.length||!current.rows.length)return;
    setError('');setSaving(true);
    try{await apply(current.rows)}
    catch{setError(`Chưa lưu được toàn bộ danh sách. Kiểm tra trạng thái từng ${unit} và kho mã hóa trên máy.`)}
    finally{setSaving(false)}
  }
  async function read(file:File){
    setPlan(undefined);setError('');setReading(true);
    try{
      if(file.size>2*1024*1024)throw new Error('Chọn tệp TXT tối đa 2 MB.');
      const text=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      const next=planProxies(text,targets);
      setPlan(next);
      if(accountScope&&autoApply)await save(next);
    }catch{setError('Không đọc được tệp. Chọn TXT mã hóa UTF-8, tối đa 2 MB.')}
    finally{setReading(false)}
  }
  return <div className="modal-body proxy-import">
    <p>Mỗi dòng một proxy, theo số {accountScope?'hồ sơ đã chọn':'ô đang hiển thị'} từ nhỏ đến lớn. Bỏ qua dòng trống và dòng bắt đầu bằng # hoặc //.</p>
    <pre>host:port:user:pass{'\n'}http://user:pass@host:port{'\n'}https://host:port{'\n'}socks5://host:port</pre>
    <p className="small muted">Mặc định HTTP. SOCKS5 chỉ hỗ trợ kết nối không mật khẩu. {accountScope?'Proxy mặc định áp dụng cho hồ sơ và các ô dùng proxy của hồ sơ.':'Mỗi ô nhận cấu hình proxy riêng.'}</p>
    <div className="preset-row">
      <label className="button upload-project">Chọn tệp proxy TXT<input type="file" aria-label="Tệp proxy TXT" accept=".txt,text/plain" hidden disabled={disabled||reading||saving}
        onChange={event=>{const file=event.target.files?.[0];event.target.value='';if(file)void read(file)}}/></label>
      {accountScope&&<label className="checkbox-label"><input type="checkbox" checked={autoApply} disabled={disabled||reading||saving}
        onChange={event=>setAutoApply(event.target.checked)}/>Tự gán proxy khi chọn tệp TXT</label>}
    </div>
    {saving?<p role="status">Đang lưu proxy…</p>:reading&&<p role="status">Đang đọc tệp…</p>}
    {error&&<p role="alert" className="red">{error}</p>}
    {plan&&<>
      <h3>{plan.count} dòng · {targets.length} {unit}</h3>
      {plan.count<targets.length&&<p>Giữ nguyên {targets.length-plan.count} {unit} cuối vì thiếu proxy.</p>}
      {plan.count>targets.length&&<p>Bỏ qua {plan.count-targets.length} dòng dư cuối tệp.</p>}
      {plan.errors.length>0&&<div role="alert" className="red">Sửa tệp rồi chọn lại. Chưa áp dụng danh sách.
        {plan.errors.slice(0,8).map(message=><div key={message}>{message}</div>)}</div>}
      <div className="proxy-list"><table>
        <thead><tr><th>Dòng</th><th>{accountScope?'Hồ sơ':'Ô'}</th><th>Tài khoản</th><th>Proxy mới</th><th>Đăng nhập</th></tr></thead>
        <tbody>{plan.rows.map(row=>{
          const id=row.proxyScene??row.accountId;
          const target=byId.get(id);
          return <tr key={id}><td>{row.line}</td><td>{id}</td><td>{target?.label}</td>
            <td>{row.proxy.server}{target?.previous&&<small>Thay {target.previous}</small>}</td>
            <td>{row.proxy.username?'Có':'Không'}</td></tr>
        })}</tbody>
      </table></div>
      <p className="small muted">Khi áp dụng, Studio thay cả thông tin đăng nhập proxy ở các {unit} trên, lưu mã hóa trên máy và kiểm tra IP qua api.ipify.org.</p>
      <button className="button primary" disabled={disabled||reading||saving||!!plan.errors.length||!plan.rows.length}
        onClick={()=>void save(plan)}>Áp dụng cho {plan.rows.length} {unit}</button>
    </>}
  </div>;
}
