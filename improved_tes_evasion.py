
# 🔧 改进的 TES 规避策略

def random_human_delay():
    """模拟真实用户的随机延迟"""
    # 真实用户的犹豫时间：2-8秒
    return random.uniform(2.0, 8.0)

def improved_browser_data_generation():
    """改进的 browserData 生成"""
    # 1. 增加更多随机性
    base_time = random.randint(3000, 15000)  # 3-15秒
    
    # 2. 模拟不同用户行为模式
    user_type = random.choice(['fast', 'normal', 'slow'])
    if user_type == 'fast':
        time_spent = base_time * 0.7
    elif user_type == 'slow':
        time_spent = base_time * 1.5
    else:
        time_spent = base_time
    
    # 3. 添加环境噪声
    noise = random.randint(-500, 500)
    time_spent = max(1000, time_spent + noise)
    
    return str(int(time_spent))

def enhanced_fingerprint_generation():
    """增强的指纹生成"""
    # 1. 添加更多随机因子
    random_factors = [
        random.random(),
        time.time(),
        os.getpid(),
        random.randint(0, 1000000)
    ]
    
    # 2. 模拟不同浏览器
    browser_types = ['chrome', 'firefox', 'safari', 'edge']
    selected_browser = random.choice(browser_types)
    
    # 3. 生成更复杂的指纹
    base_fingerprint = gen_fwcim(loc_url, ubid_main, canvas_hash)
    
    # 4. 添加浏览器特定特征
    if selected_browser == 'chrome':
        base_fingerprint += ":chrome"
    elif selected_browser == 'firefox':
        base_fingerprint += ":firefox"
    
    return base_fingerprint
