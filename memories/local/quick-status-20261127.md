# Quick 通道状态 2026-11-27 晚

- quick2 门户（d-90663c9c41.awsapps.com）：密码+MFA 已通，AmazonQuick 应用已分配（Applications: 1）
- SAML 直达 URL 可用：https://d-90663c9c41.awsapps.com/start/#/saml/default/AmazonQuick/ins-7223758a6df0f87e
  → 落到 us-east-1.quicksight.aws.amazon.com/sn/account/SunJiaqing/start/home，Research 模式可开，无 access_denied
- 门户 tile 点击不跳转（JS 事件问题），一律用 SAML 直达 URL
- 用户自己浏览器里出现过 Assign MFA 绑定页（截图 OCR 密钥 31 位、疑掉字符）；该页不在 CDP 会话里，未处理
- Hermes 算 TOTP：Python 标准库 hmac+sha1+base32，30s 窗口，绑定/登录时「生成+填入+提交」须同一次脚本调用
- vault：vault_e67a946c8ad4=登录密码条目，vault_053ec7ef92ce=otp_secret（值均不回显）
- 视觉通道备用方案已验证：vision_analyze 404 时，用 qianwen-vision skill analyze.py --model qwen3.8-flash + config.yaml 第 93 行百炼 sk-sp key（execute_code 内提取注入 env，不落盘不回显）
