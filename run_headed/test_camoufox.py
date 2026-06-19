from camoufox.sync_api import Camoufox
print('OK')
with Camoufox(headless=True) as b:
    p = b.new_page()
    p.goto('https://httpbin.org/ip')
    print(p.title())
    print('SUCCESS')
