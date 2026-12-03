/* 由 scripts/derive-engine.mjs 从 git HEAD:frontend/public/app.js 派生，禁止手工编辑。
 * 源 SHA256: a09cc8ac240e27318ac29548682b553c884b4dcd5efec7161da70278b12a6602
 * 认证交互段（401 错误分类 / 原型登录弹窗 / 注册邮箱字段）随工作区 app.js 同步，
 * 上列 SHA 反映当前 HEAD 基准；登录弹窗 DOM 由 public/login-modal.js 独立提供。
 * 视图 DOM 与交互逻辑与原型逐字一致；Vue 层负责路由元信息、状态与 API。
 * 未登录门禁修复由本脚本 applyAuthGateFix() 在派生期幂等注入，
 * 不依赖工作区 public/app.js、不需改动 HEAD，重跑派生不会被冲掉。 */
export function bootEngine() {
'use strict';
/* ===== 知弦 · 本地字体库（12 款，离线可用，localStorage 记忆） ===== */
const ZX_FONTS=[
  {k:'wenkai', n:'霞鹜文楷', f:'zxWenKai',  tip:'温润楷体 · 默认推荐'},
  {k:'serif',  n:'思源宋体', f:'zxSerif',   tip:'端庄宋体 · 通用易读'},
  {k:'sans',   n:'思源黑体', f:'zxSans',    tip:'现代黑体 · 清爽易读'},
  {k:'mashan', n:'马善政楷书', f:'zxMaShan', tip:'毛笔楷书 · 飘逸'},
  {k:'xiaowei',n:'站酷小薇',  f:'zxXiaoWei',tip:'文艺宋体 · 雅致'},
  {k:'huangyou',n:'庆科黄油',f:'zxHuangYou',tip:'圆润标题体 · 活泼'},
  {k:'kuaile', n:'站酷快乐', f:'zxKuaiLe', tip:'手写快乐体 · 轻松'},
  {k:'longcang',n:'龙藏体',  f:'zxLongCang',tip:'行书 · 潇洒连笔'},
  {k:'zhimang',n:'志莽行书', f:'zxZhiMang', tip:'行草 · 大气奔放'},
  {k:'maocao', n:'刘建毛草', f:'zxMaoCao',  tip:'草书 · 艺术装饰'}
];
const zxFontName=k=>(ZX_FONTS.find(f=>f.k===k)||ZX_FONTS[0]).n;
function zxFontApply(k){
  const f=ZX_FONTS.find(x=>x.k===k)||ZX_FONTS[0];
  const stack="'"+f.f+"','Microsoft YaHei','PingFang SC',sans-serif";
  const r=document.documentElement.style;
  r.setProperty('--zx-calligraphy',stack);
  r.setProperty('--zx-serif',stack);
  r.setProperty('--zx-sans',stack);
  document.body.setAttribute('data-font',f.k);
  try{localStorage.setItem('zx-font',f.k)}catch{}
  const cur=document.getElementById('zxFontCur');if(cur)cur.textContent=f.n;
}
function zxFontBoot(){
  let k='wenkai';try{k=localStorage.getItem('zx-font')||'wenkai'}catch{}
  if(!ZX_FONTS.some(f=>f.k===k))k='wenkai';
  zxFontApply(k);
}
function zxFontPanelClose(){const p=document.getElementById('zx-font-panel');if(p)p.classList.remove('open')}
function zxFontPanelOpen(anchor){
  let p=document.getElementById('zx-font-panel');
  const cur=document.body.getAttribute('data-font')||'wenkai';
  const html=`<div class="zx-font-panel-head"><b>选择全站字体</b><button type="button" data-action="font:close" aria-label="关闭">×</button></div>`+
    ZX_FONTS.map(f=>`<button type="button" class="zx-font-item ${f.k===cur?'on':''}" data-action="font:pick:${f.k}"><b style="font-family:'${f.f}',sans-serif!important">${f.n}</b><small>${f.tip}</small><span class="zx-font-check">✓</span></button>`).join('')+
    `<div class="zx-font-tip">字体已下载到本地，切换后自动记忆，断网也能用。</div>`;
  if(!p){p=document.createElement('div');p.id='zx-font-panel';p.className='zx-font-panel';document.body.appendChild(p)}
  p.innerHTML=html;
  const r=anchor.getBoundingClientRect();
  const pw=268,ph=Math.min(p.offsetHeight||420,window.innerHeight*.7);
  let left=r.right-pw;if(left<8)left=8;if(left+pw>window.innerWidth-8)left=window.innerWidth-pw-8;
  let top=r.bottom+8;if(top+ph>window.innerHeight-8)top=Math.max(8,r.top-ph-8);
  p.style.left=Math.round(left)+'px';p.style.top=Math.round(top)+'px';
  requestAnimationFrame(()=>p.classList.add('open'));
}
document.addEventListener('click',e=>{
  const p=document.getElementById('zx-font-panel');
  if(!p||!p.classList.contains('open'))return;
  if(e.target.closest('.zx-font-panel')||e.target.closest('[data-action="font:open"]'))return;
  zxFontPanelClose();
});

const $=(s)=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const paths={home:'M3 10 12 3l9 7v10h-6v-6H9v6H3Z',music:'M9 18V5l12-2v13M9 18a3 3 0 1 1-3-3h3m12 1a3 3 0 1 1-3-3h3',mic:'M9 3h6v10a3 3 0 0 1-6 0ZM5 11v2a7 7 0 0 0 14 0v-2M12 20v3m-4 0h8',wave:'M3 10v4m4-8v12m5-15v18m5-14v10m4-7v4',pen:'m4 20 4-1L21 6l-3-3L5 16ZM15 6l3 3',sliders:'M4 7h16M4 17h16M8 4v6m8 4v6',studio:'M3 4h18v16H3ZM7 8v8m5-8v8m5-8v8',heart:'M12 21 3 12C-2 5 7 0 12 7 17 0 26 5 21 12Z',folder:'M3 6h7l2 2h9v12H3Z',user:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21v-2a8 8 0 0 1 16 0v2',search:'M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14Zm5-2 5 5',bell:'M5 17h14l-2-4V8a5 5 0 0 0-10 0v5Zm5 3h4',play:'m8 4 13 8-13 8Z',pause:'M8 4v16m8-16v16',next:'m4 5 12 7-12 7ZM20 5v14',prev:'m20 5-12 7 12 7ZM4 5v14',volume:'M3 9h4l5-5v16l-5-5H3Zm12 0a5 5 0 0 1 0 6m3-9a9 9 0 0 1 0 12',upload:'M12 16V3m-5 5 5-5 5 5M3 15v6h18v-6',download:'M12 3v13m-5-5 5 5 5-5M3 16v5h18v-5',plus:'M12 4v16M4 12h16',spark:'m12 2 3 7 7 3-7 3-3 7-3-7-7-3 7-3Z',list:'M4 6h16M4 12h16M4 18h16',arrow:'M3 12h17m-6-6 6 6-6 6',check:'m4 12 5 5L20 6',clock:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18Zm0 4v5l4 2',settings:'M12 3v4m0 10v4M3 12h4m10 0h4M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z',more:'M4 12h.1m7.9 0h.1m7.9 0h.1',lock:'M6 10h12v11H6Zm2 0V7a4 4 0 0 1 8 0v3',close:'M5 5l14 14M19 5 5 19',chart:'M3 3v18h18M7 15l4-5 4 3 5-7',cpu:'M6 6h12v12H6ZM9 1v5m6-5v5M9 18v5m6-5v5M1 9h5m-5 6h5m12-6h5m-5 6h5',grid:'M3 3h7v7H3Zm11 0h7v7h-7ZM3 14h7v7H3Zm11 0h7v7h-7Z'};
const I=n=>`<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[n]||paths.music}"/></svg>`;
const A=(p,t,i)=>`<a href="#${p}">${i?I(i):''}${t}</a>`, B=(t,action,i,cls='',attrs='')=>`<button class="${cls}" ${attrs} data-action="${action}">${i?I(i):''}${t}</button>`;
/* ===== 认证会话：JWT 存取 / 统一请求 / 401 兜底 ===== */
const ZX_API_BASE='/api/v1', ZX_TOKEN_KEY='zx-token', ZX_USER_KEY='zx-user';
class ZxApiError extends Error{constructor(msg,status){super(msg);this.name='ZxApiError';this.status=status}}
let zxUser=null;try{zxUser=JSON.parse(localStorage.getItem(ZX_USER_KEY)||'null')}catch{zxUser=null}
const zxToken=()=>{try{return localStorage.getItem(ZX_TOKEN_KEY)||''}catch{return ''}};
const zxSaveSession=(token,user)=>{try{localStorage.setItem(ZX_TOKEN_KEY,token);localStorage.setItem(ZX_USER_KEY,JSON.stringify(user))}catch{}zxUser=user;if(window.ZXVoiceLab)ZXVoiceLab.onSessionChange(user)};
const zxClearSession=()=>{try{localStorage.removeItem(ZX_TOKEN_KEY);localStorage.removeItem(ZX_USER_KEY)}catch{}zxUser=null;if(window.ZXVoiceLab)ZXVoiceLab.onSessionChange(null)};
// 认证类接口（登录/注册）的失败属于表单校验结果，不是「会话失效」。
// 必须让错误原文回到弹窗内的错误位，绝不能触发全局 401 兜底清会话。
const ZX_AUTH_PATHS=['/auth/login','/auth/register'];
function zxApiErrorText(res,data){
  let d=data&&(data.detail||data.message);
  if(Array.isArray(d))d=d[0]&&(d[0].msg||d[0].detail);
  if(typeof d==='string'&&d)return d;
  if(res.status===400)return '请求参数有误，请检查后重试';
  if(res.status===401)return '用户名或密码错误，请重新输入';
  if(res.status===403)return '账号已被停用，请联系管理员';
  if(res.status===404)return '请求的服务不存在，请确认后端版本';
  if(res.status===409)return '用户名已存在，请更换后重试';
  if(res.status===422)return '输入内容不符合要求，请检查后重试';
  if(res.status===429)return '登录失败次数过多，请稍后再试';
  if(res.status>=500)return '服务器暂时无法处理请求，请稍后重试';
  return '请求失败（'+res.status+'）';
}
async function zxApi(path,opt={}){
  const headers={},tk=zxToken(),method=opt.method||'GET';
  if(tk)headers.Authorization='Bearer '+tk;
  if(opt.body!==undefined)headers['Content-Type']='application/json';
  let res;
  try{res=await fetch(ZX_API_BASE+path,{method,headers,body:opt.body===undefined?undefined:JSON.stringify(opt.body)})}
  catch{throw new ZxApiError('无法连接服务器，请确认后端服务已启动并检查网络',0)}
  let data=null;try{data=await res.json()}catch{}
  // 登录/注册：任意非 2xx 都把服务端原文抛给弹窗错误位，绝不触发全局会话清理。
  if(ZX_AUTH_PATHS.indexOf(path)>=0){
    if(!res.ok)throw new ZxApiError(zxApiErrorText(res,data),res.status);
    return data;
  }
  if(res.status===401){zxClearSession();zxOnUnauthorized();throw new ZxApiError('登录已失效，请重新登录',401)}
  if(!res.ok){throw new ZxApiError(zxApiErrorText(res,data),res.status)}
  return data;
}
function zxOnUnauthorized(){
  try{const dlg=$('#dialog');if(dlg&&dlg.open)dlg.close()}catch{}
  if(window.__zxAuthModal){try{window.__zxAuthModal.close()}catch{}}
  toastTop('登录已失效，请重新登录');
  if(adminPages.includes(location.hash.slice(1))){location.hash='home'}else{render()}
}
// 认证弹窗实例（原型 1:1 组件）。createZhixianAuth 由 login-modal.js 提供；
// 组件未加载时回退到旧 #dialog 表单，保证任何入口都能登录。
let __zxAuthModal=null;
function zxAuthDialog(mode='login'){
  const isLogin=mode==='login';
  if(typeof window.createZhixianAuth==='function'){
    try{if(__zxAuthModal&&__zxAuthModal.destroy)__zxAuthModal.destroy()}catch{}
    __zxAuthModal=window.createZhixianAuth({
      onLogin:async({username,password})=>{
        const d=await zxApi('/auth/login',{method:'POST',body:{username,password}});
        zxSaveSession(d.token,d.user);
        toast('欢迎回来，'+(d.user.display_name||d.user.username));
        if(!zxConsumePendingRoute())render();
      },
      onRegister:async({username,password,email})=>{
        const body={username,password};if(email)body.email=email;
        const d=await zxApi('/auth/register',{method:'POST',body});
        zxSaveSession(d.token,d.user);
        toast('注册成功，已自动登录');
        if(!zxConsumePendingRoute())render();
      }
    });
    window.__zxAuthModal=__zxAuthModal;
    __zxAuthModal.open(isLogin?'login':'register');
    return;
  }
  // 回退：组件脚本未就绪
  dialog(isLogin?'登录知弦':'注册知弦',`<form id="zxAuthForm" data-mode="${mode}">
  <div class="field"><label>用户名</label><input name="username" required minlength="2" maxlength="64" autocomplete="username" placeholder="2–64 个字符"></div>
  ${isLogin?'':`<div class="field"><label>邮箱（可选）</label><input name="email" type="email" autocomplete="email" placeholder="用于找回账号"></div>`}
  <div class="field"><label>密码</label><input name="password" type="password" required minlength="6" autocomplete="${isLogin?'current-password':'new-password'}" placeholder="至少 6 位"></div>
  ${isLogin?'':`<div class="field"><label>确认密码</label><input name="password2" type="password" required minlength="6" autocomplete="new-password" placeholder="再输入一次"></div>`}
  <div class="notice" id="zxAuthErr" hidden></div>
  <div class="row between" style="margin-top:1.1em">
    <button type="button" class="ghost" data-action="auth-switch" data-mode="${isLogin?'register':'login'}">${isLogin?'没有账号？去注册':'已有账号？去登录'}</button>
    <button type="submit" class="primary">${isLogin?'登录':'注册并登录'}</button>
  </div></form>`);
  setTimeout(()=>{const f=$('#zxAuthForm');if(f){const u=f.querySelector('input[name=username]');if(u)u.focus()}},60);
}
function zxAuthFail(msg){const el=$('#zxAuthErr');if(!el)return;el.hidden=!msg;el.textContent=msg||''}
async function zxSubmitAuth(form){
  const mode=form.dataset.mode||'login', fd=new FormData(form);
  const username=String(fd.get('username')||'').trim(), password=String(fd.get('password')||'');
  if(username.length<2)return zxAuthFail('用户名至少 2 个字符');
  if(username.length>64)return zxAuthFail('用户名不能超过 64 个字符');
  if(password.length<6)return zxAuthFail('密码至少 6 位');
  if(mode==='register'&&password!==String(fd.get('password2')||''))return zxAuthFail('两次输入的密码不一致');
  zxAuthFail('');
  const btn=form.querySelector('[type=submit]'), label=mode==='login'?'登录':'注册并登录';
  if(btn){btn.disabled=true;btn.textContent=mode==='login'?'登录中…':'注册中…'}
  try{
    const body=mode==='login'?{username,password}:{username,password,email:String(fd.get('email')||'').trim()||null};
    const d=await zxApi(mode==='login'?'/auth/login':'/auth/register',{method:'POST',body});
    zxSaveSession(d.token,d.user);
    const dlg=$('#dialog');if(dlg&&dlg.open)dlg.close();
    toast(mode==='login'?`欢迎回来，${d.user.display_name||d.user.username}`:'注册成功，已自动登录');
    render();
  }catch(ex){
    zxAuthFail(ex&&ex.message?ex.message:'操作失败，请稍后重试');
  }finally{
    if(btn){btn.disabled=false;btn.textContent=label}
  }
}
function zxLogout(){if(window.ZXVoiceLab)ZXVoiceLab.dispose();zxClearSession();toast('已退出登录');if(location.hash.slice(1)!=='home'){location.hash='home'}else{render()}}
async function zxBootstrapAuth(){
  if(!zxToken())return;
  try{
    const d=await zxApi('/auth/me');
    zxUser=d.user;try{localStorage.setItem(ZX_USER_KEY,JSON.stringify(zxUser))}catch{}
    render();
  }catch(ex){if(!ex||ex.status!==401)console.warn('[auth] 会话恢复失败：',ex&&ex.message)}
}
/* ===== 权限矩阵：public 公开浏览 / user 需登录 / admin 需管理员 ===== */
const ZX_PAGE_LEVEL={};
['voice','test','report','recommend','create','create-chat','plan','lyrics','compose','arrange','sing','studio','projects','favorites','albums','history','playlist','profile'].forEach(p=>ZX_PAGE_LEVEL[p]='user');
['admin','users','models','agents','tasks','gpu','rights','billing','sys'].forEach(p=>ZX_PAGE_LEVEL[p]='admin');
/* 个人数据类页面：未登录时连入口都不出现 */
const ZX_PERSONAL_PAGES=new Set(['favorites','albums','history','projects','playlist','profile']);
const zxLevel=p=>ZX_PAGE_LEVEL[p]||'public';
const zxCanSee=p=>{const l=zxLevel(p);return l==='public'||(l==='user'&&!!zxUser)||(l==='admin'&&!!zxUser&&zxUser.role==='admin')};
/* 这些动作未登录一律拦截（页面可能公开，但操作必须登录） */
const ZX_ACTION_NEEDS_LOGIN=new Set(['like','new-playlist','playlist-save','save-project','save-lyrics','export-project','upload','record','stop-record','chat','reset-chat','choose-voice','test-tone','test-next','insert-section','clip','solo','range-hit','range-reset','range-submit','voice-upload','voice-pick','voice-del','voice-del-ok','reco-topic']);
function zxGuardNeedLogin(tip){
  if(zxUser)return false;
  toast(tip||'登录后才能使用该功能');
  zxAuthDialog('login');
  return true;
}
/* 路由门禁：需登录页面「先登录后跳转」，避免 URL 先变成目标页再弹登录框。
   zxGateRoute 在导航发起处拦截：未登录时记住目标、弹登录框、阻止 URL 改变；
   登录成功后 zxConsumePendingRoute() 再把 URL 指向目标页。 */
let zxPendingRoute='';
function zxGateRoute(rawUrl){
  if(zxUser)return false;
  const target=String(rawUrl||'').replace(/^#/,'').split('?')[0];
  if(zxLevel(target)==='public')return false;
  zxPendingRoute=target;
  zxAuthDialog('login');
  return true;
}
function zxConsumePendingRoute(){
  const target=zxPendingRoute;zxPendingRoute='';
  if(target){location.hash=target;render();scrollTo(0,0);return true}
  return false;
}
/* ===== 声音实验室（阶段三）：真实上传 / 音域测试 / 画像 / 推荐 ===== */
const ZX_PROFILE_KEY='zx-active-profile';
const ZX_TEST_NOTES=[[48,'C3'],[50,'D3'],[52,'E3'],[53,'F3'],[55,'G3'],[57,'A3'],[59,'B3'],[60,'C4'],[62,'D4'],[64,'E4'],[65,'F4'],[67,'G4']];
let zxProfiles=[],zxVoiceBusy='',zxVoiceErr='',zxVoiceProgress=0,zxVoicesLoaded=false;
let zxRangeHits=[],zxRecoData=null,zxRecoProfile='',zxRecoTopic='思乡';
const ZX_NOTE_NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B'];
function zxNoteName(m){const i=Math.round(Number(m)||0);return ZX_NOTE_NAMES[((i%12)+12)%12]+(Math.floor(i/12)-1)}
function zxActiveVoice(){
  let id='';try{id=localStorage.getItem(ZX_PROFILE_KEY)||''}catch{}
  return zxProfiles.find(p=>p.id===id)||zxProfiles[0]||null;
}
function zxSetActiveVoice(id){try{localStorage.setItem(ZX_PROFILE_KEY,id)}catch{}zxRecoData=null;zxRecoProfile=''}
function zxVoiceBusyBlock(){
  if(zxVoiceBusy)return `<div class="notice">${esc(zxVoiceBusy)}${zxVoiceProgress>0?` · ${zxVoiceProgress}%`:''}</div>`+(zxVoiceProgress>0?`<progress id="zxVoiceProg" max="100" value="${zxVoiceProgress}" style="width:100%"></progress>`:'');
  if(zxVoiceErr)return `<div class="notice">${esc(zxVoiceErr)}</div>`;
  return '';
}
function zxVoiceRow(p,active){
  const span=Math.round((Number(p.max_midi)-Number(p.min_midi))*10)/10;
  const act=active?'<b>当前使用</b>':`<button type="button" data-action="voice-pick:${p.id}">设为当前</button>`;
  return `<div class="row between"><span>${esc(p.name||'未命名')} · ${esc(p.voice_type||'待分析')} · ${zxNoteName(p.min_midi)} – ${zxNoteName(p.max_midi)}（${span} 半音）</span><span>${act} <button type="button" data-action="voice-del:${p.id}">删除</button></span></div>`;
}
async function zxDeleteVoice(id){
  const p=zxProfiles.find(x=>x.id===id);
  dialog('删除声音画像',`<p>将删除「${esc(p?p.name:'该画像')}」及其样本记录，删除后无法恢复。</p><p><small>已生成的作品不受影响。</small></p><br>${B('确认删除','voice-del-ok:'+id,'x','primary')} ${B('取消','close','x')}`);
}
async function zxDeleteVoiceConfirmed(id){
  try{
    await zxApi('/voice/profiles/'+encodeURIComponent(id),{method:'DELETE'});
    zxProfiles=zxProfiles.filter(x=>x.id!==id);
    let cur='';try{cur=localStorage.getItem(ZX_PROFILE_KEY)||''}catch{}
    if(cur===id||!zxProfiles.find(x=>x.id===cur)){
      if(zxProfiles[0])zxSetActiveVoice(zxProfiles[0].id);
      else{try{localStorage.removeItem(ZX_PROFILE_KEY)}catch{}}
    }
    zxRecoData=null;zxRecoProfile='';
    try{const dlg=$('#dialog');if(dlg&&dlg.open)dlg.close()}catch{}
    toast('声音画像已删除');
    if(voiceRoutes.includes(page))render();
  }catch(e){toast(e.message||'删除失败')}
}
function zxFileDuration(file){
  return new Promise((res,rej)=>{
    const u=URL.createObjectURL(file),a=new Audio();
    a.preload='metadata';
    a.onloadedmetadata=()=>{const d=a.duration;URL.revokeObjectURL(u);res(isFinite(d)?d:0)};
    a.onerror=()=>{URL.revokeObjectURL(u);rej(new Error('浏览器无法解码该音频'))};
    a.src=u;
  });
}
function zxUploadXhr(path,file,name,onProgress){
  return new Promise((resolve,reject)=>{
    const fd=new FormData();
    fd.append('audio',file,file.name||'voice.wav');
    fd.append('name',name||'我的声色');
    const xhr=new XMLHttpRequest();
    xhr.open('POST',ZX_API_BASE+path,true);
    const tk=zxToken();if(tk)xhr.setRequestHeader('Authorization','Bearer '+tk);
    xhr.upload.onprogress=e=>{if(e.lengthComputable&&onProgress)onProgress(Math.round(e.loaded/e.total*100))};
    xhr.onerror=()=>reject(new ZxApiError('网络异常，请确认后端服务已启动',0));
    xhr.onload=()=>{
      let d=null;try{d=JSON.parse(xhr.responseText)}catch{}
      if(xhr.status===401){zxClearSession();zxOnUnauthorized();reject(new ZxApiError('登录已失效，请重新登录',401));return}
      if(xhr.status>=200&&xhr.status<300){resolve(d||{});return}
      let msg=d&&(d.detail||d.message);
      if(Array.isArray(msg))msg=msg[0]&&(msg[0].msg||msg[0].detail);
      reject(new ZxApiError((typeof msg==='string'&&msg)||('上传失败（'+xhr.status+'）'),xhr.status));
    };
    xhr.send(fd);
  });
}
async function zxLoadVoices(force){
  if(!zxUser)return;
  if(zxVoicesLoaded&&!force)return;
  if(zxProfiles.length&&!force)return;
  if(zxVoiceBusy)return;
  zxVoiceBusy='正在读取声音画像…';
  if(voiceRoutes.includes(page))render();
  try{
    const d=await zxApi('/voice/profiles');
    zxProfiles=Array.isArray(d&&d.profiles)?d.profiles:[];
    zxVoiceBusy='';zxVoiceErr='';
  }catch(e){zxVoiceBusy='';zxVoiceErr=e.message||'读取声音画像失败'}
  zxVoicesLoaded=true;
  if(voiceRoutes.includes(page))render();
}
async function zxUploadVoice(file){
  if(!file)return;
  zxVoiceErr='';zxVoiceProgress=0;
  const nm=String(file.name||'');
  if(!/\.wav$/i.test(nm)){zxVoiceErr='目前仅支持 WAV 格式。请先将音频转成 .wav（或直接用网页录音，系统会自动转换）';render();return}
  if(file.size>20*1024*1024){zxVoiceErr='文件超过 20MB 上限，请截取 30–60 秒片段后重试';render();return}
  let dur=0;
  try{dur=await zxFileDuration(file)}catch{zxVoiceErr='浏览器无法解码该 WAV，请确认文件未损坏';render();return}
  if(dur&&dur<1){zxVoiceErr='音频太短（'+dur.toFixed(1)+' 秒），请上传至少 3 秒的清唱';render();return}
  zxVoiceProgress=1;zxVoiceBusy='正在上传并分析声音…';render();
  try{
    const d=await zxUploadXhr('/voice/upload',file,nm.replace(/\.[^.]+$/,'')||'我的声色',p=>{
      zxVoiceProgress=p;
      const el=$('#zxVoiceProg');if(el){el.value=p}
      else if(p<100){render()}
    });
    const p=d&&d.profile;
    if(!p)throw new ZxApiError('后端未返回声音画像',500);
    zxProfiles=[p,...zxProfiles.filter(x=>x.id!==p.id)];
    zxSetActiveVoice(p.id);
    zxVoicesLoaded=true;
    zxVoiceBusy='';zxVoiceProgress=0;zxVoiceErr='';
    toast('声音画像已建立：'+(p.voice_type||'分析完成'));
    location.hash='report';render();
  }catch(e){
    zxVoiceBusy='';zxVoiceProgress=0;zxVoiceErr=e.message||'上传失败';
    render();
  }
}
async function zxToWav(blob){
  const Ctx=window.AudioContext||window.webkitAudioContext;
  if(!Ctx)throw new Error('浏览器不支持音频转码');
  const ctx=new Ctx();
  let buf;
  try{buf=await ctx.decodeAudioData(await blob.arrayBuffer())}finally{try{ctx.close()}catch{}}
  const len=buf.length,sr=buf.sampleRate,ch=buf.numberOfChannels;
  let mix=new Float32Array(len);
  if(ch===1){mix.set(buf.getChannelData(0))}
  else{const a=buf.getChannelData(0),b=buf.getChannelData(1);for(let i=0;i<len;i++)mix[i]=(a[i]+b[i])/2}
  const view=new DataView(new ArrayBuffer(44+len*2));
  const wr=(o,s)=>{for(let i=0;i<s.length;i++)view.setUint8(o+i,s.charCodeAt(i))};
  wr(0,'RIFF');view.setUint32(4,36+len*2,true);wr(8,'WAVE');wr(12,'fmt ');
  view.setUint32(16,16,true);view.setUint16(20,1,true);view.setUint16(22,1,true);
  view.setUint32(24,sr,true);view.setUint32(28,sr*2,true);view.setUint16(32,2,true);view.setUint16(34,16,true);
  wr(36,'data');view.setUint32(40,len*2,true);
  let o=44;
  for(let i=0;i<len;i++){const s=Math.max(-1,Math.min(1,mix[i]));view.setInt16(o,s<0?s*0x8000:s*0x7fff,true);o+=2}
  return new Blob([view.buffer],{type:'audio/wav'});
}
async function zxSubmitRange(){
  if(zxRangeHits.length<2){zxVoiceErr='至少记录 2 个能稳定演唱的音高，再提交';render();return}
  zxVoiceErr='';zxVoiceBusy='正在生成声音画像…';render();
  try{
    const d=await zxApi('/voice/range-test',{method:'POST',body:{name:'音域测试',hits:zxRangeHits.slice(),brightness:0.5}});
    const p=d&&d.profile;
    if(!p)throw new ZxApiError('后端未返回声音画像',500);
    zxProfiles=[p,...zxProfiles.filter(x=>x.id!==p.id)];
    zxSetActiveVoice(p.id);
    zxVoicesLoaded=true;
    zxVoiceBusy='';
    toast('音域测试已保存：'+p.voice_type+'（'+zxNoteName(p.min_midi)+'–'+zxNoteName(p.max_midi)+'）');
    location.hash='report';render();
  }catch(e){zxVoiceBusy='';zxVoiceErr=e.message||'提交失败';render()}
}
async function zxLoadReco(){
  const p=zxActiveVoice();
  if(!p||zxVoiceBusy)return;
  zxRecoProfile=p.id;zxVoiceBusy='正在按你的音域计算推荐…';render();
  try{
    const q='/voice/profiles/'+encodeURIComponent(p.id)+'/recommend?topic='+encodeURIComponent(zxRecoTopic||'思乡');
    zxRecoData=await zxApi(q);zxVoiceBusy='';zxVoiceErr='';
  }catch(e){zxVoiceBusy='';zxVoiceErr=e.message||'推荐计算失败';zxRecoData=null}
  if(page==='recommend')render();
}
function zxVoicePickFile(){
  let f=$('#zxVoiceFile');
  if(!f){
    f=document.createElement('input');f.type='file';f.id='zxVoiceFile';f.accept='.wav,audio/wav,audio/x-wav';
    f.hidden=true;document.body.append(f);
    f.addEventListener('change',()=>{const file=f.files&&f.files[0];f.value='';if(file)zxUploadVoice(file)});
  }
  f.click();
}
const ZX_ALIAS={'community':'discover','voice-lab':'voice','ziqi':'create','works':'projects','my-music':'library','account':'profile'};
const names={home:'首页',voice:'声音实验室',test:'音域测试',report:'声音分析报告',recommend:'寻音 · 歌曲推荐',create:'子期 · AI 创作',plan:'创作方案',lyrics:'AI 作词',compose:'AI 作曲',arrange:'智能编曲',sing:'AI 演唱',studio:'音乐工作站',projects:'我的作品',discover:'作品广场',library:'音乐库',playlist:'我的歌单',player:'音乐播放',search:'搜索结果',member:'会员中心',profile:'个人中心',admin:'运营总览',users:'用户管理',models:'模型管理',agents:'智能体管理',tasks:'任务监控',gpu:'GPU 资源',rights:'授权管理',billing:'财务与成本',sys:'系统设置'};
const albumOf=s=>[0,2,1,4,5,3][((s%6)+6)%6];
const tracks=['山河远歌','故乡月','江上听风','战鼓长歌','村口的老树','星河来信'], genres=['国风 · 史诗','民谣 · 思乡','新中式 · 抒情','史诗 · 激昂','民谣 · 温暖','流行 · 治愈'], lengths=['04:32','04:08','03:56','04:41','03:40','03:59'];
let page='home',song=0,playing=false,playerOpen=false,position=0,liked=new Set(),audioCtx,osc,localAudio,recording,recChunks=[],selectedClip='', testIndex=0, search='', chatMessages=[],lyrics='[主歌 A]\n路过岁月长长的站台\n又想起那棵老槐树\n村口的老路还在不在\n是否依旧等我回来\n\n[副歌]\n家乡的风，吹在心上\n我多想再听父母的叮咛\n一盏灯火，照亮归途\n山水依旧，等我回家。';
const state={theme:'思乡',style:'国风民谣',story:'我想写一首思乡的歌，讲述一个年轻人离开家乡多年，想念父母，也怀念小时候村口的老树。歌曲温暖、有希望。',key:'G 大调',bpm:76,mode:'智能创作',voice:'AI 歌手'};
/* 卡片点进播放页时携带的真实曲目标识：{t:标题, art:封面素材名, len:时长}
   播放页优先读它，避免「卡片标题/封面」与 tracks 索引错位 */
let np=null;
const curLen=()=>(np&&np.len)?np.len:lengths[song];
const songAttr=(title,art,len)=>`data-title="${title}" data-art="${art}" data-len="${len}"`;
const wave=(n=100,seed=1)=>`<svg class="wave" viewBox="0 0 600 80" preserveAspectRatio="none" aria-label="示意波形">${Array.from({length:n},(_,i)=>{let h=5+Math.abs(Math.sin(i*.38+seed)*Math.cos(i*.19+seed)*65);return `<rect x="${i*600/n}" y="${40-h/2}" width="${Math.max(1,600/n-2)}" height="${h}" rx="1"/>`}).join('')}</svg>`;
const keys=()=>`<div class="keyboard">${Array.from({length:28},(_,i)=>`<div class="whitekey ${i>=5&&i<=19?'hit':''}" data-action="note:${i}">${i%7===0?'C'+(2+Math.floor(i/7)):''}${[0,1,3,4,5].includes(i%7)?'<span class="blackkey"></span>':''}</div>`).join('')}</div>`;
const banner=(t,sub)=>`<section class="banner"><h1>${t}</h1><p>${sub}</p></section>`;
const panel=(title,body)=>`<section class="panel"><h2>${title}</h2>${body}</section>`;
const notice=t=>`<div class="notice">${t}</div>`;
const chips=(items,selected,group)=>`<div class="tabs" data-group="${group}">${items.map(t=>`<button class="${t===selected?'selected':''}" data-action="chip:${group}:${t}">${t}</button>`).join('')}</div>`;
const zselect=(label,name,vals,cls='')=>{const cur=vals.includes(state[name])?state[name]:vals[0];return `<div class="field"><label>${label}</label><div class="z-select ${cls}" data-zselect data-name="${name}"><button type="button" class="z-select-btn" aria-haspopup="listbox" aria-expanded="false"><span>${esc(cur)}</span><i class="z-select-caret"></i></button><div class="z-select-menu" role="listbox">${vals.map(v=>`<button type="button" class="z-select-opt" role="option" data-val="${esc(v)}" aria-selected="${v===cur}">${esc(v)}</button>`).join('')}</div></div></div>`};
const field=(label,name,vals)=>Array.isArray(vals)?zselect(label,name,vals):`<div class="field"><label>${label}</label><input data-state="${name}" value="${esc(state[name]||vals||'')}"></div>`;
const songCards=(count=6)=>`<div class="songs">${tracks.slice(0,count).map((t,i)=>`<article class="music-card"><div class="art"><img src="assets/cover${i}.webp" alt="${t}封面"><button data-action="song:${i}" aria-label="选择${t}">${I('play')}</button></div><div class="info"><strong>${t}</strong><div class="row between"><small>${genres[i]}</small><small>${lengths[i]}</small></div></div></article>`).join('')}</div>`;
const songTable=(ids=tracks.map((_,i)=>i))=>`<table class="song-table"><thead><tr><th>歌曲</th><th>风格</th><th>创作者</th><th>时长</th><th>操作</th></tr></thead><tbody>${ids.map(i=>`<tr><td><div class="song-title"><img src="assets/cover${i}.webp" alt=""><a href="#player" data-action="song:${i}"><strong>${tracks[i]}</strong></a></div></td><td>${genres[i]}</td><td>知弦 · 示例</td><td>${lengths[i]}</td><td>${B('','song:'+i,'play','ghost')}${B(liked.has(i)?'♥':'','like:'+i,liked.has(i)?'':'heart','ghost')}${B('','export','download','ghost')}</td></tr>`).join('')}</tbody></table>`;
const header=()=>`<header class="header"><a class="brand" href="#home"><img src="assets/logo-ink.png?v=20261210" alt="知弦 ZHIXIAN"></a><nav>${[['home','首页'],['create','AI 创作'],['voice','声音测评'],['discover','作品广场'],['studio','创作工具'],['member','会员方案']].map(([p,t])=>`<a href="#${p}" class="${page===p?'active':''}">${t}</a>`).join('')}</nav><div class="actions">${B('','search-dialog','search','ghost')}${B('','notifications','bell','ghost')}${zxUser?B((zxUser.display_name||zxUser.username),'profile-go','user','pill')+B('退出','logout','user','ghost'):B('登录 / 注册','login','user','pill')}</div></header>`;
const navGroups=[['音乐创作',[['home','home'],['voice','mic'],['test','wave'],['report','chart'],['recommend','music'],['create','spark'],['plan','list'],['lyrics','pen'],['compose','music'],['arrange','sliders'],['sing','mic'],['studio','studio']]],['我的音乐',[['projects','folder'],['discover','grid'],['library','music'],['playlist','heart'],['player','play'],['profile','user'],['member','spark']]]];
const adminGroups=[['运营管理',[['admin','chart'],['users','user'],['models','cpu'],['agents','spark'],['tasks','list'],['gpu','cpu'],['rights','lock'],['billing','chart'],['sys','settings']]]];
const sidebar=(admin=false)=>`<aside class="sidebar">${admin?A('home','返回客户端','home'):B('新建创作','go:create','plus','primary new')}${(admin?adminGroups:navGroups).map(([g,items])=>`<div class="group">${g}</div>${items.map(([p,i])=>`<a href="#${p}" class="${page===p?'active':''}">${I(i)}${names[p]}</a>`).join('')}`).join('')}</aside>`;
const playerbar=()=>`<div class="playerbar"><a href="#player"><img src="assets/cover${song}.webp" alt=""></a><div class="title"><a href="#player"><strong>${tracks[song]}</strong></a><div><small style="color:#c1dce3">本地试听 / 示意</small></div></div>${B('','like:'+song,'heart','extra')}${B('','prev','prev')}${B('','toggle',playing?'pause':'play','round')}${B('','next','next')}<span id="time">${fmt(position)}</span><input class="seek" id="seek" type="range" min="0" max="272" value="${position}" aria-label="播放进度">${wave(40,3)}<span>${lengths[song]}</span>${I('volume')}<input id="volume" type="range" min="0" max="100" value="60" aria-label="音量">${B('','go:playlist','list','extra')}</div>`;
const fmt=s=>`${String(Math.floor(s/60)).padStart(2,'0')}:${String(Math.floor(s%60)).padStart(2,'0')}`;
function home(){return `<main class="home"><section class="hero"><div class="hero-copy"><img class="hero-logo" src="assets/logo.png?v=20261210" alt="知弦"><h1>闻弦知意，为你成歌。</h1><p>从你的声音出发，融合 AI 与音乐创作，<br>为你谱写独一无二的原创歌曲。</p><div class="hero-buttons">${B('开始创作　→','go:create','music','primary')}${B('观看介绍','intro','play')}</div></div></section><section class="features">${[['voice','mic','探索你的音域与音色'],['lyrics','pen','从灵感到动人歌词'],['compose','music','生成专属旋律与和弦'],['arrange','sliders','多风格专业配器'],['sing','mic','用你的声音或 AI 歌声演绎'],['studio','studio','从创作到成品一体化']].map(([p,i,d])=>`<a class="feature" href="#${p}">${I(i)}<h3>${p==='voice'?'声音测评':names[p]}</h3><p>${d}</p></a>`).join('')}</section><section class="steps"><h2 class="section-title">三步，创作一首属于你的歌</h2><div class="step-grid">${[['mic','认识你的声音','上传演唱或进行音域测试','智能分析你的音色与风格'],['pen','描述你的故事','选择题材或输入灵感线索','如爱情、山水、思乡、战争等'],['music','生成完整歌曲','AI 为你完成作词、作曲、编曲、演唱','并支持在线修改与精细调整']].map(([i,t,a,b],j)=>`<div><div class="step-icon">${I(i)}</div><h3>${j+1}　${t}</h3><p>${a}<br>${b}</p></div>`).join('')}</div></section><div class="footer">知弦 ZHIXIAN · 闻弦知意，为你成歌　 ·　${A('admin','运营管理后台')}</div></main>`}
function voice(){
  const p=zxActiveVoice();
  if(zxUser&&!zxVoicesLoaded&&!zxVoiceBusy)setTimeout(()=>zxLoadVoices(),0);
  const opts=[
    ['test','wave','在线音域测试','跟随钢琴参考音，逐步探索你的舒适音区。','开始测试','go:test'],
    ['voice-upload','upload','上传声音样本','使用已有清唱或演唱录音，建立个人声音档案。','选择音频','voice-upload'],
    ['record','mic','实时录音','直接在浏览器内录制一段自然、舒适的清唱。','开始录音','record'],
  ];
  const list=p?`<div class="stack">${zxProfiles.map(x=>zxVoiceRow(x,x.id===p.id)).join('')}</div>`:
    `<div class="upload" id="drop">${I('upload')}<h3>拖拽 WAV 音频到这里，或选择文件</h3><small>仅支持 WAV · 单文件不超过 20MB · 建议 10–20 秒清唱</small><br>${B('选择音频','voice-upload','plus')}<div id="audioPreview"></div></div>`;
  return `<section class="zx-voice-intro"><div class="zx-voice-copy"><span class="zx-kicker">听音阁 · VOICE LAB</span><h1>声音测评</h1><p>听见你的声音，找到属于你的旋律。</p><small>从音域、音色到演唱能力，为每一次音乐创作建立专属声音档案。</small></div><div class="zx-voice-orbit">${I('mic')}<div>${v2wave(64,4)}</div></div></section><div class="zx-voice-options">${opts.map(([a,i,t,d,b,act],n)=>`<section class="panel zx-voice-option"><span class="zx-voice-index">0${n+1}</span><div class="zx-voice-icon">${I(i)}</div><h2>${t}</h2><p>${d}</p>${B(b,act,i,'primary')}</section>`).join('')}</div>${zxVoiceBusyBlock()}<div class="zx-voice-bottom"><section class="panel zx-sample"><div class="row between"><h2>我的声音画像</h2><small>${zxProfiles.length?'共 '+zxProfiles.length+' 份':'尚未建立'}</small></div>${list}</section><section class="panel zx-voice-next"><div class="zx-voice-icon">${I('wave')}</div><h2>你的声音，值得被听懂</h2><p>完成测评后，查看音域、音准与演唱方向，寻找更适合你的歌曲。</p>${B('查看声音报告','go:report','arrow','primary')}${B('探索推荐歌曲','go:recommend','music')}<small>声音画像只用于创作适配，不会用于模型训练或声音克隆。</small></section></div>`;
}
function test(){
  const n=ZX_TEST_NOTES[Math.min(testIndex,ZX_TEST_NOTES.length-1)];
  const hit=zxRangeHits.includes(n[0]);
  const used=zxRangeHits.slice().sort((a,b)=>a-b).map(zxNoteName).join(' · ');
  return banner('引导式音域测试','先热身，再跟随钢琴音阶轻声演唱；不需要勉强达到极限音高。')+`<div class="grid2">${panel('音阶跟唱 · 第 '+(Math.min(testIndex,ZX_TEST_NOTES.length-1)+1)+' / '+ZX_TEST_NOTES.length+' 步',`<div class="test-card"><div class="metric" style="font-size:65px">${n[1]}</div><p>听取参考音，跟唱约 3 秒；能稳定唱出就点「能唱」</p><br>${B('播放参考音','test-tone','play','primary')} ${B(hit?'已记录':'能唱，记录','range-hit','check',hit?'primary':'')} ${B('下一音','test-next','arrow')}</div><h3 style="margin-top:16px">已记录 ${zxRangeHits.length} 个音</h3><p class="muted">${used||'还没有记录，从低音区慢慢往上试'}</p>${keys()}${zxVoiceBusyBlock()}`)}${panel('录制或直接提交',`${wave(95)}<p class="muted">也可以录制一段清唱，由后端做真实音高检测。</p><br>${B('录制跟唱','record','mic','primary')} ${B('提交测试结果','range-submit','check',zxRangeHits.length>=2?'primary':'')} ${B('清空记录','range-reset','x')}${notice('至少记录 2 个能稳定演唱的音高才能提交；结果会保存为一份声音画像。')}`)}</div>`;
}
function report(){
  const p=zxActiveVoice();
  if(zxUser&&!zxVoicesLoaded&&!zxVoiceBusy)setTimeout(()=>zxLoadVoices(),0);
  if(!p)return banner('个人声音分析报告','发现声音优势 · 找到适合自己的音乐方向')+panel('还没有声音画像',`<p>先完成一次音域测试，或上传一段清唱，系统会生成真实的声音画像。</p><br>${B('开始音域测试','go:test','wave','primary')} ${B('上传声音样本','voice-upload','upload')}${zxVoiceBusyBlock()}`);
  const f=p.features||{};
  const lo=Number(p.min_midi),hi=Number(p.max_midi);
  let cmid=f.median_midi;
  if(cmid===undefined||cmid===null)cmid=(lo+hi)/2;
  const comfort=zxNoteName(cmid-2)+' – '+zxNoteName(cmid+2);
  const bars=[
    ['音准稳定性',f.stability===undefined?.8:f.stability],
    ['明亮度',f.brightness===undefined?.5:f.brightness],
    ['温暖度',f.warmth===undefined?.5:f.warmth],
    ['分析置信度',p.confidence===undefined?.8:p.confidence],
    ['音域跨度',Math.min(1,(hi-lo)/30)],
  ].map(([k,v])=>`<div class="scoreline"><span>${k}</span><div class="bar"><i style="width:${Math.max(0,Math.min(100,Math.round(v*100)))}%"></i></div><b>${Math.round(v*100)}</b></div>`).join('');
  const meta=[
    ['声部倾向',p.voice_type||'待分析'],
    ['有效音域',zxNoteName(lo)+' – '+zxNoteName(hi)],
    ['舒适音区',comfort],
  ].map(([a,b])=>`<div class="metric-card"><small>${a}</small><div class="metric">${b}</div></div>`).join('');
  const others=zxProfiles.filter(x=>x.id!==p.id);
  const switcher=others.length?`<div class="row">${others.map(x=>B(esc(x.name),'voice-pick:'+x.id,'check')).join('')}</div>`:'';
  return banner('个人声音分析报告','发现声音优势 · 找到适合自己的音乐方向')+notice('报告来自后端对当前声音画像的真实分析结果，仅用于创作适配。')+`<div class="grid2">${panel('声音画像 · '+esc(p.name),`<div class="grid3">${meta}</div><h3 style="margin-top:20px">音域分布</h3>${keys()}<small>当前有效音域 ${zxNoteName(lo)} – ${zxNoteName(hi)}，跨度 ${Math.round((hi-lo)*10)/10} 半音</small><h3 style="margin-top:20px">声音特征</h3><div class="grid3"><div class="metric-card"><small>样本帧数</small><div class="metric">${f.sample_count??'—'}</div></div><div class="metric-card"><small>分析时长</small><div class="metric">${f.duration?f.duration+'s':'—'}</div></div><div class="metric-card"><small>来源</small><div class="metric">${p.source==='test'?'音域测试':'录音上传'}</div></div></div>`)}${panel('演唱能力评估',bars+`<div class="notice">以上指标由音高检测计算，不是声乐评级，也不代表生理条件。</div>${B('查看适合演唱的歌曲','go:recommend','music','primary')} ${B('重新测试','go:test','wave')} ${B('上传新样本','voice-upload','upload')}`)}</div>${switcher}${zxVoiceBusyBlock()}`;
}
function recommend(){
  const p=zxActiveVoice();
  if(zxUser&&!zxVoicesLoaded&&!zxVoiceBusy)setTimeout(()=>zxLoadVoices(),0);
  if(!p)return banner('寻音 · 找到你的知音','结合音域、舒适音区、音乐偏好进行匹配。')+panel('还没有声音画像',`<p>推荐需要一份真实的声音画像作为依据。</p><br>${B('开始音域测试','go:test','wave','primary')} ${B('上传声音样本','voice-upload','upload')}${zxVoiceBusyBlock()}`);
  if(!zxRecoData){
    if(zxRecoProfile!==p.id&&!zxVoiceBusy)setTimeout(zxLoadReco,0);
    return banner('寻音 · 找到你的知音','结合音域、舒适音区、音乐偏好进行匹配。')+panel('正在计算推荐',`<p>正在按「${esc(p.name)}」的音域与题材偏好计算匹配。</p>${zxVoiceBusyBlock()}`);
  }
  const vs=zxRecoData.voice_summary||{};
  const key=zxRecoData.key_suggestion||{};
  const topics=['思乡','爱情','风景','战争','悲壮','赞美'];
  const recs=(zxRecoData.recommendations||[]).map(r=>`<div class="row between"><span><b>${esc(r.style)}</b> · ${esc(r.mood||'')} · ${r.bpm} BPM</span><b>${Math.round((r.score||0)*100)}%</b></div><p class="muted">${esc(r.description||'')}</p>`).join('')||'<p>暂无推荐结果</p>';
  return banner('寻音 · 找到你的知音','结合音域、舒适音区、音乐偏好进行匹配。')+notice('推荐由后端依据当前声音画像实时计算，不使用预设匹配率。')+panel('适合你的创作方向',`<div class="tabs">${topics.map(t=>`<button class="${t===zxRecoTopic?'selected':''}" data-action="reco-topic:${t}">${t}</button>`).join('')}</div><div class="grid3"><div class="metric-card"><small>声部</small><div class="metric">${esc(vs.voice_type||p.voice_type||'—')}</div></div><div class="metric-card"><small>音域</small><div class="metric">${esc(vs.range||'—')}</div></div><div class="metric-card"><small>建议调性</small><div class="metric">${esc((key.key||'—')+' '+(key.mode==='minor'?'小调':'大调'))}</div></div></div><h3 style="margin-top:20px">推荐曲风</h3>${recs}<div class="notice">${esc(zxRecoData.advice||'')}</div><p class="muted">${esc(zxRecoData.catalog_note||'')}</p>${B('带着这些参数去创作','go:create','music','primary')} ${B('查看声音报告','go:report','chart')}`)+zxVoiceBusyBlock();
}
const steps=['create','plan','lyrics','compose','arrange','sing','studio'];const progress=()=>`<div class="progress-steps">${steps.map((p,i)=>`<a href="#${p}" class="${page===p?'active':''}">${i+1}. ${['创作灵感','创作方案','歌词创作','旋律作曲','编曲配器','演唱制作','成品与修改'][i]}</a>`).join('')}</div>`;
function create(){return banner('子期 · AI 音乐创作','每个故事，都值得一首歌。')+progress()+`<div class="split"><aside class="panel"><h3>创作设置</h3><div class="field"><label>创作模式</label>${chips(['智能创作','专业创作','本地创作'],state.mode,'mode')}</div><label>题材</label>${chips(['爱情','思乡','风景','战争','励志','赞美','人生','自定义'],state.theme,'theme')}${field('音乐风格','style',['国风民谣','中国风','抒情流行','史诗交响','摇滚','轻音乐'])}${field('演唱方式','voice',['AI 歌手','本人录唱','授权音库'])}<div class="notice">声音档案：示例 A2–G4</div></aside><section class="panel chat"><div class="row between"><h3>子期 · 创作助手</h3>${B('新对话','reset-chat','plus')}</div><div class="msg">你好，我是子期。告诉我你的故事、情绪和希望表达的画面，我们一起把它谱成歌。</div><div class="msg user">${esc(state.story)}</div><div class="msg">可从题材、曲风、演唱方式开始调整。确认后进入创作方案。</div>${chatMessages.map(x=>`<div class="msg user">${esc(x)}</div><div class="msg">已将这条修改意见记录到本地原型。实际 LLM 尚未连接。</div>`).join('')}<div class="composer"><textarea id="chatInput" placeholder="输入你的故事或修改意见…"></textarea><div class="row between"><small>本地原型 · 未接入 LLM</small>${B('发送','chat','arrow','primary')}</div></div></section><aside class="panel"><h3>创作方案预览</h3><img style="width:100%;border-radius:9px" src="assets/cover4.webp" alt="创作封面"><h3 style="margin-top:15px">《村口的老树》</h3><p>题材：${esc(state.theme)}</p><p>曲风：${esc(state.style)}</p><p>调性：${esc(state.key)}</p><p>速度：${esc(state.bpm)} BPM</p><p>核心音区：C3–E4</p><hr style="border:0;border-top:1px solid #dce9ee"><small>可先预览方案，再逐步制作。</small><br><br>${B('生成方案预览','go:plan','spark','primary')}</aside></div>`}
function plan(){return banner('创作方案','从情感、曲风到音乐结构，形成可编辑的创作蓝图。')+progress()+`<div class="grid2">${panel('《村口的老树》 · 创作蓝图',`<img style="width:100%;max-height:240px;object-fit:cover;border-radius:10px" src="assets/cover4.webp" alt="封面"><div class="grid2" style="margin-top:15px">${field('调性','key',['G 大调','C 大调','D 小调','A 小调'])}${field('速度 BPM','bpm','76')}${field('曲风','style',['国风民谣','中国风','抒情流行','史诗交响'])}${field('演唱','voice',['AI 歌手','本人录唱','授权音库'])}</div><p>建议音区：C3–E4（示例）</p>`)}${panel('歌曲情绪与结构',`<svg viewBox="0 0 600 180" width="100%" aria-label="情绪曲线"><path d="M15 140Q60 140 90 105T175 70T260 110T345 65T430 28T585 115V155H15Z" fill="#d7edf2"/><path d="M15 140Q60 140 90 105T175 70T260 110T345 65T430 28T585 115" fill="none" stroke="#20879b" stroke-width="3"/></svg><div class="row between muted">前奏　 主歌 A　 副歌　 间奏　 主歌 B　 副歌　 尾奏</div><h3 style="margin-top:25px">故事线索</h3><textarea id="story" data-state="story">${esc(state.story)}</textarea><br><br>${B('确认并进入歌词','go:lyrics','arrow','primary')}`)}</div>`}
function lyric(){return banner('赋词 · AI 作词','以故事为词，以情感为韵。')+progress()+`<div class="split"><aside class="panel"><h3>歌词结构</h3>${['主歌 A','主歌 B','副歌','间奏','桥段','尾奏'].map(t=>`<button style="width:100%;margin:5px 0" data-action="insert-section:${t}">${t}</button>`).join('')}</aside><section class="panel"><div class="row between"><h2>《村口的老树》</h2><span class="badge">草稿 V01</span></div><textarea id="lyricEditor" class="editor">${esc(lyrics)}</textarea><div class="row" style="margin-top:15px">${B('保存草稿','save-lyrics','check')}${B('确认并进入作曲','go:compose','arrow','primary')}</div></section><aside class="panel"><h3>AI 助手 · 歌词</h3>${['让副歌更有力量','增加一段回忆场景','调整为更押韵的表达','生成备选版本'].map(x=>`<button style="width:100%;margin:5px 0" data-action="ai-demo">${I('spark')}${x}</button>`).join('')}<br><br><textarea placeholder="输入修改建议…"></textarea>${B('提交修改建议','ai-demo','arrow','primary')}</aside></div>`}
function compose(){return banner('谱韵 · AI 作曲','旋律、和弦、调式和音域的精细化创作。')+progress()+`<div class="grid2">${panel('旋律创作 · 主歌 A',`<div class="row between"><span>${esc(state.key)} · ${esc(state.bpm)} BPM · 4/4</span>${B('试听参考音','test-tone','play')}</div><div class="score">${Array.from({length:16},(_,i)=>`<span style="left:${i*6+2}%;top:${[25,20,14,20,8,15,22,10][i%8]}px">♪</span>`).join('')}</div>${keys()}<h3>钢琴卷帘 · 示意</h3><div class="daw"><div style="height:180px;background:repeating-linear-gradient(0deg,#254b59 0,#254b59 19px,#47717d 20px);position:relative">${Array.from({length:15},(_,i)=>`<div style="position:absolute;background:#6ebac8;border-radius:3px;left:${i*6}%;top:${[120,100,80,60,100,40,80][i%7]}px;width:5.4%;height:17px"></div>`).join('')}</div></div>`)}${panel('和弦进行与音域约束',`${chips(['I (G)','V (D)','vi (Em)','IV (C)'],'I (G)','chord')}${field('调性','key',['G 大调','C 大调','D 小调','A 小调'])}${field('速度','bpm','76')}<div class="notice">音域约束：示例 C3–E4。正式生成必须进行曲谱硬约束和歌声复核。</div>${B('进入编曲','go:arrange','arrow','primary')}`)}</div>`}
function arrange(){return banner('和鸣 · 智能编曲','配置配器、节奏与段落，构建音乐层次。')+progress()+`<div class="grid2">${panel('乐器配器', ['木吉他（主伴奏）','钢琴（和弦）','大提琴（旋律）','鼓组（节奏）','古筝（装饰音）','弦乐（情绪层）'].map((t,i)=>`<div class="row" style="padding:11px;border-bottom:1px solid #e4eff2"><input type="checkbox" ${i<4?'checked':''}>${I('music')}<span style="flex:1">${t}</span><input type="range" value="${65-i*5}" aria-label="音量"></div>`).join(''))}${panel('段落与伴奏',`${['前奏','主歌 A','副歌','间奏','主歌 B','尾奏'].map((t,i)=>`<div class="row between" style="padding:9px;border-bottom:1px solid #e5eff2"><b>${t}</b><small>${i===2?'强化动态':'自然推进'}</small><span class="badge">${i===2?16:8} 小节</span></div>`).join('')}<br>${B('进入演唱制作','go:sing','arrow','primary')}`)}</div>`}
function sing(){return banner('天籁 · AI 演唱','使用 AI 歌手、本人录唱或经授权的个人音库。')+progress()+`<div class="grid3">${[['AI 歌手','music','使用授权的预置音库'],['本人录唱','mic','录制清唱或伴奏跟唱'],['授权音库','lock','需明确授权并完成音库验证']].map(([t,i,d])=>`<section class="panel test-card">${I(i)}<h2>${t}</h2><p>${d}</p><br>${B('选择','choose-voice:'+t,'check',state.voice===t?'primary':'')}</section>`).join('')}</div><div class="stack" style="margin-top:20px">${panel('当前演唱配置',`<p>演唱方式：${esc(state.voice)}</p>${keys()}${notice('用户的普通声音样本不能直接视为已训练、已授权的个人歌声模型。')}${B('录制人声','record','mic')} ${B('进入音乐工作站','go:studio','arrow','primary')}`)}</div>`}
const trackNames=['主唱','和声','古筝','钢琴','鼓组','弦乐','环境氛围'];const colors=['#45a7b8','#8c79c5','#c6a052','#4f9d9b','#b67e99','#718cb9','#62a6a8'];
function studio(){return banner('琴坊 Studio · 音乐工作站','专业分轨编辑、混音、局部修改与工程版本管理')+progress()+`<div class="row between" style="margin-bottom:15px"><h2>山河远歌 · V03</h2><div class="row">${B('保存工程','save-project','check')}${B('导出配置','export-project','download','primary')}</div></div><div style="display:grid;grid-template-columns:minmax(0,1fr) 255px;gap:16px" class="studio-grid"><section class="stack"><div class="daw"><div class="toolbar">${B('','prev','prev')}${B('','toggle',playing?'pause':'play')}${B('','next','next')}<span>01:24 / 04:32</span><span>　${esc(state.bpm)} BPM · ${esc(state.key)}</span><span style="margin-left:auto">${I('sliders')}</span></div><div class="timeline"><div class="ruler">音轨 / 小节</div><div class="ruler">${Array.from({length:9},(_,i)=>`<span>${i*4+1}</span>`).join('')}</div>${trackNames.map((t,i)=>`<div class="track"><div class="track-label"><strong style="flex:1">${t}</strong>${B('M','mute:'+i)}${B('S','solo:'+i)}</div><div class="track-lane" id="lane${i}"><div class="clip" data-action="clip:${i}" style="background:${colors[i]};margin-left:${i===1?14:0}%;width:${i===1?73:97}%"><small>${t}_v03.${i===2||i===3?'mid':'wav'}</small>${wave(100,i)}</div><div class="playhead"></div></div></div>`).join('')}</div></div>${panel('混音台',`<div class="mixers">${[...trackNames,'总线'].map((t,i)=>`<div class="mixer"><b>${t}</b><br><input type="range" min="-30" max="6" value="${-i}" aria-label="${t}音量" data-db><small>${-i}.0 dB</small></div>`).join('')}</div>`)}${panel('歌词 · 同步预览',`<textarea id="lyricEditor">${esc(lyrics)}</textarea>`)}</section><aside class="stack">${panel('版本管理',`<div class="notice">V03 当前版本</div><p>V02 · 加强副歌情绪</p><p>V01 · 初始生成</p><br>${B('创建新版本','save-project','plus')}`)}${panel('AI 创作优化',`${['加强副歌情绪','降低两个半音','加强古风感','锁定主歌旋律'].map(t=>`<button style="width:100%;margin:5px 0" data-action="ai-demo">${I('spark')}${t}</button>`).join('')}<br><br><textarea placeholder="描述你的局部修改需求…"></textarea>${B('智能修改','ai-demo','spark','primary')}`)}${notice('音轨、波形和版本为布局示意；M/S、推子可操作，未连接真实混音引擎。')}</aside></div>`}
function library(title='音乐库'){return banner(title,'收藏灵感，聆听心声，管理你的音乐作品。')+`<div class="stack">${panel('我的歌单',`<div class="row between"><p class="muted">示例音乐资源</p>${B('新建歌单','new-playlist','plus','primary')}</div><br>${songCards()}`)}${panel('歌曲列表',chips(['全部','收藏','原创作品','AI 创作','伴奏'],'全部','library')+songTable())}</div>`}
function discover(){return banner('发现音乐 · 作品广场','山水有意，知音有声。探索不同风格的原创音乐。')+`<div class="stack">${panel('主题探索',chips(['热门推荐','中国风','山水风景','爱情','战争史诗','思乡怀旧','励志'],'热门推荐','discover')+songCards())}${panel('大家都在听',songTable())}</div>`}
function projects(){return banner('我的作品','管理原创歌曲、草稿和版本工程。')+panel('创作工程',`<div class="row between">${chips(['全部工程','草稿','已完成'],'全部工程','projects')}${B('新建项目','go:create','plus','primary')}</div><div class="grid3">${tracks.slice(0,3).map((t,i)=>`<article class="music-card"><div class="art"><img src="assets/cover${i}.webp" alt=""></div><div class="info"><h3>${t}</h3><p class="muted">示例工程 · V0${3-i}</p><br>${B('打开工作站','go:studio','studio','primary')}</div></article>`).join('')}</div>`)}
function player(){return `<main class="darkpage"><div class="grid3"><section><div class="vinyl"><img src="assets/cover${song}.webp" alt="唱片封面"></div><div class="row" style="justify-content:center">${B('','prev','prev')}${B('试听 / 暂停','toggle',playing?'pause':'play','primary')}${B('','next','next')}</div><div style="color:#78d6dd">${wave(65)}</div></section><section><h1>${tracks[song]}</h1><p class="muted">知弦 AI · ${genres[song]}</p><br><div class="row">${B('收藏','like:'+song,'heart')}${B('导出','export','download')}</div><br><div class="lyrics">一曲山水入心弦<br>云起云落皆成歌<br>松风穿过旧时岸<br><div class="current">多少远梦在心间</div>高山不语知我意<br>流水长流伴此生<br>若有一人懂琴音<br>便是人间最知音</div></section><aside class="panel"><h2>相关歌曲</h2>${tracks.map((t,i)=>`<div class="row" style="padding:9px 0;border-bottom:1px solid #ffffff22"><img src="assets/cover${i}.webp" style="width:62px;border-radius:5px" alt=""><a data-action="song:${i}" href="#player" style="flex:1">${t}</a><small>${lengths[i]}</small></div>`).join('')}<br><small>示例歌词及曲目信息。选择本地音频才能真实播放。</small>${B('导入本地试听','upload','upload')}<input type="file" id="audioFile" accept="audio/*" hidden></aside></div></main>`}
function searchPage(){let ids=tracks.map((_,i)=>i).filter(i=>!search||tracks[i].includes(search)||genres[i].includes(search));return banner('搜索结果','搜索歌曲、创作主题、风格')+panel('搜索',`<div class="row"><input id="searchInput" style="flex:1" placeholder="歌曲或风格" value="${esc(search)}">${B('搜索','do-search','search','primary')}</div><br><p>找到 ${ids.length} 条示例结果</p>${songTable(ids)}`)}
function member(){return banner('会员方案','探索更多创作可能。')+notice('以下套餐仅用于界面设计评审，未确定正式价格或收费政策。')+`<div class="grid3">${[['体验版','免费','基础声音测试','体验歌曲生成'],['知弦 Pro','待定','更多创作额度','高品质音频导出'],['知弦 Max','待定','专业多轨工作站','商业授权按条款确认']].map(([a,b,c,d])=>panel(a,`<div class="metric">${b}</div><br><p>✓ ${c}</p><p>✓ ${d}</p><br>${B('了解权益','member-demo','arrow','primary')}`)).join('')}</div>`}
function profile(){return banner('个人中心','以声写意，以歌传心。')+`<div class="grid2">${panel('知弦创作者',`<div class="row"><img src="assets/cover0.webp" style="width:90px;height:90px;border-radius:50%;object-fit:cover" alt="头像"><div><h2>清音远客</h2><small>示例账号</small></div></div><br><div class="grid3">${[['作品',3],['收藏',liked.size],['歌单',6]].map(([a,b])=>`<div class="metric-card"><small>${a}</small><div class="metric">${b}</div></div>`).join('')}</div><br>${B('声音档案','go:report','mic')} ${B('我的作品','go:projects','folder')}`)}${panel('账号设置',`${['个人资料','声音授权与隐私','创作偏好','消息通知','会员与额度'].map(t=>`<div class="row between" style="padding:13px;border-bottom:1px solid #dce9ef"><span>${t}</span>${B('查看','profile-demo','arrow')}</div>`).join('')}`)}</div>`}
const adminPages=['admin','users','models','agents','tasks','gpu','rights','billing','sys'];
const adminData={users:[['账号','角色','状态'],['演示用户 001','创作者','正常'],['运营示例','运营人员','正常']],models:[['模型','能力','连接状态'],['DeepSeek API','语言理解、作词','未配置'],['ACE-Step','歌曲生成','未加载'],['RMVPE','音高分析','未加载'],['DiffSinger','歌声合成','未加载']],agents:[['角色','职责','状态'],['子期','主控与任务路由','示意'],['赋词','歌词生成','示意'],['谱韵','曲谱与旋律','示意']],tasks:[['任务编号','任务类型','状态'],['DEMO-001','歌曲生成','模拟排队'],['DEMO-002','音域分析','模拟完成']],gpu:[['资源','显存','状态'],['GPU-01','24 GB（规划）','未连接']],rights:[['授权对象','用途','状态'],['个人声音样本','声音分析','待授权'],['预置音源','音乐制作','待核验']],billing:[['账目','计量','状态'],['LLM Token','按用量','未接入'],['GPU 推理','按耗时','未接入']],sys:[['配置项','值','状态'],['LLM Gateway','可插拔','待配置'],['对象存储','S3 兼容','待配置']]};
function admin(){if(page==='admin')return banner('知弦 · 运营管理中心','模型运维 · 任务调度 · 商业运营')+notice('管理后台属于新增布局方案；全部数字为示例，未连接服务。')+`<div class="grid4">${[['注册用户','1,286'],['今日创作','368'],['运行任务','6'],['GPU 使用率','78%']].map(([a,b])=>`<div class="panel"><small>${a}</small><div class="stat">${b}</div></div>`).join('')}</div><div class="grid2" style="margin-top:18px">${panel('创作任务趋势',`<svg viewBox="0 0 600 200" width="100%">${Array.from({length:12},(_,i)=>`<rect x="${20+i*48}" y="${190-(40+i*9+(i%3)*15)}" width="28" height="${40+i*9+(i%3)*15}" rx="4" fill="#4b9eb0"/>`).join('')}</svg>`)}${panel('模型运行状态',adminTable(adminData.models))}</div>`;return banner(names[page],'知弦运营管理 · 独立管理页面')+notice('仅 UI 原型，未接入真实管理 API。')+panel(names[page],`<div class="row between"><input id="adminFilter" style="max-width:320px" placeholder="输入关键词筛选">${B('新增配置','admin-edit','plus','primary')}</div><br><div id="adminTable">${adminTable(adminData[page])}</div>`)}
function adminTable(data){return `<table class="song-table"><thead><tr>${data[0].map(x=>`<th>${x}</th>`).join('')}<th>操作</th></tr></thead><tbody>${data.slice(1).map(r=>`<tr>${r.map(x=>`<td>${esc(x)}</td>`).join('')}<td>${B('详情','admin-edit','more','ghost')}</td></tr>`).join('')}</tbody></table>`}
const renderers={voice,test,report,recommend,create,'create-chat':create,plan,lyrics:lyric,compose,arrange,sing,studio,projects,discover,library,playlist:()=>library('我的歌单'),search:searchPage,member,profile};
// Reference-driven client skins. All navigation, text and controls are DOM elements.
const v2img=(id,cls='')=>`<img class="${cls}" src="assets/${id}.webp" alt="">`;
const v2nav=(items,active=page)=>items.map(([p,t,i])=>`<a href="#${p}" class="${active===p?'on':''}">${i?I(i):''}<span>${t}</span></a>`).join('');
const v2mainNav=[['home','首页','home'],['create','AI创作','music'],['voice','声音测评','wave'],['library','音乐库','music'],['discover','作品广场','grid'],['studio','创作工具','studio']];
const voiceRoutes=['voice','test','report','recommend'];const createRoutes=['create','create-chat','plan','lyrics','compose','arrange','sing'];const activeRoute=()=>voiceRoutes.includes(page)?'voice':createRoutes.includes(page)?'create':page.startsWith('player')||['favorites','albums','history','playlist'].includes(page)?'library':['home-compact','explore','landing'].includes(page)?'home':page;
const v2viewSwitch=()=>`<div class="z-view-switch" tabindex="0" aria-label="切换页面布局"><span>布局<i class="zx-caret"></i></span><div><a href="#home">深青首页</a><a href="#home-compact">精简首页</a><a href="#explore">浅色探索</a><a href="#landing">品牌首页</a><a href="#player-night">沉浸播放</a>${zxUser?'<a href="#member">会员中心</a>':''}${zxUser&&zxUser.role==='admin'?'<a href="#admin">运营后台</a>':''}<button class="zx-font-switch" type="button" data-action="font:open" aria-label="切换全站字体"><span class="zx-font-icon">文</span><span>字体</span><span class="zx-font-cur" id="zxFontCur">霞鹜文楷</span><span class="zx-font-caret zx-caret"></span></button></div></div>`;
const v2header=(light=false)=>`<header class="z-top"><a class="z-brand" href="#home"><img src="assets/${light?'logo-white':'logo-gold'}.png" alt="知弦"></a><nav>${v2nav(v2mainNav,activeRoute())}</nav><div class="z-top-right"><form class="z-searchbox" id="v2search">${I('search')}<input id="v2query" aria-label="搜索音乐" placeholder="搜索歌曲、歌单、创作者..." value="${page==='search'?esc(search):''}"></form>${v2viewSwitch()}${B('','notifications','bell','z-plain') }${zxUser?`<div class="z-top-user"><a class="z-avatar" href="#profile" aria-label="个人中心" title="${esc(zxUser.display_name||zxUser.username)}">${v2img('profile-avatar')}</a><div class="z-user-menu"><button type="button" class="z-user-caret" aria-label="账号与后台菜单"><i class="zx-caret"></i></button><div class="z-user-dropdown"><a href="#profile">个人中心</a><a href="#member">会员中心</a>${zxUser.role==='admin'?'<a href="#admin">运营后台</a>':''}<hr><button type="button" data-action="logout">退出登录</button></div></div></div>`:`<button type="button" class="pill" data-action="login">登录 / 注册</button>`}</div></header>`;
const v2sidebar=(kind='normal')=>{let items=kind==='library'?[['library','全部音乐','music'],['favorites','我的收藏','heart'],['playlist','我的歌单','list'],['albums','我的专辑','grid'],['history','最近播放','clock']]:kind==='player'?[['library','我的音乐','music'],['albums','我的专辑','grid'],['projects','创作工程','pen'],['favorites','收藏喜欢','heart'],['history','播放历史','clock']]:[['home','首页','home'],['create','AI创作','music'],['voice','声音测评','mic'],['library','我的音乐','folder'],['favorites','我的收藏','heart'],['history','最近播放','clock']]; if(kind==='light')items=[['explore','音乐发现','home'],['library','我的音乐','music'],['create','AI创作工坊','spark'],['voice','声音测评','mic'],['lyrics','AI作词','pen'],['compose','AI作曲','music'],['arrange','智能编曲','sliders'],['sing','AI演唱','mic'],['studio','音乐工作站','wave'],['projects','我的作品','folder'],['favorites','我的收藏','heart'],['history','最近播放','clock'],['playlist','我的歌单','list']]; items=items.filter(x=>!ZX_PERSONAL_PAGES.has(x[0])||zxCanSee(x[0])); return `<aside class="z-side z-side-${kind}">${kind==='library'?'<h4>音乐库</h4>':''}<nav>${v2nav(items, kind==='library'?page:activeRoute())}</nav><div class="z-sep"></div>${kind==='library'?(zxUser?`<h4>创作作品</h4><nav>${v2nav([['projects','我的原创','music'],['projects','AI生成作品','spark'],['projects','草稿箱','folder']])}</nav>`:''):kind==='player'?(zxUser?`<nav>${v2nav([['voice','我的声音','mic'],['profile','个人资料','user'],['profile','系统设置','settings']])}</nav>`:''):kind==='light'?'':(zxUser?`<div class="z-side-title">我的歌单 ${B('','new-playlist','plus','z-plain')}</div>${['山水心歌','思乡记','国风精选','原创作品'].map((t,i)=>`<a class="z-side-list" href="#playlist">${v2img('related'+i)}<span>${t}<small>${[12,18,26,8][i]}首</small></span></a>`).join('')}`:'')}<div class="z-side-art"></div></aside>`};
const v2wave=(n=100,seed=1)=>`<svg class="z-wave" viewBox="0 0 400 48" preserveAspectRatio="none" aria-hidden="true">${Array.from({length:n},(_,i)=>{let h=2+Math.abs(Math.sin(i*.43+seed)*Math.cos(i*.14+seed))* (8+26*Math.exp(-Math.pow((i-n*.27)/(n*.17),2)));return `<rect x="${i*400/n}" y="${24-h/2}" width="${Math.max(.8,400/n-1.4)}" height="${h}" rx="1" fill="${i<n*.4?'#e8c783':'#79c7cb'}"/>`}).join('')}</svg>`;
const v2bar=()=>`<footer class="z-playerbar" aria-label="正在播放"><div class="z-now"><div class="z-local-cover">${I('music')}</div><div class="z-playing-title"><b data-tip="${esc(localAudio?.name||'本地音频')}">${esc(localAudio?.name||'本地音频')}</b><small>本地音频 · 试听</small></div></div><div class="z-transport">${B('','restart','prev','z-plain')}${B('','toggle',playing?'pause':'play','z-play')}${B('','repeat','clock','z-plain')}</div><div class="z-seek">${v2wave(72,2)}<input id="seek" type="range" min="0" max="${Number.isFinite(audio.duration)?audio.duration:0}" value="${position}" aria-label="播放进度"><small><span id="time">${fmt(position)}</span> / <span id="duration">${Number.isFinite(audio.duration)?fmt(audio.duration):'--:--'}</span></small></div><div class="z-vol">${I('volume')}<input id="volume" type="range" min="0" max="100" value="${Math.round(audio.volume*100)}" aria-label="音量"><button data-action="dismiss-player" class="z-plain z-dismiss" aria-label="关闭播放器" data-tip="关闭播放器">${I('close')}</button></div></footer>`;
const v2section=(t,extra='')=>`<div class="z-section"><h2><svg class="z-cloud" viewBox="0 0 42 25" aria-hidden="true"><path d="M4 19h11c5 0 5-6 1-6-3 0-3 4 0 4m-7 2c-7 0-7-8 0-8 0-7 11-11 16-4 8-4 13 6 6 10h-7m0 0c-1-4 5-6 7-2 1 3-1 6-5 6H14" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/></svg> ${t}<i></i></h2>${extra}</div>`;
const v2tabs=(arr,sel=0,group='view')=>`<div class="z-tabs">${arr.map((t,i)=>`<button class="${i===sel?'on':''}" data-action="vtab:${group}:${i}">${group==='librarynav'?I(['music','heart','list','grid','wave'][i]):''}${t}</button>`).join('')}</div>`;
const v2cards=(items,base='dark',style='')=>`<div class="z-cards ${style}" style="--cols:${items.length}">${items.map((it,i)=>{let a=Array.isArray(it)?it:[it,'知弦AI · 国风'];let idx=a[2]??i;return `<article class="z-card"><div class="z-art">${v2img(base+idx)}<button class="z-cardplay ${style==='z-pale-cards'?'z-statplay':''}" data-action="song:${idx%tracks.length}" data-title="${esc(a[0])}" data-tip="${esc(a[0])}" data-art="${base}${idx}" data-len="${a[3]||lengths[idx%tracks.length]}" aria-label="查看 ${a[0]}">${I('play')}${style==='z-pale-cards'?['268.4万','193.7万','321.0万','148.6万','217.3万'][i]:''}</button>${a[3]?`<small class="z-cardbadge">${a[3]}</small>`:''}</div><div class="z-cardtext"><b>${a[0]}</b><small>${a[1]||''}</small></div></article>`}).join('')}</div>`;
const v2features=()=>`<div class="z-features">${[['voice','mic','声音测评','探索你的音域与音色'],['lyrics','pen','AI作词','从灵感到动人歌词'],['compose','music','AI作曲','生成专属旋律与和弦'],['arrange','sliders','智能编曲','多风格专业配器'],['sing','mic','AI演唱','用你的声音或AI歌声演绎'],['studio','wave','音乐工作站','从创作到成品一体化']].map(([p,i,t,d])=>`<a href="#${p}">${I(i)}<div><b>${t}</b><small>${d}</small></div></a>`).join('')}</div>`;
const v2songlist=(ids=tracks.map((_,i)=>i),full=false)=>`<div class="z-songtable"><div class="z-tr z-th"><span>#</span><span>歌曲</span><span>歌手</span><span>${full?'专辑':'风格'}</span><span>时长</span><span>${full?'创建来源':'热度'}</span><span>操作</span></div>${ids.map((i,j)=>`<div class="z-tr ${i===song?'current':''}"><span>${j+1}</span><div class="z-trackname">${B('','song:'+i,'play','z-mini',songAttr(tracks[i],'related'+i,lengths[i]))}${v2img('related'+i)}<div><b><a href="#player" data-action="song:${i}"${songAttr(tracks[i],'related'+i,lengths[i])}>${tracks[i]}</a></b><small>${['万里山河入我歌，风起云涌少年行。','一轮故乡月，照我行远人。','风过江南水，梦回旧时舟。','一声战鼓起，热血照山河。','温暖的家乡','星光相伴'][i]}</small></div></div><span>知弦AI</span><span class="z-tags">${full?genres[i].split(' · ')[0]:genres[i].split(' · ').map(s=>`<em>${s}</em>`).join('')}</span><span>${lengths[i]}</span><span>${full?'<em>AI创作</em>':'▂ ▄ ▆ ▇'}</span><span class="z-rowactions">${B(liked.has(i)?'♥':'','like:'+i,liked.has(i)?'':'heart','z-plain')}${B('','export','download','z-plain')}${B('','song:'+i,'more','z-plain')}</span></div>`).join('')||'<p class="z-empty">暂无匹配的示例歌曲</p>'}</div>`;
const v2hero=(light=false)=>`<section class="z-hero ${light?'z-hero-light':''}"><div class="z-hero-paint"></div><div class="z-hero-copy">${light?'':`<img class="z-hero-logo" src="assets/logo-gold.png?v=20261210" alt="知弦">`}<h1>闻弦知意，为你成歌。</h1><p>从你的声音出发，融合 AI 与音乐创作，<br>为你谱写独一无二的原创歌曲。</p><div class="z-hero-actions">${B('开始创作　→','go:create','music','z-gold')}${B('观看介绍','intro','play','z-outline')}</div></div></section>`;
const v2rank=()=>`<aside class="z-ranking"><div class="z-section"><h2><svg class="z-rank-flame" viewBox="0 0 24 30" aria-hidden="true"><path fill="#ca6b43" d="M13 1c3 7-2 10 4 13 2-3 2-5 2-7 8 12 5 23-7 23C2 30-3 19 5 11c0 6 3 5 3 4 4-5 1-8 5-14Z"/><path fill="#ffe2a1" d="M12 15c3 5-1 7 2 9 2-1 3-3 3-4 3 7-2 11-6 9-6-2-5-8 1-14Z"/></svg>热门歌曲榜</h2>${v2tabs(['周榜','月榜','总榜'],0,'rank')}</div>${['知音未晚','高山流水','故乡的月','江南烟雨','一念长安'].map((s,i)=>`<div class="z-rank-row"><span class="z-rankno">${i+1}</span>${v2img('related'+i)}<div><b>${s}</b><small>知弦AI</small></div><span class="z-rank-stat">▷ ${[125.6,98.2,87.9,76.3,63.8][i]}万</span>${B('','like:'+i,'heart','z-plain')}</div>`).join('')}<div class="z-rank-art"></div></aside>`;
function v2home(){return `${v2hero()}${v2features()}<div class="z-home-grid"><div class="z-home-left">${v2section('为你推荐',v2tabs(['精选推荐','新歌上架','国风古韵','情感抒怀','治愈放松'],0,'recommend')+B('换一批','vrefresh','clock','z-plain'))}${v2cards([['春江花月夜','知弦AI · 古风',0,'03:42'],['山居听雨','清风子 · 国风',1,'04:05'],['远方的家','知弦AI · 思乡',2,'03:28'],['长安雪','墨云客 · 古风',3,'04:18'],['星河入梦','知弦AI · 治愈',4,'04:06']])}${v2section('精选推荐',A('discover','查看更多 ›'))}${v2cards([['国风雅韵','古风 | 诗意 | 意境',5],['山水吟唱','自然 | 风景 | 旅行',6],['情歌物语','爱情 | 陪伴 | 告白',7],['家国壮歌','战争 | 史诗 | 热血',8],['思乡记','乡愁 | 亲情 | 回忆',9]],'dark','z-pale-cards')}</div>${v2rank()}</div>`}
function v2explore(){return `<div class="z-explore-grid"><div class="z-explore-main">${v2hero(true)}${v2section('为你推荐',v2tabs(['推荐歌单','适合你唱','热门原创','国风雅韵','情感故事'],0,'recommend')+A('discover','更多 ›'))}${v2cards([['国风新韵','28.6万'],['山水寄情','19.4万'],['史诗悲壮','12.7万'],['情歌心语','36.2万'],['思乡故园','18.9万'],['壮志征途','17.6万']],'light','z-overlay-cards')}${v2section('推荐歌曲',v2tabs(['精选推荐','最新发布','最受欢迎'],0,'sort'))}${v2songlist([0,1,2,3])}</div><aside class="z-album-detail"><div class="z-record-small"><div class="z-disc"></div>${v2img('album-light')}</div><h2>山河远歌 <em>原创</em></h2><small>知弦AI | 国风 · 史诗</small><div class="z-album-actions">${B('','song:0','play','z-play')}${B('','like:0','heart','z-mini')}${B('','export','download','z-mini')}${B('','new-playlist','list','z-mini')}${B('','go:player','arrow','z-mini')}</div><hr><h3>歌词摘录</h3><p>山河万里入长歌，风起云涌少年行，<br>踏遍千峰与万壑，心中依旧是苍生……</p><hr><h3>创作信息</h3>${[['题材','家国 · 山河'],['风格','国风 · 史诗'],['调性','D大调'],['BPM','88'],['时长','04:32']].map(x=>`<p><em>${x[0]}</em> ${x[1]}</p>`).join('')}<div class="z-detail-art"></div></aside></div>`}
const v2libraryFilters=()=>`<aside class="z-filter"><h2>${I('sliders')} 分类筛选</h2><hr><h3>音乐类型</h3>${v2tabs(['全部','原创','AI创作','翻唱','伴奏','纯音乐'],0,'type')}<h3>题材风格</h3><div class="z-themegrid">${['爱情','思乡','山水','战争','励志','赞美'].map((t,i)=>`<button data-action="vtab:themefilter:${i}" style="background-image:linear-gradient(90deg,#f9f2e6aa,transparent),url(assets/theme${i}.webp)">${t}</button>`).join('')}</div><button data-action="go:discover" class="z-outline">更多分类<i class="zx-caret"></i></button></aside>`;
function v2library(){let label={library:'音乐库',favorites:'我的收藏',history:'最近播放',albums:'我的专辑'}[page]||'音乐库';let ids=page==='favorites'?[...liked]:tracks.map((_,i)=>i);return `<div class="z-library"><div class="z-library-banner"><h1>${label}<sup>知弦</sup></h1><p>收藏灵感，聆听心声，管理你的所有音乐作品</p></div><div class="z-library-grid"><div class="z-library-content">${v2tabs(['全部 (1,248)','收藏 (268)','歌单 (32)','专辑 (18)','原创作品 (126)'],page==='favorites'?1:0,'librarynav')}${v2section('我的歌单',B('创建歌单','new-playlist','plus','z-teal')+A('playlist','查看全部 ›'))}<div class="z-lib-playlists"><a class="z-addplaylist" href="#playlist" data-action="new-playlist">${I('plus')}创建歌单</a>${v2cards([['故乡的月光','126 首'],['山河与家国','88 首'],['古风雅韵','64 首'],['爱情絮语','102 首'],['人生旅途','56 首']],'playlist','z-library-cards')}</div>${v2section('专辑推荐',A('albums','查看更多 ›'))}${v2cards([['山河赋','原创专辑 · 12 首'],['江南烟雨','古风专辑 · 10 首'],['思乡曲','民谣专辑 · 8 首'],['爱在星河','情歌专辑 · 10 首'],['战歌·长歌行','史诗专辑 · 11 首'],['四季吟','自然风光 · 9 首']],'album','z-library-cards')}${v2section('歌曲列表',v2tabs(['▤','▦'],0,'listview')+'<div class="z-select z-select-sm" data-zselect data-name="__sort"><button type="button" class="z-select-btn" aria-label="歌曲排序" aria-haspopup="listbox" aria-expanded="false"><span>最近添加</span><i class="z-select-caret"></i></button><div class="z-select-menu" role="listbox"><button type="button" class="z-select-opt" role="option" data-val="最近添加" aria-selected="true">最近添加</button><button type="button" class="z-select-opt" role="option" data-val="歌曲名称" aria-selected="false">歌曲名称</button><button type="button" class="z-select-opt" role="option" data-val="播放最多" aria-selected="false">播放最多</button><button type="button" class="z-select-opt" role="option" data-val="时长" aria-selected="false">时长</button></div></div>')}${v2songlist(ids,true)}</div>${v2libraryFilters()}</div></div>`}
function v2discover(){return `<div class="z-discover"><section class="z-discoverhero"><h1>发现音乐</h1><p>在知弦，遇见更多好歌、好故事与好声音</p></section><div class="z-discover-cats">${['热门推荐','中国风','山水风景','爱情','战争史诗','思乡怀旧','励志','更多'].map((t,i)=>`<button class="${i===0?'on':''}" data-action="vtab:discover:${i}">${I(['spark','pen','wave','heart','music','home','spark','grid'][i])}${t}</button>`).join('')}</div>${v2section('精选专辑',A('albums','查看更多 ›'))}${v2cards([['月满江南','中国风精选 · 10 首',0],['花间琴语','古风抒情 · 8 首',1],['云岭行','山水意境 · 12 首',2],['壮歌天下','史诗战歌 · 10 首',4],['星河低语','治愈轻音乐 · 8 首',3]],'album')}${v2section('精选歌单',A('playlist','查看更多 ›'))}${v2cards([['知弦精选','50 首'],['学习专注','36 首'],['旅途随行','42 首'],['古风国韵','60 首'],['疗愈放松','40 首']],'playlist','z-glasscards')}${v2section('大家都在听')}${v2songlist([0,1,2,3,4,5])}</div>`}
function v2playlist(){return `<div class="z-playlist"><div class="z-section"><h1>我的歌单</h1><small>共 6 个歌单</small>${B('新建歌单','new-playlist','plus','z-outline')}${v2tabs(['▤','▦'],1,'listview')}</div><div class="z-playlist-grid">${[['我喜欢的音乐','收藏的心动旋律',0,'128 首'],['原创作品集','我的 AI 原创歌曲',1,'36 首'],['思乡吟','故乡 · 亲情 · 家国',2,'42 首'],['烽火长歌','战争 · 家国 · 壮怀',6,'28 首'],['山水长吟','自然 · 风景 · 游历',5,'50 首'],['情丝如弦','爱情 · 思念 · 守候',0,'31 首']].map(([t,d,i,n])=>`<article class="z-playlist-card"><div class="z-art">${v2img('related'+i)}<span class="z-cardbadge">▷ ${n}</span></div><div class="z-cardtext"><b>${t}</b><small>${d}</small>${B('','go:library','more','z-plain')}</div></article>`).join('')}</div></div>`}
const v2lyrics=['山外青山云水长','一曲弦歌寄思量','风过竹林闻旧梦','月照江心映故乡','高山流水知音在','不负人间一段情','千里相逢终有期','山水依旧伴君行'];
const v2playerControls=()=>`<div class="z-full-controls">${localAudio?`<small class="zx-full-local">本地试听：${esc(localAudio.name)} ${B('关闭试听','dismiss-player','close','z-plain')}</small>`:'<small class="zx-full-local">示例歌曲 · 尚未接入真实音源</small>'}<div class="z-full-progress">${v2wave(125,3)}<div><span id="time">${fmt(position)}</span><input id="seek" type="range" min="0" max="${audio.duration||272}" value="${position}" aria-label="播放进度"><span>${playerOpen&&Number.isFinite(audio.duration)?fmt(audio.duration):curLen()}</span></div></div><div class="z-transport">${B('','shuffle','sliders','z-plain')}${B('','prev','prev','z-plain')}${B('','toggle',playing?'pause':'play','z-play')}${B('','next','next','z-plain')}${B('','repeat','clock','z-plain')}${I('volume')}<input type="range" id="volume" min="0" max="100" value="${Math.round(audio.volume*100)}" aria-label="音量">${B('','go:studio','sliders','z-plain')}</div></div>`;
function v2player(night=false){let title=np?np.t:(song===0?'山水知音':tracks[song]),cover=np?np.art:'album'+albumOf(song),len=(np&&np.len)?np.len:lengths[song];let lyricsPanel=`<div class="z-lyric-lines">${v2lyrics.map((l,i)=>`<button data-action="vlyric:${i}" class="${i===4?'on':''}">${l}</button>`).join('')}</div>`;if(night)return `<div class="z-night"><div class="z-night-art"></div><div class="z-night-water"></div><div class="z-night-grid"><div><div class="z-vinyl-big ${playing?'spinning':''}">${v2img('vinyl-label')}<div class="z-tonearm"></div></div>${v2playerControls()}</div><section class="z-night-lyrics"><h1>${title} <em>原创</em></h1><p>知弦 AI 创作 · 古风抒情</p><div class="z-pill-actions">${B('喜欢','like:'+song,'heart','z-outline')}${B('分享','share','arrow','z-outline')}${B('下载','export','download','z-outline')}</div>${lyricsPanel}${v2tabs(['歌词','曲谱','创作信息'],0,'lyrics')}</section><aside class="z-night-info">${v2img(cover)}<h3>所属专辑 · 山水清音</h3>${[['歌曲时长',curLen()],['节奏(BPM)','76'],['调性','G 大调'],['风格','中国风 · 抒情'],['题材','山水 · 知音 · 人生']].map(x=>`<p>${x[0]} <span>${x[1]}</span></p>`).join('')}<hr><h3>相关歌曲</h3>${['高山流水','听松','云间鹤'].map((x,i)=>`<a class="z-side-list" href="#player" data-action="song:${i}"${songAttr(x,'related'+i,lengths[i])}>${v2img('related'+i)}<span>${x}<small>知弦AI</small></span></a>`).join('')}${B('经典播放器','go:player','music','z-outline')}</aside></div></div>`;return `<div class="z-fullplayer"><div class="z-player-top"><div class="z-album-large"><div class="z-disc ${playing?'spinning':''}"></div>${v2img(cover)}</div><section class="z-player-info"><h1>${title} <em>原创</em></h1><p>${I('user')} 知弦AI · 子期演唱 ›</p><p>${I('grid')} 专辑：山水知音</p><p>${I('music')} 风格：新国风 · 抒情</p><p>${I('wave')} 时长：${curLen()}</p><p><em>HD</em> 无损 48kHz（示意）</p><div class="z-player-actions">${[['喜欢','like:'+song,'heart'],['收藏专辑','new-playlist','plus'],['下载','export','download'],['更多','go:player-night','more']].map(x=>`<div>${B('',x[1],x[2],'z-mini')}<small>${x[0]}</small></div>`).join('')}</div></section><aside class="z-lyrics-panel">${v2tabs(['歌词','评论','详情','同专辑'],0,'lyrics')}${lyricsPanel}<div class="z-lyric-ornament">♧</div></aside>${v2playerControls()}</div><section class="z-related">${v2tabs(['播放列表 (12)','相关推荐','同专辑'],1,'related')}${v2cards(['故园春','云间行','月下盟','江雨','听松','归雁','雪山谣','荷风'].map((x,i)=>[x,'知弦AI',i]),'related','z-related-cards')}</section></div>`}
function v2searchPage(){let ids=tracks.map((_,i)=>i).filter(i=>!search||tracks[i].includes(search)||genres[i].includes(search));if(search==='高山流水')ids=[0];return `<div class="z-searchpage"><h1>搜索结果</h1><form id="v2searchmain" class="z-search-large">${I('search')}<input id="v2querymain" value="${esc(search)}" placeholder="搜索歌曲、风格、创作者"><button class="z-teal">搜索</button></form>${v2tabs(['全部','歌曲','歌单','专辑','创作者','用户'],0,'searchkind')}<div class="z-section"><h2>共找到 ${ids.length} 首歌曲</h2><small>本地示例数据</small></div>${v2songlist(ids)}</div>`}
function v2profile(){return `<div class="z-profile-content"><section class="z-profile-hero"><div class="z-profile-avatar">${v2img('profile-avatar')}</div><h1>${esc(zxUser?(zxUser.display_name||zxUser.username):'未登录')} <em>${zxUser?(zxUser.role==='admin'?'管理员':'知弦用户'):'访客'}</em></h1><p>${esc(zxUser?(zxUser.email||('账号 '+zxUser.username)):'登录后可管理作品、声音档案与创作记录')}</p><div class="z-profile-level">创作等级 Lv.5 <progress value="12480" max="20000"></progress><small>12,480 / 20,000</small></div></section><div class="z-profile-stats">${[['music','86','我的作品'],['heart','324','我的收藏'],['list','12','创建歌单'],['user','1.8万','获得播放']].map(x=>`<div>${I(x[0])}<b>${x[1]}</b><small>${x[2]}</small></div>`).join('')}</div><div class="z-profile-panels">${[[['favorites','我的收藏','heart'],['history','播放历史','clock'],['library','下载内容','download'],['playlist','我的歌单','list'],['projects','我的作品','folder']],[['profile','账号设置','settings'],['member','会员中心','lock'],['report','我的声音档案','wave'],['create','创作偏好','sliders'],['profile','关于知弦','music']]].map(items=>`<section>${v2nav(items)}</section>`).join('')}</div>${zxUser?B('退出登录','logout','user','z-outline'):B('登录 / 注册','login','user','z-outline')}<p class="z-demo-note">${zxUser?'账号数据由服务端会话提供':'未登录状态下仅可浏览公共内容'}</p></div>`}
function v2landing(){return `<div class="z-landing">${v2hero(true)}${v2features()}<div class="z-landing-steps"><h1>三步，创作一首属于你的歌</h1><div>${[['voice','mic','认识你的声音'],['create','pen','描述你的故事'],['plan','music','生成完整歌曲']].map((a,i)=>`<a href="#${a[0]}">${I(a[1])}<b>${i+1}　${a[2]}</b><small>${['音域测试 · 音色分析','选择题材 · 输入灵感','作词 · 作曲 · 编曲 · 演唱'][i]}</small></a>`).join('')}</div></div></div>`}
function v2create(){return `<div class="z-create-page"><div class="z-create-banner"><h1>AI 创作工坊</h1><p>你的灵感，我们为你谱成歌</p></div><div class="z-create-steps">${[['pen','创作主题','选择题材与风格'],['list','灵感描述','输入故事或关键词'],['mic','声音设置','使用你的声音或AI歌手'],['music','生成歌曲','获得完整作品']].map((x,i)=>`<div class="${i===0?'on':''}">${I(x[0])}<b>${x[1]}</b><small>${x[2]}</small></div>`).join('')}</div><section class="z-create-card"><div class="z-create-left"><h3>创作主题 <em>必填</em></h3><div class="z-create-themes">${['爱情','思乡','风景','战争','励志','赞美','自定义'].map(t=>`<button class="${state.theme===t?'on':''}" data-action="chip:theme:${t}">${t}</button>`).join('')}</div><h3>灵感描述 <em>必填</em></h3><textarea data-state="story" id="v2story" maxlength="500" placeholder="讲述你的故事、人物、场景和情感...">${esc(state.story)}</textarea><small class="z-charcount" id="v2count">${state.story.length}/500</small><div class="z-create-foot"><span>${I('wave')} 你的声音档案将用于个性化音乐适配</span>${A('report','查看声音档案 ›')}</div></div><div class="z-create-settings"><h3>风格与设置</h3>${field('音乐风格','style',['国风民谣','国风 · 抒情','流行','民谣','史诗交响','摇滚','R&B','纯音乐'])}${field('情感基调','mood',['温暖 · 怀念','深情 · 浪漫','悲壮 · 激昂','宁静 · 治愈','欢乐 · 轻快'])}${field('歌曲节奏','tempo',['中速 (70–90 BPM)','慢速 (50–70 BPM)','快速 (100–140 BPM)'])}${field('演唱方式','voice',['AI 歌手','本人录唱','授权音库'])}${field('创作模式','mode',['智能创作','专业创作','本地创作'])}<div class="z-create-buttons">${B('开始生成歌曲','go:plan','music','z-teal')}${B('与子期对话','go:create-chat','spark','z-outline')}</div><small>原型预览：生成能力待接入音乐模型。</small></div></section></div>`}
function v2compact(){return `<div class="z-compact">${v2hero()}${v2features()}${v2section('为你推荐',v2tabs(['推荐歌曲','热门专辑','精选歌单','新歌首发'],0,'recommend'))}${v2cards([['山河入梦','中国风 · 抒情',0],['归雁','思乡 · 民谣',1],['烽火长歌','战争 · 史诗',8],['月下清弦','古风 · 轻音乐',4],['春风如许','治愈 · 流行',9]])}<div class="z-landing-steps"><h1>三步，创作一首属于你的歌</h1><div>${[['voice','mic','认识你的声音'],['create','pen','描述你的故事'],['plan','music','生成完整歌曲']].map((a,i)=>`<a href="#${a[0]}">${I(a[1])}<b>${i+1}　${a[2]}</b><small>${['音域测试 · 音色分析','选择题材 · 输入灵感','作词 · 作曲 · 编曲 · 演唱'][i]}</small></a>`).join('')}</div></div></div>`}

const v2pages={create:v2create,'home-compact':v2compact,home:v2home,explore:v2explore,landing:v2landing,library:v2library,favorites:v2library,albums:v2library,history:v2library,discover:v2discover,playlist:v2playlist,player:()=>v2player(false),'player-night':()=>v2player(true),search:v2searchPage,profile:v2profile};
Object.assign(names,{'home-compact':'精简首页','create-chat':'子期创作对话',explore:'音乐发现',landing:'品牌首页',favorites:'我的收藏',albums:'我的专辑',history:'最近播放','player-night':'沉浸式播放器'});
function workbenchContent(){let nav=voiceRoutes.includes(page)?[['voice','声音实验室','mic'],['test','音域测试','wave'],['report','声音报告','chart'],['recommend','歌曲推荐','music']]:createRoutes.includes(page)||page==='studio'?[['create','创作工坊','music'],['create-chat','子期对话','spark'],['lyrics','AI作词','pen'],['compose','AI作曲','music'],['arrange','智能编曲','sliders'],['sing','AI演唱','mic'],['studio','音乐工作站','wave']]:[];return `<div class="zx-workbench ${voiceRoutes.includes(page)?'zx-voice-workbench':''}">${nav.length?`<nav class="zx-workbench-nav" aria-label="功能导航">${v2nav(nav,page)}</nav>`:''}<div class="zx-workbench-body">${renderers[page]()}</div></div>`}
function v2render(){let workbench=!v2pages[page];let showBar=playerOpen&&!page.startsWith('player');let dark=!['explore','search','profile','landing','library','favorites','albums','history'].includes(page);let side=page==='explore'?'light':['library','favorites','albums','history'].includes(page)?'library':page.startsWith('player')?'player':'normal';return `<div class="z-app z-${page} ${workbench?'z-workbench-shell':''} ${showBar?'has-player':'no-player'} ${dark?'z-dark':'z-light'}" data-song="${song%6}">${v2header()}${v2sidebar(side)}<main class="z-main">${workbench?workbenchContent():v2pages[page]()}</main>${showBar?v2bar():''}</div>`}

let zxAuthGatePrompted='';function render(){
/* 过渡期补丁（P0-01 迁移中）：正式 Vue 视图页面（布局层在 body 上标记
   data-zx-vue-page）不再由引擎渲染；且 Vue 初始渲染为异步，引擎启动时
   #app 可能尚未挂载 —— 两种情况都跳过并延迟重试一次。 */
const __zxSkip=()=>document.body.dataset.zxVuePage||!document.getElementById('app');
if(__zxSkip()){if(!render.__zxRetry){render.__zxRetry=true;setTimeout(()=>{render.__zxRetry=false;if(!__zxSkip())render()},32)}return}
if(typeof zxTipHide==='function')zxTipHide();if(typeof zxCloseAllSelects==='function')zxCloseAllSelects();page=location.hash.slice(1)||(document.body.dataset.defaultPage||'home');if(ZX_ALIAS[page])page=ZX_ALIAS[page];if(!names[page])page='home';const isAdmin=adminPages.includes(page),lvl=zxLevel(page);
if((lvl==='admin'&&(!zxUser||zxUser.role!=='admin'))||(lvl==='user'&&!zxUser)){
  const needAdmin=lvl==='admin',gt=needAdmin?'需要管理员权限':'请先登录';
  const gd=needAdmin?(zxUser?'当前账号不是管理员，无法访问运营后台。':'运营后台需要管理员账号登录。'):'「'+(names[page]||'该页面')+'」需要登录后才能使用。';
  const gb=needAdmin?(zxUser?B('返回首页','go-home','home','primary'):B('登录','login','user','primary')):(B('立即登录','login','user','primary')+B('返回首页','go-home','home','z-outline'));
  document.title=gt+' · 知弦';document.body.classList.remove('zx-reference');
  /* 未登录门禁：.z-app 是 display:grid 的完整客户端布局（header 行 + 侧栏列），孤立 .panel 会被压进首行/首列（实测约 190x46px），视觉上等同于空白页；改用块级容器撑满视口，保证提示始终可见，并直接弹出登录框。 */
  $('#app').innerHTML=`<div class="z-app" style="display:block;min-height:100vh;height:auto;overflow:auto;padding:0 16px;box-sizing:border-box"><section class="panel" style="max-width:560px;margin:12vh auto;text-align:center;padding:clamp(24px,4vh,44px)"><h2>${gt}</h2><p>${gd}</p><div class="row" style="justify-content:center;margin-top:1.2em;gap:.8em">${gb}</div><p style="margin:1em 0 0"><small>登录后即可继续使用；也可以先返回首页浏览公开内容。</small></p></section></div>`;if(!zxUser&&zxAuthGatePrompted!==page){zxAuthGatePrompted=page;const dlg=$('#dialog');if(dlg&&!dlg.open)zxAuthDialog('login');}
  return;
}
document.title=names[page]+' · 知弦';document.body.classList.toggle('zx-reference',!isAdmin);if(!isAdmin){const prior=$('.z-main');const same=prior?.closest('.z-app')?.dataset.route===page;const top=same?prior.scrollTop:0;$('#app').innerHTML=v2render();$('.z-app').dataset.route=page;$('.z-main').scrollTop=top;if(page==='voice'&&localAudio)previewAudio();return}$('#app').innerHTML=header()+`<div class="shell admin-shell">${sidebar(true)}<main class="workspace">${admin()}</main></div>`;}
function toast(t){$('.toast')?.remove();let el=document.createElement('div');el.className='toast';el.textContent=t;document.body.append(el);setTimeout(()=>el.remove(),2800)}
// 会话失效等需要立刻被看到的提示：定位到屏幕中上（样式在 login-modal.css 的 .toast-top）
function toastTop(t){$('.toast-top')?.remove();let el=document.createElement('div');el.className='toast toast-top';el.setAttribute('role','alert');el.textContent=t;document.body.append(el);setTimeout(()=>el.remove(),3600)}
function dialog(title,body){const d=$('#dialog');d.innerHTML=`<div class="row between"><h2>${title}</h2>${B('','close','close','ghost')}</div><div class="zx-dialog-body">${body}</div>`;d.showModal()}
function saveFile(name,data){const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type:'application/json'}));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
function previewAudio(){if(!localAudio||!$('#audioPreview'))return;$('#audioPreview').innerHTML=`<div class="zx-local-sample"><span>${I('music')} ${esc(localAudio.name||'本地录音')}</span>${B(playing?'暂停试听':'播放试听','toggle',playing?'pause':'play','primary')}</div>`}
function dismissPlayer(){audio.pause();if(Number.isFinite(audio.duration))audio.currentTime=0;playing=false;playerOpen=false;position=0;render()}
function setAudio(file){audio.pause();playing=false;playerOpen=false;position=0;if(localAudio)URL.revokeObjectURL(localAudio.url);localAudio={name:file.name,url:URL.createObjectURL(file)};audio.src=localAudio.url;render();toast('已载入本地音频；点击播放试听后显示底部播放器。')}
let audio=new Audio();audio.preload='metadata';
function syncAudioUI(){position=audio.currentTime||0;let t=$('#time');if(t)t.textContent=fmt(position);let d=$('#duration');if(d)d.textContent=Number.isFinite(audio.duration)?fmt(audio.duration):'--:--';let s=$('#seek');if(s){s.max=Number.isFinite(audio.duration)?audio.duration:0;s.value=position}}
audio.addEventListener('timeupdate',syncAudioUI);audio.addEventListener('loadedmetadata',syncAudioUI);audio.addEventListener('ended',()=>{playing=false;playerOpen=false;position=0;render()});
async function toggle(){if(!localAudio){toast('示例歌曲尚无音频。请到声音测评上传本地文件后试听。');return}if(playing){audio.pause();playing=false;render();return}try{await audio.play();playing=true;playerOpen=true;render()}catch{playing=false;playerOpen=false;render();toast('浏览器无法播放该音频格式。')}}
function tone(midi){try{audioCtx??=new (window.AudioContext||window.webkitAudioContext)();audioCtx.resume();let o=audioCtx.createOscillator(),g=audioCtx.createGain();o.type='sine';o.frequency.value=440*Math.pow(2,(midi-69)/12);g.gain.setValueAtTime(.13,audioCtx.currentTime);g.gain.exponentialRampToValueAtTime(.001,audioCtx.currentTime+.8);o.connect(g);g.connect(audioCtx.destination);o.start();o.stop(audioCtx.currentTime+.82)}catch{toast('当前浏览器不支持音频参考音。')}}
async function record(){
  if(recording&&recording.state==='recording'){recording.stop();toast('录音已结束');return}
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia||!window.MediaRecorder){toast('当前浏览器不支持网页录音，请改用上传 WAV');return}
  let stream;
  try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}
  catch{toast('无法访问麦克风，请检查浏览器权限或改用上传');return}
  recChunks=[];recording=new MediaRecorder(stream);
  recording.ondataavailable=e=>{if(e.data&&e.data.size)recChunks.push(e.data)};
  recording.onstop=async()=>{
    stream.getTracks().forEach(t=>t.stop());
    try{const dlg=$('#dialog');if(dlg&&dlg.open)dlg.close()}catch{}
    const blob=new Blob(recChunks,{type:(recording&&recording.mimeType)||'audio/webm'});
    recording=null;
    if(blob.size<2048){toast('录音过短，请至少唱 3 秒');return}
    zxVoiceBusy='正在把录音转换成 WAV…';zxVoiceErr='';zxVoiceProgress=0;render();
    let wav;
    try{wav=await zxToWav(blob)}
    catch{zxVoiceBusy='';toast('录音转码失败，请改用上传 WAV 文件');render();return}
    const stamp=new Date().toTimeString().slice(0,8).replace(/:/g,'');
    const file=new File([wav],'录音-'+stamp+'.wav',{type:'audio/wav'});
    setAudio(file);
    await zxUploadVoice(file);
  };
  recording.start();
  dialog('正在录音','<p>请进行一段舒适音区的清唱，建议 10–20 秒。</p><p><small>录音仅用于生成声音画像，不会用于模型训练或声音克隆。</small></p><br>'+B('停止录音','stop-record','mic','primary'));
}
document.addEventListener('click',async e=>{
// 导航链接门禁：<a href="#page"> 会在本委托后由浏览器默认行为改 URL，
// 必须在最外层拦截，未登录访问需登录页时阻止跳转，改为「先登录后跳转」。
const navEl=e.target.closest('a[href^="#"]');
if(navEl&&!navEl.hasAttribute('data-action')&&zxGateRoute(navEl.getAttribute('href'))){e.preventDefault();return}
let el=e.target.closest('[data-action]');if(!el)return;let raw=el.dataset.action,[a,b,...rest]=raw.split(':'),c=rest.join(':');if(el.tagName==='A')e.preventDefault();if(ZX_ACTION_NEEDS_LOGIN.has(a)&&zxGuardNeedLogin())return;if(a==='reco-topic'){zxRecoTopic=b;zxRecoData=null;zxRecoProfile='';zxVoiceErr='';render();return}
if(a==='range-hit'){const n=ZX_TEST_NOTES[Math.min(testIndex,ZX_TEST_NOTES.length-1)];if(!zxRangeHits.includes(n[0]))zxRangeHits.push(n[0]);toast('已记录 '+n[1]);render();return}
if(a==='range-reset'){zxRangeHits=[];render();return}
if(a==='range-submit'){zxSubmitRange();return}
if(a==='voice-upload'){zxVoicePickFile();return}
if(a==='voice-pick'){zxSetActiveVoice(b);toast('已切换当前声音画像');render();return}
if(a==='voice-del'){zxDeleteVoice(b);return}
if(a==='voice-del-ok'){zxDeleteVoiceConfirmed(b);return}
if(a==='vtab'){let list=el.closest('.z-tabs,.z-discover-cats,.z-themegrid');if(list){list.querySelectorAll('button').forEach(x=>x.classList.remove('on'));el.classList.add('on')}if(b==='librarynav'){location.hash=['library','favorites','playlist','albums','projects'][+c]}else if(b==='rank'||b==='recommend'||b==='discover'||b==='type'||b==='themefilter'||b==='sort'||b==='listview'||b==='searchkind'||b==='lyrics'||b==='related'){toast('已切换 '+el.textContent+' · 本地示例')}return}if(a==='vlyric'){el.parentElement.querySelectorAll('button').forEach(x=>x.classList.remove('on'));el.classList.add('on');return}if(a==='vrefresh'){let g=document.querySelector('.z-home-left .z-cards');if(g)g.append(g.firstElementChild);return}if(a==='shuffle'){np=null;song=(song+1+Math.floor(Math.random()*(tracks.length-1)))%tracks.length;render();return}if(a==='repeat'){audio.loop=!audio.loop;toast(audio.loop?'已开启单曲循环':'已关闭单曲循环');return}if(a==='share'){toast('示例作品暂不提供公开分享链接');return}if(a==='font'){
  if(b==='open'){zxFontPanelOpen(el)}else if(b==='close'){zxFontPanelClose()}else if(b==='pick'){zxFontApply(c);zxFontPanelClose();toast('已切换字体：'+zxFontName(c));render()}
  return
}
if(a==='go'){if(zxGateRoute(b))return;location.hash=b;return}if(a==='close'){if(recording?.state==='recording')recording.stop();$('#dialog').close();return}if(a==='song'){song=+b;np=el.dataset.title?{t:el.dataset.title,art:el.dataset.art,len:el.dataset.len}:null;location.hash='player';render();toast((np?np.t:tracks[song])+' · 示例曲目，真实音源待接入。');return}if(a==='prev'||a==='next'){np=null;song=(song+(a==='next'?1:tracks.length-1))%tracks.length;render();return}if(a==='dismiss-player'){dismissPlayer();return}if(a==='restart'){audio.currentTime=0;syncAudioUI();return}if(a==='toggle'){await toggle();return}if(a==='like'){let i=+b;liked.has(i)?liked.delete(i):liked.add(i);toast(liked.has(i)?'已加入收藏':'已取消收藏');render();return}if(a==='chip'){if(['theme','mode','style'].includes(b)){state[b]=c;render()}else{el.parentElement.querySelectorAll('button').forEach(x=>x.classList.remove('selected'));el.classList.add('selected');if(['filter','discover','library'].includes(b)){let ids=tracks.map((_,i)=>i).filter(i=>c==='全部'||c==='热门推荐'||genres[i].includes(c)||c==='中国风'&&genres[i].includes('国风')||c==='思乡怀旧'&&genres[i].includes('思乡')||c==='收藏'&&liked.has(i));let target=document.querySelector('.song-table tbody');if(target)target.innerHTML=ids.map(i=>`<tr><td>${tracks[i]}</td><td>${genres[i]}</td><td>知弦 · 示例</td><td>${lengths[i]}</td><td>${B('查看','song:'+i,'play')}</td></tr>`).join('')||'<tr><td colspan="5">暂无匹配示例</td></tr>'}}return}if(a==='upload'){let f=$('#audioFile');if(!f){f=document.createElement('input');f.type='file';f.accept='audio/*';f.hidden=true;f.id='audioFile';document.body.append(f)}f.click();return}if(a==='record'){record();return}if(a==='stop-record'){if(recording?.state==='recording')recording.stop();$('#dialog').close();return}if(a==='note'){let i=+b;tone(36+12*Math.floor(i/7)+[0,2,4,5,7,9,11][i%7]);return}if(a==='test-tone'){tone((ZX_TEST_NOTES[Math.min(testIndex,ZX_TEST_NOTES.length-1)]||[48])[0]);return}if(a==='test-next'){if(testIndex<ZX_TEST_NOTES.length-1){testIndex++;render()}else toast('已经是最高音；可以提交结果或清空重测');return}if(a==='chat'){let t=$('#chatInput').value.trim();if(t){chatMessages.push(t);state.story=t;render()}return}if(a==='reset-chat'){chatMessages=[];render();return}if(a==='insert-section'){let t=$('#lyricEditor');t.value+='\n\n['+b+']\n';lyrics=t.value;t.focus();return}if(a==='save-lyrics'){lyrics=$('#lyricEditor').value;try{localStorage.setItem('zx-lyrics',lyrics);toast('歌词草稿已保存在本地')}catch{toast('当前浏览器禁止本地存储；请复制歌词或导出配置')};return}if(a==='choose-voice'){state.voice=b;render();return}if(a==='mute'){el.classList.toggle('primary');$('#lane'+b).classList.toggle('mute');return}if(a==='solo'){let active=el.classList.toggle('primary');trackNames.forEach((_,i)=>$('#lane'+i).classList.toggle('mute',active&&i!==+b));return}if(a==='clip'){selectedClip=trackNames[+b];document.querySelectorAll('.clip').forEach(x=>x.style.outline='');el.style.outline='2px solid #ffdb9f';toast('已选中 '+selectedClip+' 音轨');return}if(a==='save-project'){try{localStorage.setItem('zx-project',JSON.stringify({state,lyrics,selectedClip}));toast('工程配置已保存至本地')}catch{toast('本地存储不可用，请导出工程配置')};return}if(a==='export-project'){saveFile('知弦_工程配置.json',JSON.stringify({state,lyrics,selectedClip,prototype:true},null,2));return}if(a==='search-dialog'){dialog('搜索音乐','<input id="searchInput" placeholder="输入歌名或风格">'+B('搜索','do-search','search','primary'));return}if(a==='do-search'){search=$('#searchInput')?.value.trim()||'';$('#dialog').close();location.hash='search';render();return}if(a==='intro'){dialog('欢迎来到知弦','<p>从声音测试到故事灵感、创作方案、作词、作曲、编曲、演唱和多轨制作。</p><br>'+B('体验创作流程','intro-start','arrow','primary'));return}if(a==='intro-start'){$('#dialog').close();location.hash='create';return}if(a==='new-playlist'){dialog('新建歌单','<input id="playlistName" placeholder="歌单名称">'+B('保存','playlist-save','check','primary'));return}if(a==='playlist-save'){let n=$('#playlistName').value.trim();if(n){try{localStorage.setItem('zx-playlist',n)}catch{}$('#dialog').close();toast('已保存本地歌单名称：'+n)}return}if(a==='go-home'){location.hash='home';return}if(a==='login'){if(zxUser){toast('已登录：'+(zxUser.display_name||zxUser.username));return}zxAuthDialog('login');return}if(a==='auth-switch'){zxAuthDialog(el.dataset.mode==='register'?'register':'login');return}if(a==='logout'){zxLogout();return}if(a==='profile-go'){$('#dialog').close();location.hash='profile';return}if(a==='notifications'){dialog('消息通知','<p>暂无通知（原型）。</p>');return}if(a==='admin-edit'){dialog('管理配置','<div class="field"><label>配置名称</label><input placeholder="输入名称"></div><div class="field"><label>备注</label><textarea placeholder="配置说明"></textarea></div>'+notice('不连接实际后台，不提交服务器。')+B('关闭','close','check'));return}toast(({export:'真实音频导出需要音乐引擎；可在工作站导出配置 JSON。','ai-demo':'已记录界面操作；实际 AI 模型尚未接入。','member-demo':'正式套餐与权益待运营确认。','profile-demo':'账号服务尚未接入。'})[a]||'此操作为原型展示。')});
document.addEventListener('submit',e=>{if(e.target.id==='zxAuthForm'){e.preventDefault();zxSubmitAuth(e.target);return}if(['v2search','v2searchmain'].includes(e.target.id)){e.preventDefault();search=(e.target.querySelector('input')?.value||'').trim();location.hash='search';render()}});document.addEventListener('input',e=>{let x=e.target;if(x.dataset.state)state[x.dataset.state]=x.value;if(x.id==='v2story'&&$('#v2count'))$('#v2count').textContent=x.value.length+'/500';if(x.id==='lyricEditor')lyrics=x.value;if(x.id==='volume')audio.volume=x.value/100;if(x.id==='seek'&&localAudio){position=Number(x.value);if(Number.isFinite(audio.duration))audio.currentTime=Math.min(position,audio.duration)}if(x.hasAttribute('data-db'))x.nextElementSibling.textContent=x.value+'.0 dB';if(x.id==='adminFilter')document.querySelectorAll('#adminTable tbody tr').forEach(r=>r.hidden=!r.textContent.includes(x.value))});document.addEventListener('change',e=>{if(e.target.id==='audioFile'&&e.target.files[0])setAudio(e.target.files[0])});document.addEventListener('dragover',e=>{if(e.target.closest('#drop'))e.preventDefault()});document.addEventListener('drop',e=>{if(e.target.closest('#drop')){e.preventDefault();let f=e.dataTransfer.files[0];if(!f)return;if(page==='voice'||page==='report'){zxUploadVoice(f)}else if(f.type.startsWith('audio/'))setAudio(f);else toast('请选择音频文件')}});try{let project=JSON.parse(localStorage.getItem('zx-project')||'null');if(project){Object.assign(state,project.state);lyrics=project.lyrics||lyrics;selectedClip=project.selectedClip||''}let l=localStorage.getItem('zx-lyrics');if(l)lyrics=l}catch{}/* ===== 统一控件交互：自绘下拉 + 提示气泡 ===== */
const zxSelectBtn=sel=>sel.querySelector('.z-select-btn');
const zxIsOpen=sel=>sel.classList.contains('open');
function zxCloseSelect(sel){sel.classList.remove('open','up');const b=zxSelectBtn(sel);if(b)b.setAttribute('aria-expanded','false');const h=sel.querySelector('.z-select-opt.is-hover');if(h)h.classList.remove('is-hover')}
function zxCloseAllSelects(except){document.querySelectorAll('.z-select.open').forEach(s=>{if(s!==except)zxCloseSelect(s)})}
function zxOpenSelect(sel){
  zxCloseAllSelects(sel);
  const btn=zxSelectBtn(sel),menu=sel.querySelector('.z-select-menu');
  if(!btn||!menu)return;
  const r=btn.getBoundingClientRect(),gap=6;
  menu.style.width=Math.round(r.width)+'px';
  menu.style.left=Math.round(r.left)+'px';
  menu.style.top=Math.round(r.bottom+gap)+'px';
  sel.classList.remove('up');
  sel.classList.add('open');
  btn.setAttribute('aria-expanded','true');
  const mh=menu.offsetHeight||240;
  if(r.bottom+gap+mh>window.innerHeight-8&&r.top-gap-mh>8){
    menu.style.top=Math.round(r.top-gap-mh)+'px';
    sel.classList.add('up');
  }
  const on=sel.querySelector('.z-select-opt[aria-selected="true"]');
  if(on){on.classList.add('is-hover');on.scrollIntoView({block:'nearest'})}
}
document.addEventListener('click',e=>{
  const opt=e.target.closest('.z-select-opt');
  if(opt){
    const sel=opt.closest('.z-select'),btn=zxSelectBtn(sel),val=opt.dataset.val||opt.textContent.trim();
    const span=btn&&btn.querySelector('span');
    if(span)span.textContent=val;
    sel.querySelectorAll('.z-select-opt').forEach(o=>{o.setAttribute('aria-selected',o===opt?'true':'false');o.classList.remove('is-hover')});
    const nm=sel.dataset.name;
    if(nm&&nm.indexOf('__')!==0)state[nm]=val;
    zxCloseSelect(sel);
    if(nm==='__sort')toast('已按「'+val+'」排序 · 本地示例');
    e.preventDefault();
    return;
  }
  const btn=e.target.closest('.z-select-btn');
  if(btn){
    const sel=btn.closest('.z-select');
    if(zxIsOpen(sel))zxCloseSelect(sel);else zxOpenSelect(sel);
    e.preventDefault();
    return;
  }
  if(!e.target.closest('.z-select'))zxCloseAllSelects();
},true);
document.addEventListener('keydown',e=>{
  const sel=e.target.closest&&e.target.closest('.z-select');
  if(!sel){
    if(e.key==='Escape'&&document.querySelector('.z-select.open'))zxCloseAllSelects();
    return;
  }
  const btn=zxSelectBtn(sel);
  const opts=[].slice.call(sel.querySelectorAll('.z-select-opt'));
  const cur=sel.querySelector('.z-select-opt.is-hover')||sel.querySelector('.z-select-opt[aria-selected="true"]');
  if(e.key==='Escape'){
    if(zxIsOpen(sel)){zxCloseSelect(sel);if(btn)btn.focus();e.preventDefault()}
    return;
  }
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
    e.preventDefault();
    if(!zxIsOpen(sel)){zxOpenSelect(sel);return}
    let i=opts.indexOf(cur);
    i=e.key==='ArrowDown'?Math.min(opts.length-1,i+1):Math.max(0,i-1);
    opts.forEach(o=>o.classList.remove('is-hover'));
    if(opts[i]){opts[i].classList.add('is-hover');opts[i].scrollIntoView({block:'nearest'})}
    return;
  }
  if(e.key==='Enter'||e.key===' '){
    e.preventDefault();
    if(zxIsOpen(sel)){if(cur&&cur.classList.contains('z-select-opt'))cur.click();else zxCloseSelect(sel)}
    else zxOpenSelect(sel);
  }
});

