import os


class Config:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Database
    DATABASE_PATH = os.environ.get("BIDDING_DB_PATH", os.path.join(BASE_DIR, "data", "bidding.db"))
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{DATABASE_PATH}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Scraper
    SCRAPER_DELAY_MIN = float(os.environ.get("SCRAPER_DELAY_MIN", "3.0"))
    SCRAPER_DELAY_MAX = float(os.environ.get("SCRAPER_DELAY_MAX", "8.0"))
    SCRAPER_MAX_PAGES = int(os.environ.get("SCRAPER_MAX_PAGES", "3"))
    SCRAPER_TIMEOUT = int(os.environ.get("SCRAPER_TIMEOUT", "30"))

    # Fallback API
    FALLBACK_API_KEY = os.environ.get("BIDDING_API_KEY", None)
    FALLBACK_API_ENABLED = bool(FALLBACK_API_KEY)

    # Email
    SMTP_HOST = os.environ.get("BIDDING_SMTP_HOST", "smtp.qq.com")
    SMTP_PORT = int(os.environ.get("BIDDING_SMTP_PORT", "465"))
    SMTP_USER = os.environ.get("BIDDING_SMTP_USER", "1657488668@qq.com")
    SMTP_PASS = os.environ.get("BIDDING_SMTP_PASS", "caarhjmbehiccjgg")
    EMAIL_TO = os.environ.get("BIDDING_EMAIL_TO", "1657488668@qq.com")

    # AI (optional LLM integration for project analysis)
    AI_API_URL = os.environ.get("BIDDING_AI_API_URL", "")
    AI_API_KEY = os.environ.get("BIDDING_AI_API_KEY", "")
    AI_MODEL = os.environ.get("BIDDING_AI_MODEL", "deepseek-chat")
    AI_ENABLED = bool(AI_API_URL and AI_API_KEY)

    # Web
    SECRET_KEY = os.environ.get("BIDDING_SECRET_KEY", "bidding-aggregator-secret-change-me")
    WEB_HOST = os.environ.get("BIDDING_WEB_HOST", "127.0.0.1")
    WEB_PORT = int(os.environ.get("BIDDING_WEB_PORT", "5000"))
    WEB_USERNAME = os.environ.get("BIDDING_WEB_USER", "admin")
    WEB_PASSWORD = os.environ.get("BIDDING_WEB_PASS", "admin")

    # Keywords — Tier 1: IT/internet equipment & infrastructure (3 points)
    TIER1_KEYWORDS = [
        "互联网设备", "网络设备", "IT设备", "信息化设备",
        "计算机设备", "服务器", "交换机", "路由器", "防火墙",
        "存储设备", "网络安全", "通信设备", "传输设备",
        "无线设备", "5G设备", "基站设备", "机房设备",
        "网络交换机", "负载均衡", "磁盘阵列", "GPU服务器",
        "VPN设备", "入侵检测", "堡垒机", "网闸",
        "光纤交换机", "波分设备", "OTN设备", "SDN",
        "电脑", "台式机", "笔记本", "平板电脑",
        "打印机", "复印机", "扫描仪", "投影仪",
        "LED显示屏", "LCD屏", "大屏幕", "UPS电源",
        "不间断电源", "精密空调", "门禁系统", "一卡通",
        "杀毒软件", "防病毒", "网管系统",
    ]

    # Tier 2: IT/internet services, software, platforms (1 point)
    TIER2_KEYWORDS = [
        "互联网平台", "互联网服务", "云计算", "云平台",
        "数据中心", "网络建设", "信息系统", "软件开发",
        "网站建设", "智慧城市", "互联网", "信息化",
        "通信服务", "IT外包", "技术支持", "运维服务",
        "5G", "无线网络", "视频监控",
        "数据接口", "数据服务", "专线", "光缆",
        "带宽", "IDC", "CDN", "物联网", "人工智能",
        "大数据", "区块链", "数字孪生", "云桌面",
        "容灾备份", "等保测评", "安全服务", "网络改造",
        "系统集成", "数字化", "信息平台", "OA系统",
        "ERP", "CRM", "数据库", "中间件",
        "云主机", "云存储", "虚拟化", "超融合",
        "网络优化", "综合布线", "弱电工程", "智能化",
        "数智", "智慧园区", "智慧交通", "智慧医疗",
        "智慧教育", "智慧政务", "智慧安防",
        "会议系统", "视频会议", "多媒体", "无纸化",
        "信息安全", "等级保护", "软件正版化",
        "局域网", "无线覆盖", "WIFI",
        "ICT", "IT运维", "信息发布",
        "呼叫中心", "客服系统", "短信平台",
        "域名", "DNS", "操作系统",
        "自助终端", "排队叫号", "备份一体机",
        "办公软件", "正版化",
    ]

    # Tier 3: exclusion keywords (discard if matched without any Tier 1)
    EXCLUDE_KEYWORDS = [
        "互联网+政务", "互联网+医疗", "互联网医院",
        "互联网+教育", "互联网+旅游", "互联网+农业",
    ]
