#!/usr/bin/env python3
"""Official-source HR vacancy watcher. No search-engine scraping or application automation."""
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse as up
import urllib.request as ur
import urllib.robotparser
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from lxml import html
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
IST = ZoneInfo("Asia/Kolkata")
UA = "GovernmentHRVacancyWatcher/1.0 (personal recruitment notification monitor)"
MAX_BYTES = 18 * 1024 * 1024
UNKNOWN = "Date not found, check notification"
RECRUIT = re.compile(r"recruit|vacanc|advertis|job opening|career|employment notification|specialist officer|\bcrp\b|non[- ]?(?:faculty|academic|teaching)|staff vacancies|application form|inviting applications|\bposts?\b|\bnotification\b|\bcircular\b|\bdetail(?:s|ed)?\b|\bview\b", re.I)
NAV = re.compile(r"career|recruit|vacanc|job|opportunit|advertis|specialist.officer|\bcrp\b|non[- ]?(?:faculty|academic|teaching)|staff|faculty|public.notice|notification|opportunities", re.I)
SKIP = re.compile(r"admit card|answer key|shortlist|short.list|merit list|selection list|selected candidates|interview schedule|document verification|syllabus|cut.?off|result|sample copy|application form format|certificate format|user manual|privacy policy|tender|payment receipt|reservation roster|correction window|exam schedule|city intimation|call letter|\bresults?\b|\bfaq\b|fraud|warning|\bscheme\b", re.I)
LINK_SKIP = re.compile(r"^\s*(apply(?: online| now)?|login|register|sign in|home|contact us|download application form|print|read more about us)\s*$", re.I)
UPDATE = re.compile(r"corrigendum|addendum|extension|extended|withdraw|cancel", re.I)
NET = re.compile(r"ugc[\s-]*net", re.I)
NET_INVITE = re.compile(r"inviting.{0,60}applications?|submission of online application|online application form|application form\s+(?:live|open)|registration.{0,45}(?:open|extended|extension)|information bulletin|extension.{0,60}(?:application|registration)", re.I)
ADMIN = re.compile(r"administrative officer|administration officer|assistant registrar|deputy registrar|\bregistrar\b|administrative staff|manager\s*\(admin|officer\s*\(admin", re.I)
FACULTY = re.compile(r"(?:assistant professor|faculty|associate professor).{0,160}(?:management|human resources|organisational behaviour|organizational behavior)|(?:management|human resources|organisational behaviour|organizational behavior).{0,100}(?:assistant professor|faculty)", re.I)
MBA = re.compile(r"\b(?:mba|pgdm|pgdbm|pgd[hm]rm|mhrm|msw|m\.?b\.?a\.?|(?:post[ -]?graduate|PG) (?:degree|diploma|program(?:me)?)(?: in management)?)\b", re.I)
QUAL = re.compile(r"qualification|eligibility|essential|educational|speciali[sz]ation|mandatory|degree|diploma|master['’]?s|graduate", re.I)
PREFERRED = re.compile(r"prefer(?:red|able|ence)|desirable|added advantage", re.I)
# Explicit date patterns only, day-first in Indian notices, four-digit year mandatory.
DATE = r"(?:\b20\d{2}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[./-]\d{1,2}[./-]20\d{2}\b|\b\d{1,2}(?:st|nd|rd|th)?[\s./-]+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)[\s,./-]+20\d{2}\b)"
DATE_RX = re.compile(DATE, re.I)
CLOSING = re.compile(r"(?:last\s+(?:date|day)(?:\s+(?:and|&)\s+time)?|(?:application|registration|submission)\s+(?:closing|end)\s+date|closing\s+date|deadline\s+(?:for\s+)?(?:online\s+)?(?:application|registration|submission)|(?:application|registration)(?:\s+window)?\s+(?:closes|ends)|date\s+of\s+closing\s+of\s+(?:online\s+)?(?:application|registration)|(?:applications?|registration)\s+(?:will be accepted|can be submitted)\s+(?:up to|till|until)|end\s+date\s+for\s+(?:online\s+)?(?:application|registration))", re.I)
BAD_DATE_LABEL = re.compile(r"fee|payment|print|correction|edit|objection|withdrawal|interview|exam(?:ination)?|document verification|receipt of hard copy|submission of hard copy|postal|dispatch|reprint", re.I)
RANGE = re.compile(r"(?:apply online|application window|online registration(?: of applications)?|submission of online applications?|online application(?: form)?)[^.;\n]{0,65}?(" + DATE + r")\s*(?:\([^)]{0,30}\))?\s*(?:to|until|through|[-–—])\s*(" + DATE + r")", re.I)
OPENING = re.compile(r"(?:opening date|start(?:ing)? date|commencement date)\s*(?:for|of)?\s*(?:online\s+)?(?:application(?:s)?|registration)?\s*[:–-]?\s*(" + DATE + ")", re.I)
CLOSED_LABEL = re.compile(r"application window closed|applications? (?:are|is|have been) closed|recruitment (?:has been |is )?(?:cancelled|canceled|withdrawn)", re.I)

