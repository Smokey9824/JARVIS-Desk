from types import SimpleNamespace
from jarvis.system.mail_watch import MailWatcher


def test_native_watch_baseline_new_flags_and_no_duplicates():
    s=SimpleNamespace(email_watch=True,pc_control=True,imap_host='imap.example.com',imap_user='me',imap_folder='INBOX')
    messages=[{'id':'1','subject':'Old','from':'a','indicators':['old clue']}]
    notices=[];logs=[]
    w=MailWatcher(lambda:s,lambda:messages,notices.append,lambda lv,txt:logs.append((lv,txt)))
    w.check_once()
    assert not notices
    messages.insert(0,{'id':'2','subject':'Verify password','from':'b','indicators':['credential language']})
    w.check_once();w.check_once()
    assert len(notices)==1 and 'heuristic' in notices[0] and 'Verify password' in notices[0]
    messages.insert(0,{'id':'3','subject':'Normal','from':'c','indicators':[]})
    w.check_once()
    assert len(notices)==1 and any('Normal' in txt for lv,txt in logs)


def test_disabled_watch_never_fetches():
    s=SimpleNamespace(email_watch=False,pc_control=True,imap_host='imap.example.com',imap_user='me',imap_folder='INBOX')
    calls=[]
    w=MailWatcher(lambda:s,lambda:calls.append(1) or [],lambda x:None,lambda *a:None)
    w.check_once()
    assert not calls
    s.email_watch=True;s.pc_control=False
    w.check_once()
    assert not calls
