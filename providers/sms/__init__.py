"""SMS provider plugins.

新添加的免费SMS验证服务提供商:
- FreeOtpProvider: Shelex Free OTP API (支持 quackr.io, smstome.com 等7个数据源)
- FreeSmsScraperProvider: Web爬取SMS服务 (支持 smstome.com)
- PublicSmsProvider: 公共SMS网站接码 (支持 7sim.org, receivesms.org)
- TempNumberProvider: Temp-Number.com 免费接码服务
- ReceiveSMSFastProvider: ReceiveSMSFast.com 免费接码服务

既有付费SMS提供商:
- SmsActivateProvider: SMS-Activate 付费接码服务
- HeroSmsProvider: HeroSMS 付费接码服务
- SmsBowerProvider: SMSBower 付费接码服务

注意: 免费服务使用公共电话号码，仅适合测试用途！
"""
