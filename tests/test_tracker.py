import datetime as dt
import tempfile
import unittest
from pathlib import Path
import yaml
from lxml import html
import tracker as t

CFG=yaml.safe_load((t.ROOT/"config.yml").read_text())
TODAY=dt.date(2026,12,20)
NOW="2026-12-20T12:00:00+05:30"
SRC=CFG["sources"][0]
URL=SRC["url"]+"/hr-notice.pdf"
def record(deadline="2026-12-23",url=URL):
    return {"id":t.identity(SRC["id"],url),"source_id":SRC["id"],"organization":SRC["name"],"category":"PSU","scope":"All India","title":"Executive Trainee (HR)","url":url,"deadline":deadline,"eligibility":"HR-specialised degree accepted","education_evidence":"MBA or PGDM in HR","kind":"Recruitment notice","deadline_evidence":"Last date: 23-12-2026","date_note":""}
def state():
    return {"version":1,"vacancies":{},"initialised_sources":[],"source_health":{}}
class Tests(unittest.TestCase):
    def test_dates(self):
        for text, date in [("Last date to apply: 31-12-2026","2026-12-31"),("Closing date for Online Registration : 28 Nov 2026 (23:59 Hrs.)","2026-11-28"),("Online registration of applications: 07.08.2026 to 27.08.2026","2026-08-27"),("Last date for online application: 25.12.2026. Last date for payment of fee: 27.12.2026","2026-12-25")]:
            self.assertEqual(t.extract_deadline(text)[0],date,text)
    def test_no_guess(self):
        for text in ("Posted 17 Dec 2026; interview 28 Dec 2026","Last date for payment of fee: 27.12.2026","Last date: 31-12-26","Last date: 31-02-2026"):
            self.assertIsNone(t.extract_deadline(text)[0],text)
        self.assertIsNone(t.extract_deadline("Last date to apply: 20.12.2026. Closing date: 25.12.2026")[0])
    def test_table(self):
        doc=html.fromstring('<table><tr><th>Post</th><th>Last date</th><th>Details</th></tr><tr><td>HR Officer</td><td>22.12.2026</td><td><a href="notice.pdf">Details</a></td></tr></table>')
        x=t.table_deadline(doc.xpath("//a")[0]); self.assertEqual(x[0][0],"2026-12-22")
    def test_role_and_eligibility(self):
        self.assertTrue(t.role_match("Recruitment of Executive Trainee (HR).",CFG))
        self.assertFalse(t.role_match("Management Trainee — mechanical engineering",CFG))
        self.assertTrue(t.role_match("Labour Enforcement Officer",CFG))
        self.assertTrue(t.role_match("Inviting applications for UGC-NET December",CFG,"net"))
        self.assertFalse(t.role_match("UGC NET release of admit card",CFG,"net"))
        self.assertIn("accepted",t.eligibility("Essential qualification: MBA/PGDM in HR or Personnel Management",CFG)[0])
        self.assertEqual(t.eligibility("Administrative Officer. Qualifications unspecified",CFG)[0],"Eligibility unverified")
    def test_state(self):
        self.assertEqual(t.status(record("2026-12-20"),TODAY),("ACTIVE",0))
        self.assertEqual(t.status(record("2026-12-19"),TODAY),("CLOSED",None))
        self.assertEqual(t.status(record(None),TODAY),("REVIEW",None))
        r=record();r["opening_date"]="2026-12-22";self.assertEqual(t.status(r,TODAY),("REVIEW",None))
        r=record();r["status_override"]="CLOSED";self.assertEqual(t.status(r,TODAY),("CLOSED",None))
    def test_duplicate_alert_and_retry(self):
        db=state();t.merge(db,[record()],[],TODAY,CFG,NOW);out=[]
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:False),0)
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:out.append(m) or True),1)
        self.assertIn("DEADLINE APPROACHING",out[0])
        t.merge(db,[record()],[],TODAY,CFG,NOW)
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:out.append(m) or True),0)
        self.assertEqual(len(out),1)
    def test_reminder_after_initial(self):
        db=state();r=record("2026-12-25");t.merge(db,[r],[],TODAY,CFG,NOW)
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:True),1)
        later=TODAY+dt.timedelta(days=2)
        self.assertEqual(t.notify_pending(db,CFG,later,lambda m:"DEADLINE REMINDER" in m),1)
        self.assertEqual(t.notify_pending(db,CFG,later,lambda m:True),0)
    def test_bootstrap(self):
        db=state();t.merge(db,[record(None)],[],TODAY,CFG,NOW)
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:True),0)
        db["initialised_sources"]=[SRC["id"]]
        t.merge(db,[record(None,URL+"?id=2")],[],TODAY,CFG,NOW)
        self.assertEqual(t.notify_pending(db,CFG,TODAY,lambda m:True),1)
    def test_domain_and_identity(self):
        self.assertFalse(t.allowed("https://ntpc.co.in.evil.example/foo",SRC))
        self.assertTrue(t.allowed(URL,SRC))
        self.assertEqual(t.identity("ntpc",URL+"?utm_source=x"),t.identity("ntpc",URL))
    def test_scan_fixture(self):
        class Fake:
            def __init__(self):self.cache={}
            def get(self,url):
                if url==SRC["url"]:
                    result=("html",html.fromstring('<table><tr><th>Post</th><th>Last date</th><th>Notice</th></tr><tr><td>Executive Trainee (HR)</td><td>23-12-2026</td><td><a href="'+URL+'">Detailed advertisement</a></td></tr></table>'),url)
                elif url==URL:
                    result=("pdf","Recruitment of Executive Trainee (HR). Essential educational qualification: MBA or PGDM in Human Resources. Last date to apply: 23-12-2026.",url)
                else:raise AssertionError(url)
                self.cache[url]=result;return result
        rows,h=t.scan(SRC,CFG,Fake())
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]["deadline"],"2026-12-23")
        self.assertEqual(h["state"],"CHECKED")
    def test_publish(self):
        db=state();t.merge(db,[record()],[],TODAY,CFG,NOW)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"data.json";t.publish(db,CFG,TODAY,NOW,p)
            data=t.load_json(p,{})
            self.assertEqual(data["vacancies"][0]["days_left"],3)
            self.assertNotIn("new_alert_sent",data["vacancies"][0])
if __name__=="__main__":unittest.main()
