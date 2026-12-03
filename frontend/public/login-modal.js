/* 知弦登录弹窗 —— 1:1 复刻自 design/页面/zhixian_login_modal/modal.js
 * 差异仅限：logoUrl 默认指向本站资源；错误位展示后端真实原因（不再吞成通用文案）；
 * onLogin/onRegister 由引擎注入真实认证调用；注册模式补齐「邮箱（选填）」与
 * 「确认密码」两个字段（登录态隐藏，视觉与原型保持一致）。DOM 结构与交互逐字保留。 */
(function(){
const scriptBase = document.currentScript?.src || document.baseURI;
const icon = (path) => `<svg class="zx-auth-icon" viewBox="0 0 24 24" aria-hidden="true">${path}</svg>`;
const user = icon('<circle cx="12" cy="8" r="3.5"/><path d="M4.5 20v-2a5 5 0 0 1 5-5h5a5 5 0 0 1 5 5v2"/>');
const lock = icon('<rect x="5" y="10" width="14" height="11" rx="2.5"/><path d="M8 10V7a4 4 0 0 1 8 0v3m-4 5v2"/>');
const mail = icon('<rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="m3.5 6.5 8.5 6 8.5-6"/>');
const eye = icon('<path d="M2 12s3.7-6 10-6 10 6 10 6-3.7 6-10 6-10-6-10-6Z"/><circle cx="12" cy="12" r="2.6"/>');
const eyeOff = icon('<path d="M3 3l18 18M10 6.2C16 5 21 12 21 12a18 18 0 0 1-3 3.4M14 17.7C8 19 3 12 3 12a18 18 0 0 1 3.1-3.7"/>');
const note = icon('<path d="M9 17V5l11-2v12M9 9l11-2"/><ellipse cx="6" cy="18" rx="3" ry="2.5"/><ellipse cx="17" cy="16" rx="3" ry="2.5"/>');
window.createZhixianAuth = function(options={}) {
 const dialog=document.createElement('dialog'); dialog.className='zx-auth';
 const id='zx-auth-'+Math.random().toString(36).slice(2,9);dialog.setAttribute('aria-labelledby',id);
 const logo=options.logoUrl||new URL('/assets/login-logo.png',scriptBase).href;
 dialog.innerHTML=`<header class="zx-auth-head"><img class="zx-auth-brand" alt="知弦 · 高山流水" src="${logo}"><h2 id="${id}" class="zx-auth-title">登录知弦</h2><p class="zx-auth-sub">闻弦知意，为你成歌。</p><button type="button" class="zx-auth-close" aria-label="关闭登录弹窗"><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg></button><svg class="zx-auth-wave" viewBox="0 0 480 23" preserveAspectRatio="none" aria-hidden="true"><path d="M0 17Q100 -4 202 14T480 8V23H0Z" fill="#fcfbf4"/><path d="M0 13Q100 -8 202 10T480 4" fill="none" stroke="#e9d29c" stroke-opacity=".8"/><path d="M0 9Q100 -12 202 6T480 0" fill="none" stroke="#e9d29c" stroke-opacity=".35"/></svg></header><form class="zx-auth-body" novalidate><label class="zx-auth-field"><span class="zx-auth-label">用户名</span><span class="zx-auth-control">${user}<input name="username" type="text" autocomplete="username" required minlength="2" maxlength="64" placeholder="请输入用户名（2–64 个字符）"></span></label><label class="zx-auth-field" data-register-only hidden><span class="zx-auth-label">邮箱（选填）</span><span class="zx-auth-control">${mail}<input name="email" type="email" autocomplete="email" placeholder="用于找回账号（选填）"></span></label><label class="zx-auth-field"><span class="zx-auth-label">密码</span><span class="zx-auth-control">${lock}<input name="password" type="password" autocomplete="current-password" required minlength="6" placeholder="请输入密码（至少 6 位）"><button class="zx-auth-eye" type="button" aria-label="显示密码" aria-pressed="false">${eye}</button></span></label><label class="zx-auth-field" data-register-only hidden><span class="zx-auth-label">确认密码</span><span class="zx-auth-control">${lock}<input name="password2" type="password" autocomplete="new-password" minlength="6" placeholder="请再输入一次密码"></span></label><p class="zx-auth-error" role="status" aria-live="polite"></p><button class="zx-auth-submit" type="submit">${note}<span>登 录</span></button><div class="zx-auth-footer"><span>没有账号？</span><button type="button" class="zx-auth-switch">去注册</button></div><div class="zx-auth-note" aria-hidden="true">以声会友 · 高山流水</div></form>`;
 document.body.append(dialog);
 const q=s=>dialog.querySelector(s), qa=s=>Array.from(dialog.querySelectorAll(s)), form=q('form'), username=form.elements.username, password=form.elements.password, email=form.elements.email, password2=form.elements.password2, error=q('.zx-auth-error'), submit=q('.zx-auth-submit'), toggle=q('.zx-auth-eye'); let mode='login',busy=false, opener=null;
 function resetEye(){password.type='password';toggle.innerHTML=eye;toggle.setAttribute('aria-pressed','false');toggle.setAttribute('aria-label','显示密码')}
 function setMode(next){
  mode=next;const reg=mode==='register';
  q('.zx-auth-title').textContent=reg?'注册知弦':'登录知弦';
  submit.querySelector('span').textContent=reg?'注 册':'登 录';
  q('.zx-auth-footer span').textContent=reg?'已有账号？':'没有账号？';
  q('.zx-auth-switch').textContent=reg?'去登录':'去注册';
  qa('[data-register-only]').forEach(el=>{el.hidden=!reg});
  username.autocomplete=reg?'username':'username';
  password.autocomplete=reg?'new-password':'current-password';
  password.value='';email.value='';password2.value='';resetEye();error.textContent='';
 }
 function open(next='login'){if(dialog.open)return;opener=document.activeElement;setMode(next);dialog.showModal();username.focus({preventScroll:true})}
 function close(){if(dialog.open)dialog.close()}
 q('.zx-auth-close').addEventListener('click',close);
 dialog.addEventListener('cancel',e=>{e.preventDefault();close()});
 dialog.addEventListener('click',e=>{if(e.target!==dialog)return;const r=dialog.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)close()});
 dialog.addEventListener('close',()=>{form.reset();resetEye();error.textContent='';if(opener?.isConnected)opener.focus()});
 q('.zx-auth-switch').addEventListener('click',()=>{if(!busy)setMode(mode==='login'?'register':'login')});
 toggle.addEventListener('click',()=>{const visible=password.type==='password';password.type=visible?'text':'password';toggle.innerHTML=visible?eyeOff:eye;toggle.setAttribute('aria-pressed',String(visible));toggle.setAttribute('aria-label',visible?'隐藏密码':'显示密码')});
 form.addEventListener('input',()=>error.textContent='');
 form.addEventListener('submit',async e=>{
  e.preventDefault();if(busy)return;
  const name=username.value.trim();
  if(name.length<2||name.length>64){error.textContent='请输入 2–64 个字符的用户名。';username.focus();return}
  if(password.value.length<6){error.textContent='密码至少需要 6 个字符。';password.focus();return}
  const payload={username:name,password:password.value};
  if(mode==='register'){
   const mailValue=email.value.trim();
   if(mailValue && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(mailValue)){error.textContent='邮箱格式不正确，请检查或留空。';email.focus();return}
   if(password2.value!==password.value){error.textContent='两次输入的密码不一致。';password2.focus();return}
   if(mailValue)payload.email=mailValue;
  }
  const callback=mode==='login'?options.onLogin:options.onRegister;
  if(typeof callback!=='function'){error.textContent='认证服务未就绪，请刷新页面后重试。';return}
  busy=true;submit.disabled=true;
  try{await callback(payload);close()}
  catch(err){if(dialog.open)error.textContent=(err&&err.message)||'操作未完成，请核对信息后重试。'}
  finally{busy=false;submit.disabled=false}
 });
 return {open,close,element:dialog,destroy(){close();dialog.remove()}};
};
})();
