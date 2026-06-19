"""Quick test for Outlook email helper"""
import sys
sys.path.insert(0, '.')
from run_headed.outlook_email import OutlookEmailHelper, _load_all_outlook_emails

accounts = _load_all_outlook_emails()
print(f'Total accounts: {len(accounts)}')
for a in accounts[:3]:
    print(f'  {a["email"]}')

h = OutlookEmailHelper()
email = h.get_next_email()
print(f'Got email: {email}')
print(f'Token valid: {"YES" if h._access_token else "NO"}')

# Try reading inbox
from run_headed.outlook_email import _read_inbox_messages
msgs = _read_inbox_messages(h._access_token, top=3)
print(f'Inbox messages: {len(msgs)}')
for m in msgs:
    print(f'  Subject: {m.get("subject", "")[:60]}')
