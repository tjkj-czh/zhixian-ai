# 知弦登录弹窗

不是独立登录页面。index.html 仅用于预览弹窗与原网站风格的融合，实际集成不需要复制预览背景或页面。

## 使用
解压后直接打开 index.html。所有资源本地化，无需联网。modal.css / modal.js 为独立、带命名空间的弹窗组件，assets 为原品牌 Logo 和山水美术素材。

在现有页面引入 modal.css、modal.js（保持 assets 相对路径），用 createZhixianAuth({onLogin, onRegister}) 创建实例。原登录按钮调用 auth.open()，关闭用 auth.close()。原注册入口可调用 auth.open('register')。回调接收 {username,password}，调用项目现有认证 API；成功时 resolve，失败时 throw。示例未接入认证接口，不会发送或存储任何账号密码。用户名 2–64 个字符、密码至少 6 位沿用原截图，服务器端仍须执行自己的校验。注册仅为同样字段的 UI 示例，可按真实后端契约调整。

原页面的导航、播放器及其他布局不需要修改。原生 dialog 支持模态焦点、Esc、关闭按钮、遮罩点击关闭；适配窄屏，短窗口可滚动。无外部字体文件、无外部库。