def plain(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()

def keyword_pattern(words):
    return re.compile(r"(?<![\w])(?:"+"|".join(re.escape(x).replace(r"\ ",r"\s+") for x in words)+r")(?![\w])", re.I)

def parse_date(value):
    s = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    s = re.sub(r"[,./\s-]+","-",s.strip()).replace("Sept-","Sep-").replace("sept-","sep-")
    for fmt in ("%Y-%m-%d","%d-%m-%Y","%d-%b-%Y","%d-%B-%Y"):
        try:
            return dt.datetime.strptime(s,fmt).date().isoformat()
        except ValueError:
            pass
    return None

def date_matches(text):
    return [(parse_date(m.group()),m.start(),m.end()) for m in DATE_RX.finditer(text) if parse_date(m.group())]

def extract_deadline(text, explicit=()):
    """Use explicit application closing labels; never infer from a random date.
    Multiple different dates require review. Evidence is retained."""
    text = plain(text)
    hits = [(v,ev) for v,ev in explicit if v]
    for m in RANGE.finditer(text):
        v = parse_date(m.group(2))
        if v: hits.append((v,plain(m.group())[:220]))
    for m in CLOSING.finditer(text):
        label = m.group()
        tail = text[m.end():m.end()+105]
        nxt = DATE_RX.search(tail)
        if not nxt: continue
        prefix = tail[:nxt.start()]
        if len(prefix)>78 or BAD_DATE_LABEL.search(prefix) or CLOSING.search(prefix) or re.search(r"opening date|start date|uploaded|publication|date of issue",prefix,re.I): continue
        v=parse_date(nxt.group())
        if v: hits.append((v,plain(label+tail[:nxt.end()])[:220]))
    distinct = sorted(set(x[0] for x in hits))
    if len(distinct)==1:
        return distinct[0],next(e for v,e in hits if v==distinct[0]),""
    if distinct:
        return None, "Conflicting labelled dates: "+", ".join(distinct), "Conflicting application dates; check latest notice."
    return None,"",UNKNOWN

def opening_date(text):
    results = [parse_date(m.group(1)) for m in RANGE.finditer(plain(text))]
    results += [parse_date(m.group(1)) for m in OPENING.finditer(plain(text))]
    dates = {x for x in results if x}
    return next(iter(dates)) if len(dates)==1 else None

def allowed(url, source):
    p=up.urlsplit(url)
    host=(p.hostname or "").lower()
    return p.scheme in ("https","http") and not p.username and any(host==h or host.endswith("."+h) for h in source["allowed_hosts"])

def normalize_url(url):
    p=up.urlsplit(url)
    # Preserve meaningful query parameters for government file download endpoints.
    pairs=[(k,v) for k,v in up.parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith("utm_") and k.lower() not in ("fbclid","gclid")]
    return up.urlunsplit((p.scheme.lower(),p.netloc.lower(),p.path or "/",up.urlencode(pairs),""))

def identity(source_id,url):
    return hashlib.sha256((source_id+"\n"+normalize_url(url)).encode()).hexdigest()[:24]

def role_match(text, cfg, mode=None):
    text = plain(text)
    hr = keyword_pattern(cfg["hr_keywords"])
    roles = keyword_pattern(cfg["role_keywords"])
    if mode=="net":
        return bool(NET.search(text) and NET_INVITE.search(text))
    if FACULTY.search(text) and (mode=="teaching" or hr.search(text)): return True
    # Administrative roles are a broader match; clearly marked as such later.
    if ADMIN.search(text) or re.search(r"\b(?:labou?r\s+(?:enforcement|welfare)\s+officer|welfare\s+officer)\b",text,re.I): return True
    # HR terms near a role, or a qualification clause, rather than footer contact alone.
    for m in hr.finditer(text):
        window=text[max(0,m.start()-100):m.end()+100]
        if roles.search(window) and not re.search(r"(?:contact|email|helpline|queries|website|department can be contacted).{0,30}"+re.escape(m.group()),window,re.I):
            return True
        if MBA.search(window) and QUAL.search(window): return True
    return False

def eligibility(text,cfg,mode=None):
    if mode=="net":
        return "Eligibility exam (not a vacancy)", "Management is an exam subject; MBA-HR is not an exclusive prerequisite. Check the official bulletin."
    hr=keyword_pattern(cfg["hr_keywords"])
    text=plain(text)
    # Education evidence is intentionally conservative: show the source excerpt,
    # don't imply the applicant personally qualifies.
    relevant=[]
    for m in MBA.finditer(text):
        snippet=text[max(0,m.start()-70):m.end()+155]
        if hr.search(snippet) and (QUAL.search(snippet) or re.search(r"\bMBA\s*\(?\s*HR\b",snippet,re.I)):
            relevant.append(plain(snippet)[:220])
    if relevant:
        ev=relevant[0]
        if PREFERRED.search(ev): return "HR qualification mentioned / preferred",ev
        if re.search(r"\b(?:or|equivalent|alternatively)\b|/",ev,re.I):
            return "HR-specialised degree accepted",ev
        if re.search(r"(?:essential|mandatory|required|must possess)\s*[:–-]?",ev,re.I):
            return "MBA/PG HR specified as required",ev
        return "HR-specialised degree mentioned",ev
    if re.search(r"\b(?:any discipline|any subject|any stream)\b",text,re.I) and len(text)<2200:
        return "HR MBA not explicitly required",plain(text)[:220]
    return "Eligibility unverified", "Read the official education and experience requirements."

def status(record,today):
    if record.get("status_override")=="CLOSED" or record.get("explicit_closed"):
        return "CLOSED",None
    deadline=record.get("deadline")
    if not deadline: return "REVIEW",None
    if record.get("opening_date") and record["opening_date"]>today.isoformat():
        return "REVIEW",None
    days=(dt.date.fromisoformat(deadline)-today).days
    return ("ACTIVE",days) if days>=0 else ("CLOSED",None)

def text_of(node):
    return plain(" ".join(node.itertext()))

def clean_dom(raw):
    doc=html.fromstring(raw)
    for x in doc.xpath("//script|//style|//noscript|//header|//footer|//nav"):
        x.drop_tree()
    return doc

def context_of(a):
    # Rows / list items are useful; do not mix unrelated advertisements from a page.
    for anc in a.iterancestors():
        if anc.tag in ("tr","li","article"):
            s=text_of(anc)
            if len(s)<=1800: return s
        if anc.tag in ("div","section","td","p"):
            s=text_of(anc)
            heads=anc.xpath("./h2|./h3|./h4|./h5|./strong|./b")
            if len(s)<=1400 and heads and RECRUIT.search(s): return s
        if anc.tag in ("body","main","table"): break
    parent=a.getparent()
    s=text_of(parent) if parent is not None else ""
    return s if len(s)<=900 else text_of(a)

def table_deadline(a):
    row=next(iter(a.iterancestors("tr")),None)
    if row is None:return []
    table=next(iter(row.iterancestors("table")),None)
    if table is None:return []
    headers=table.xpath(".//tr[th][1]/th")
    cells=row.xpath("./td")
    if not headers or len(headers)!=len(cells) or any(x.get("colspan") not in (None,"1") for x in headers+cells): return []
    out=[]
    for head,cell in zip(headers,cells):
        label=text_of(head)
        if re.search(r"last date|closing date|due date|application window|deadline",label,re.I) and not BAD_DATE_LABEL.search(label):
            vals=date_matches(text_of(cell))
            if vals:
                if len(vals)==1 or ("window" in label.lower() and len(vals)==2):
                    out.append((vals[-1][0],label+": "+text_of(cell)))
    return out

class Fetcher:
    def __init__(self, source,timeout):
        self.source=source; self.timeout=timeout; self.robots={}; self.cache={}
    def permitted(self,url):
        p=up.urlsplit(url); origin=p.scheme+"://"+p.netloc
        if origin not in self.robots:
            rp=urllib.robotparser.RobotFileParser()
            rp.set_url(origin+"/robots.txt")
            try:
                req=ur.Request(rp.url,headers={"User-Agent":UA})
                with ur.urlopen(req,timeout=min(self.timeout,8)) as resp:
                    rp.parse(resp.read(200000).decode("utf-8","replace").splitlines())
            except urllib.error.HTTPError as exc:
                if exc.code in (401,403): rp.disallow_all=True
                elif exc.code==404: rp.allow_all=True
                else: raise RuntimeError("robots.txt unavailable; skipped") from None
            except (OSError,ValueError):
                raise RuntimeError("robots.txt unavailable; skipped") from None
            self.robots[origin]=rp
        return self.robots[origin].can_fetch(UA,url)
    def render(self,url):
        """Optional JS rendering of an already accessible official page.
        Never attempts to bypass a CAPTCHA, login, blocked request, or robots rules."""
        if not allowed(url,self.source) or not self.permitted(url):
            raise RuntimeError("Page does not permit automated access")
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            try:
                page=browser.new_page(user_agent=UA)
                def route_request(route):
                    request=route.request
                    if not allowed(request.url,self.source) or request.resource_type in ("image","font","media"):
                        route.abort()
                    elif request.is_navigation_request() and not self.permitted(request.url):
                        route.abort()
                    else:
                        route.continue_()
                page.route("**/*",route_request)
                result=page.goto(url,wait_until="domcontentloaded",timeout=20000)
                if not result or result.status>=400:
                    raise RuntimeError("Browser rendering could not access public page")
                try: page.wait_for_load_state("networkidle",timeout=6000)
                except Exception: pass
                if not allowed(page.url,self.source):
                    raise RuntimeError("Page navigated outside official host")
                raw=page.content().encode()
                if len(raw)>MAX_BYTES:raise RuntimeError("Rendered page exceeds size limit")
                return clean_dom(raw)
            finally: browser.close()
    def get(self,url):
        url=normalize_url(url)
        if url in self.cache:return self.cache[url]
        if not allowed(url,self.source):raise ValueError("Unofficial/unconfigured host")
        if not self.permitted(url):raise RuntimeError("Source disallows automated requests")
        time.sleep(.35)
        req=ur.Request(url,headers={"User-Agent":UA,"Accept":"text/html,application/pdf,*/*;q=0.5"})
        # Validate redirects before following them (no unrelated host crawling).
        outer=self
        class Redirect(ur.HTTPRedirectHandler):
            def redirect_request(self,req,fp,code,msg,headers,newurl):
                if not allowed(newurl,outer.source) or not outer.permitted(newurl):
                    raise RuntimeError("Redirect to unconfigured or disallowed host")
                return super().redirect_request(req,fp,code,msg,headers,newurl)
        with ur.build_opener(Redirect()).open(req,timeout=self.timeout) as resp:
            raw=resp.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise RuntimeError("Document exceeds size limit")
            final=normalize_url(resp.geturl())
            ctype=resp.headers.get("Content-Type","").lower()
        is_pdf=raw.startswith(b"%PDF-") or "application/pdf" in ctype
        if is_pdf:
            pdf=PdfReader(io.BytesIO(raw))
            if pdf.is_encrypted:raise RuntimeError("Encrypted PDF; review manually")
            extracted=[]
            for page in pdf.pages[:45]:
                extracted.append(page.extract_text() or "")
            result=("pdf",plain("\n".join(extracted))[:180000],final)
        elif "html" in ctype or raw.lstrip().startswith(b"<"):
            result=("html",clean_dom(raw),final)
        else: raise RuntimeError("Unsupported document type")
        self.cache[url]=result
        return result

def title_from(label,ctx,source,text,cfg):
    if source.get("mode")=="net":
        return "UGC NET Management — "+(label[:125] if len(label)>16 else "application notice")
    if len(label)>16 and not re.fullmatch(r"(?:click here.*|view.*|download.*|detailed advertisement.*|notification.*|read more.*|details.*)",label,re.I):
        return label[:170]
    if len(ctx)>18 and len(ctx)<=250 and not re.fullmatch(r"(?:click here.*|view.*|download.*|detailed advertisement.*)",ctx,re.I):
        return ctx[:170]
    for m in re.finditer(r"(?:\b(?:HR|Human Resources?|Personnel|Industrial Relations|Labou?r Welfare)\b.{0,20}(?:Officer|Manager|Executive|Trainee|Consultant)|\b(?:Officer|Manager|Executive|Trainee|Consultant)\b.{0,25}(?:\bHR\b|Human Resources?|Personnel|Industrial Relations)|Labou?r Enforcement Officer|Welfare Officer|Administrative Officer|Assistant Registrar|Assistant Professor)",text,re.I):
        return "Recruitment notice — "+plain(m.group())[:90]
    return "UGC NET Management — application notice" if source.get("mode")=="net" else "HR / administration recruitment notice"

def scan(source,cfg,fetcher=None):
    settings=cfg["settings"]; fetch=fetcher or Fetcher(source,settings["timeout_seconds"])
    found={}; errors=[]; queue=[(source["url"],0,"","",[])]; visited=set(); listings=0; notices=0; usable=0; scanned_docs=0
    mode=source.get("mode"); limit=settings["max_notices_per_source"]; listlimit=settings["max_listing_pages_per_source"]
    # Queue prioritized: high-confidence links before generic notices, then navigation.
    while queue and notices<limit:
        url,depth,label,ctx,explicit=queue.pop(0)
        url=normalize_url(url)
        if url in visited or not allowed(url,source):continue
        visited.add(url)
        if depth==0: listings+=1
        else: notices+=1
        try: kind,payload,final=fetch.get(url)
        except Exception as exc:
            errors.append(f"{up.urlsplit(url).hostname}: {type(exc).__name__} ({str(exc)[:110] if isinstance(exc,RuntimeError) else (f"HTTP {exc.code}" if isinstance(exc,urllib.error.HTTPError) else "request or parsing failed")})")
            continue
        if kind=="pdf":
            scanned_docs+=1
            if len(payload)<80:
                errors.append("PDF has little/no extractable text (possibly scanned); review manually.")
            text=plain(ctx+" "+payload)
            if role_match(text,cfg,mode) and (len(payload)>=80 or role_match(ctx,cfg,mode)):
                add_found(found,source,final,label,ctx,payload,explicit,cfg)
                usable+=1
            continue
        doc=payload
        if depth==0 and source.get("render_js",False):
            try:
                rendered=fetch.render(final)
                if len(rendered.xpath("//a[@href]"))>=len(doc.xpath("//a[@href]")):doc=rendered
            except Exception:
                errors.append("Optional JavaScript rendering failed; static listing used.")
        links=[]
        for a in doc.xpath("//a[@href]"):
            href=a.get("href","").strip()
            if not href or href.startswith(("#","javascript:","mailto:","tel:")): continue
            dest=normalize_url(up.urljoin(final,href))
            if dest==final or not allowed(dest,source) or dest in visited:continue
            lbl=text_of(a) or plain(a.get("title")) or plain(a.get("aria-label"))
            hctx=context_of(a)
            if LINK_SKIP.search(lbl) or SKIP.search(lbl):continue
            pdfish=".pdf" in up.unquote(dest).lower() or bool(re.search(r"\.pdf\b",lbl,re.I))
            role=role_match(lbl+" "+hctx,cfg,mode)
            signal=bool(RECRUIT.search(lbl+" "+hctx) or NAV.search(dest))
            if not (role or pdfish or signal):continue
            if SKIP.search(hctx) and not role and not re.search(r"advertisement|inviting applications",lbl,re.I):continue
            if not (pdfish or signal or role):continue
            # Go up to two linked levels, bounded per source. Preserve local evidence.
            if depth>=2:continue
            priority=0 if role else 1 if pdfish or re.search(r"advertis|notification|employment notice|details|view",lbl,re.I) else 2
            links.append((priority,dest,depth+1,lbl,hctx,table_deadline(a)))
        if depth==0 or len(links)>2:
            listings+=int(depth>0)
        # Specific detail page with no probable notice PDF can itself be evidence.
        body=text_of(doc)[:180000]
        has_notice_links=any(p<=1 and (".pdf" in d.lower() or re.search(r"download|advertis",l,re.I)) for p,d,_,l,_,_ in links)
        if depth>0 and not has_notice_links and role_match(label+" "+ctx,cfg,mode) and (role_match(body,cfg,mode) or explicit):
            # Don't classify whole careers or archives pages as an individual notice.
            if len(links)<=6 and (RECRUIT.search(label+" "+ctx) or explicit):
                add_found(found,source,final,label,ctx,body,explicit,cfg)
                usable+=1
        if depth<2 and listings<=listlimit:
            for _,d,dep,l,c,e in sorted(links,key=lambda x:x[0]):
                if d not in visited and not any(d==q[0] for q in queue):
                    queue.append((d,dep,l,c,e))
            # Prioritize likely relevant items globally; preserve PDF/detail link order otherwise.
            queue.sort(key=lambda q: 0 if role_match(q[2]+" "+q[3],cfg,mode) else 1 if ".pdf" in q[0].lower() or RECRUIT.search(q[2]) else 2)
        if not links and depth==0:
            errors.append("No candidate links visible; dynamic/empty/changed listing needs manual review.")
    note=source.get("note","")
    if queue:errors.append("Scan cap reached; older or lower-priority notices may be unchecked.")
    health={"id":source["id"],"name":source["name"],"url":source["url"],"scope":source["location"],
            "state":"CHECKED" if not errors else ("PARTIAL" if fetch.cache else "NEEDS REVIEW"),"matches":len(found),
            "documents_checked":scanned_docs,"pages_checked":len(visited),"notes":([note] if note else [])+list(dict.fromkeys(errors))[:5]}
    if not fetch.cache:health["state"]="NEEDS REVIEW"
    elif not scanned_docs and not found:
        health["state"]="PARTIAL";health["notes"].append("No readable individual notices found; verify listing manually.")
    return list(found.values()),health

def add_found(found,source,url,label,ctx,body,explicit,cfg):
    text=plain(ctx+" "+body)
    mode=source.get("mode")
    deadline,evidence,date_note=extract_deadline(text,explicit)
    closing_context=plain(ctx+" "+label)
    # Updates without an explicit link to a previous notice are not quietly merged.
    # Publish as separate review item; user can correct via manual_notices.
    if UPDATE.search(label) and not re.search(r"advertis|recruit",label,re.I):
        date_note=(date_note+" Update/corrigendum: check the related notice.").strip()
    elig,qual_ev=eligibility(body+" "+ctx,cfg,mode)
    key=identity(source["id"],url)
    record={"id":key,"source_id":source["id"],"organization":source["name"],"category":source["category"],"scope":source["location"],
            "title":title_from(label,ctx,source,text,cfg),"url":url,"deadline":deadline,"deadline_evidence":evidence,"date_note":date_note,
            "opening_date":opening_date(text),"eligibility":elig,"education_evidence":qual_ev,
            "explicit_closed":bool(CLOSED_LABEL.search(closing_context)),"kind":"Eligibility exam" if mode=="net" else "Recruitment notice"}
    if record["opening_date"] and deadline and record["opening_date"]>deadline:
        record["deadline"]=None;record["date_note"]="Conflicting opening and closing dates; check notification."
    found[key]=record

def load_json(path,default):
    if not path.exists():return default
    return json.loads(path.read_text(encoding="utf-8"))

def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    tmp.replace(path)

def send_telegram(message):
    token=os.environ.get("TELEGRAM_BOT_TOKEN","").strip()
    chat=os.environ.get("TELEGRAM_CHAT_ID","").strip()
    if not token or not chat:return False
    # Never put token/chat ID in logs or persisted data.
    payload=json.dumps({"chat_id":chat,"text":message[:4000],"link_preview_options":{"is_disabled":True}}).encode()
    request=ur.Request("https://api.telegram.org/bot"+token+"/sendMessage",data=payload,headers={"Content-Type":"application/json"})
    try:
        with ur.urlopen(request,timeout=20) as response:
            ok=json.loads(response.read()).get("ok",False)
        return bool(ok)
    except Exception:
        print("Telegram send failed; check secrets, bot /start and chat ID. Will retry on a later scan.",file=sys.stderr)
        return False

def alert_message(record,kind,today):
    st,days=status(record,today)
    last=record["deadline"] or UNKNOWN
    suffix=f" ({'today' if days==0 else str(days)+' days left'}; check cutoff time)" if days is not None else ""
    return f"{kind}\n{record['organization']} — {record['title']}\nStatus: {st if st!='REVIEW' else 'NEEDS REVIEW'}\nLast date: {last}{suffix}\nEducation: {record['eligibility']}\n{record['education_evidence'][:220]}\nOfficial notice: {record['url']}\nVerify age, experience, application cutoff and latest corrigenda."

def merge(state,records,health,today,cfg,now):
    db=state["vacancies"]; initialized=set(state["initialised_sources"])
    eligible_unknown=cfg["settings"]["alert_unverified"]
    for r in records:
        key=r["id"]; old=db.get(key)
        st,_=status(r,today)
        if old:
            # Preserve alert history, but a genuinely changed notice may become active again.
            r["first_seen"]=old["first_seen"];r["new_alert_sent"]=old.get("new_alert_sent",False)
            r["reminded_deadlines"]=old.get("reminded_deadlines",[])
            r["pending_new"]=old.get("pending_new",False)
            if not r["new_alert_sent"] and st=="ACTIVE":r["pending_new"]=True
        else:
            r["first_seen"]=now
            r["new_alert_sent"]=False;r["reminded_deadlines"]=[]
            r["pending_new"]=st=="ACTIVE" or (st=="REVIEW" and eligible_unknown and (r["source_id"] in initialized or cfg["settings"]["bootstrap_alert_unknown"]))
        r["last_seen"]=now;db[key]=r
    for h in health:
        state["source_health"][h["id"]]=dict(h,checked_at=now)
        if h["state"]!="NEEDS REVIEW": initialized.add(h["id"])
    state["initialised_sources"]=sorted(initialized)

def apply_manual(cfg,records):
    sources={x["id"]:x for x in cfg["sources"]}
    indexed={r["id"]:r for r in records}
    for m in cfg.get("manual_notices",[]):
        source=sources[m["source_id"]];url=normalize_url(m["url"])
        if not allowed(url,source):raise ValueError("Manual notice URL must use an allowed official host")
        deadline=m.get("deadline");deadline=str(deadline) if deadline else None
        if deadline:dt.date.fromisoformat(deadline)
        key=identity(source["id"],url)
        old=indexed.get(key,{})
        r={"id":key,"source_id":source["id"],"organization":source["name"],"category":source["category"],"scope":source["location"],
           "title":m.get("title",old.get("title","Manually verified notice")),"url":url,"deadline":deadline,
           "deadline_evidence":"Manually verified in official notification" if deadline else "","date_note":"" if deadline else UNKNOWN,
           "opening_date":str(m["opening_date"]) if m.get("opening_date") else None,
           "eligibility":m.get("eligibility",old.get("eligibility","Eligibility unverified")),
           "education_evidence":m.get("education_evidence",old.get("education_evidence","Check notification.")),
           "explicit_closed":False,"status_override":m.get("status_override"),"kind":"Eligibility exam" if source.get("mode")=="net" else "Recruitment notice"}
        indexed[key]=r
    return list(indexed.values())

def notify_pending(state,cfg,today,send=send_telegram):
    settings=cfg["settings"]; remaining=settings["max_telegram_messages_per_run"]
    records=sorted(state["vacancies"].values(),key=lambda r:(r.get("deadline") or "9999",r["first_seen"]))
    count=0
    for r in records:
        if remaining<=0:break
        st,days=status(r,today)
        deadline=r.get("deadline")
        reminder=st=="ACTIVE" and 0<=days<=settings["reminder_days"] and deadline not in r.get("reminded_deadlines",[])
        if st=="CLOSED":
            r["pending_new"]=False;continue
        if st=="REVIEW" and not settings["alert_unverified"]:
            continue
        if r.get("pending_new") and not r.get("new_alert_sent"):
            # A newly discovered urgent vacancy gets one combined message, not two.
            kind="NEW VACANCY — DEADLINE APPROACHING" if reminder else "NEW VACANCY / NOTICE"
            if not send(alert_message(r,kind,today)):break
            r["new_alert_sent"]=True;r["pending_new"]=False
            if reminder:r.setdefault("reminded_deadlines",[]).append(deadline)
            count+=1;remaining-=1
        elif reminder:
            if not send(alert_message(r,"DEADLINE REMINDER (3 days or fewer)" if settings["reminder_days"]==3 else "DEADLINE REMINDER",today)):break
            r.setdefault("reminded_deadlines",[]).append(deadline)
            count+=1;remaining-=1
    return count

def publish(state,cfg,today,now,path):
    items=[]
    private={"pending_new","new_alert_sent","reminded_deadlines"}
    for r in state["vacancies"].values():
        st,days=status(r,today)
        items.append(dict({k:v for k,v in r.items() if k not in private},status=st,days_left=days))
    items.sort(key=lambda r:(r["status"]!="ACTIVE",r["deadline"] or "9999",r["title"]))
    sources=[]
    for src in cfg["sources"]:
        h=state["source_health"].get(src["id"],{"id":src["id"],"name":src["name"],"url":src["url"],"scope":src["location"],"state":"NOT CHECKED","notes":[],"matches":0})
        if not src.get("enabled",True):h=dict(h,state="PAUSED")
        sources.append(h)
    write_json(path,{"updated_at":now,"vacancies":items,"sources":sources,"setup":False})

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--config",type=Path,default=ROOT/"config.yml")
    p.add_argument("--state",type=Path,default=ROOT/"state.json")
    p.add_argument("--output",type=Path,default=ROOT/"docs/data.json")
    p.add_argument("--no-alerts",action="store_true")
    p.add_argument("--manual-only",action="store_true",help="Skip web fetching, apply manual notices and update statuses")
    p.add_argument("--test-telegram",action="store_true")
    args=p.parse_args()
    if args.test_telegram:
        sys.exit(0 if send_telegram("HR Vacancy Watch — test message. Your bot is connected.") else 1)
    cfg=yaml.safe_load(args.config.read_text(encoding="utf-8"))
    tz=ZoneInfo(cfg["settings"]["timezone"])
    now=dt.datetime.now(tz).isoformat(timespec="seconds");today=dt.datetime.now(tz).date()
    state=load_json(args.state,{"version":1,"vacancies":{},"initialised_sources":[],"source_health":{}})
    health=[];records=[]
    if not args.manual_only:
        sources=[s for s in cfg["sources"] if s.get("enabled",True)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=cfg["settings"]["workers"]) as pool:
            futures={pool.submit(scan,s,cfg):s for s in sources}
            for future in concurrent.futures.as_completed(futures):
                s=futures[future]
                try:
                    result,h=future.result()
                except Exception:
                    result=[];h={"id":s["id"],"name":s["name"],"url":s["url"],"scope":s["location"],"state":"NEEDS REVIEW","matches":0,"notes":["Scanner error; check official page."]}
                records.extend(result);health.append(h)
                print(f"{s['name']}: {h['state']}; matches={len(result)}",flush=True)
    records=apply_manual(cfg,records)
    merge(state,records,health,today,cfg,now)
    write_json(args.state,state)
    if not args.no_alerts and os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
        count=notify_pending(state,cfg,today)
        print(f"Telegram messages sent: {count}")
    else:print("Telegram skipped (no-alerts or secrets missing). Pending eligible alerts retained.")
    write_json(args.state,state)
    publish(state,cfg,today,now,args.output)
    print(f"Updated dashboard: {len(state['vacancies'])} notice records. IST {now}")
if __name__=="__main__":main()