var zxTipEl=null;
function zxTipShow(el){
  const text=(el.getAttribute('data-tip')||'').trim();
  if(!text)return;
  if(!zxTipEl){zxTipEl=document.createElement('div');zxTipEl.id='zx-tip';document.body.appendChild(zxTipEl)}
  if(zxTipEl.textContent!==text)zxTipEl.textContent=text;
  const r=el.getBoundingClientRect();
  if(!r.width&&!r.height)return;
  zxTipEl.className='';
  zxTipEl.style.left='-9999px';zxTipEl.style.top='0px';
  zxTipEl.classList.add('is-open');
  const tw=zxTipEl.offsetWidth,th=zxTipEl.offsetHeight;
  let x=r.left+r.width/2-tw/2;
  x=Math.max(8,Math.min(x,window.innerWidth-tw-8));
  let y=r.top-th-10,below=false;
  if(y<8){y=r.bottom+10;below=true}
  if(y+th>window.innerHeight-8)y=Math.max(8,window.innerHeight-th-8);
  zxTipEl.style.left=Math.round(x)+'px';
  zxTipEl.style.top=Math.round(y)+'px';
  if(below)zxTipEl.classList.add('below');
}
function zxTipHide(){if(zxTipEl)zxTipEl.classList.remove('is-open')}
document.addEventListener('mouseover',e=>{
  const el=e.target.closest&&e.target.closest('[data-tip]');
  if(el)zxTipShow(el);
});
document.addEventListener('mouseout',e=>{
  const el=e.target.closest&&e.target.closest('[data-tip]');
  if(!el)return;
  const to=e.relatedTarget;
  if(to&&el.contains(to))return;
  zxTipHide();
});
document.addEventListener('focusin',e=>{const el=e.target.closest&&e.target.closest('[data-tip]');if(el)zxTipShow(el)});
document.addEventListener('focusout',()=>zxTipHide());
window.addEventListener('scroll',()=>{zxTipHide();zxCloseAllSelects()},true);
window.addEventListener('resize',()=>{zxTipHide();zxCloseAllSelects()});
window.addEventListener('hashchange',()=>{zxAuthGatePrompted='';$('#dialog').close();render();scrollTo(0,0)});render();zxFontBoot();zxBootstrapAuth();

function zxOnlineFonts(){if(document.getElementById('zx-online-fonts'))return;const l=document.createElement('link');l.id='zx-online-fonts';l.rel='stylesheet';l.href='https://fonts.googleapis.com/css2?family=Ma+Shan+Zheng&family=Noto+Serif+SC:wght@400;600;700&display=swap';l.onerror=()=>{l.remove();toast('在线字体暂不可用，已继续使用本机中文字体')};document.head.appendChild(l)}


// ===== Vue <-> 引擎 状态桥接（派生追加，勿删） =====
window.__ZX_ENGINE__ = {
  render,
  zxApi,
  zxSaveSession,
  zxClearSession,
  zxBootstrapAuth,
  getState: () => ({ page, song, playing, playerOpen, zxUser, search, liked: [...liked] }),
  setUser: (u) => { zxUser = u; render(); },
};

}
