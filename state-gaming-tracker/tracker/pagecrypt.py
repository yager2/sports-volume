"""Passcode protection for the GitHub Pages copies of the dashboards (same scheme as the NY
weekly page, ny-weekly/ny_weekly.py write_encrypted).

The page's data goes into <page dir>/data.enc.json, encrypted with AES-256-GCM. The key is
PBKDF2-SHA256 of the passcode (600,000 rounds, random salt), and the passcode is read from the
NY_DASH_PASSWORD secret. Download files (the workbook, the CSV) are encrypted with the same key
into <name>.enc (12-byte IV followed by the ciphertext); data.enc.json lists them.

Nothing is ever written unencrypted. Without the secret it prints a warning and writes nothing.
Files are rewritten only when their content (ignoring timestamps) or the passcode changes,
so idle runs make no commits.

LOCK_HTML is the browser side: a passcode screen, WebCrypto decryption, and the derived key
(not the passcode) kept in localStorage, tied to the salt.
"""
import base64
import hashlib
import hmac
import io
import json
import os
import zipfile

ENV = "NY_DASH_PASSWORD"
KDF_ITERATIONS = 600_000
DATA_FILE = "data.enc.json"


def _b64(b):
    return base64.b64encode(b).decode()


def xlsx_fingerprint_source(raw):
    """An .xlsx's contents without its save timestamp (docProps/core.xml), so an unchanged
    workbook isn't re-encrypted (and committed) every hour."""
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
        return b"".join(n.encode() + z.read(n) for n in sorted(z.namelist()) if n != "docProps/core.xml")
    except zipfile.BadZipFile:
        return raw


def publish(page_dir, data, files=None, ignore=("built", "generated_utc")):
    """Encrypt `data` (JSON-able) into page_dir/data.enc.json and each of `files`
    ({served name: (bytes, bytes used for the change check)}) into page_dir/<name>.enc.
    Returns True if anything was written."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    pw = os.environ.get(ENV, "")
    if not pw:
        print(f"::warning::{ENV} is not set: encrypted page data not written ({os.path.basename(page_dir)})", flush=True)
        return False
    files = files or {}
    path = os.path.join(page_dir, DATA_FILE)
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}

    def derive(salt):
        key = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, KDF_ITERATIONS, 32)
        return key, hmac.new(key, b"passcode-check", hashlib.sha256).hexdigest()

    salt = base64.b64decode(old["salt"]) if old.get("salt") else os.urandom(16)
    key, check = derive(salt)
    same_pw = old.get("check") == check
    if not same_pw:   # first write or a new passcode: fresh salt, rewrite everything
        salt = os.urandom(16)
        key, check = derive(salt)
    fpr = lambda b: hmac.new(key, b, hashlib.sha256).hexdigest()
    body = {k: v for k, v in data.items() if k not in ignore} if isinstance(data, dict) else data
    fp = fpr(json.dumps(body, sort_keys=True).encode())
    aes = AESGCM(key)
    os.makedirs(page_dir, exist_ok=True)

    listed, wrote = {}, False
    old_files = old.get("files", {}) if same_pw else {}
    for name, (raw, src) in files.items():
        ffp = fpr(src if src is not None else raw)
        target = os.path.join(page_dir, name + ".enc")
        if old_files.get(name, {}).get("fp") != ffp or not os.path.exists(target):
            iv = os.urandom(12)
            with open(target, "wb") as f:
                f.write(iv + aes.encrypt(iv, raw, None))
            wrote = True
        listed[name] = {"fp": ffp, "size": len(raw)}
    for name in old.get("files", {}):           # downloads no longer offered
        if name not in files and os.path.exists(os.path.join(page_dir, name + ".enc")):
            os.remove(os.path.join(page_dir, name + ".enc"))
            wrote = True

    if same_pw and old.get("fp") == fp and old.get("files", {}) == listed and not wrote:
        return False
    iv = os.urandom(12)
    ct = aes.encrypt(iv, json.dumps(data, separators=(",", ":")).encode(), None)
    with open(path, "w") as f:
        json.dump({"v": 1, "kdf": "PBKDF2-SHA256", "iterations": KDF_ITERATIONS, "salt": _b64(salt),
                   "iv": _b64(iv), "ct": _b64(ct), "check": check, "fp": fp, "files": listed}, f)
    return True


# Browser side. Put it right after <body ...>. The page then calls:
#   PAGE_LOCK.data()                -> Promise of the decrypted data (shows the passcode screen
#                                      until a working passcode is entered)
#   PAGE_LOCK.download(name, mime)  -> decrypts <name>.enc and saves it as <name>
# Every 10 minutes it checks data.enc.json: new data reloads the page (it stays unlocked);
# a new passcode locks it again. __KEY_STORE__ is replaced per page.
LOCK_HTML = r"""<style>
body.pl-locked>*:not(#pl-lock){display:none!important}
#pl-lock{display:none;min-height:100vh;align-items:center;justify-content:center;padding:20px;box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
body.pl-locked #pl-lock{display:flex}
#pl-lock form{background:var(--panel,#fff);color:var(--ink,#191919);border:1px solid var(--line,#e3e3e0);border-radius:12px;padding:24px;width:100%;max-width:340px;display:flex;flex-direction:column;gap:12px}
#pl-lock h2{margin:0;font-size:17px}#pl-lock p{margin:0;font-size:13px;opacity:.8}
#pl-lock input{font:inherit;font-size:15px;padding:9px 11px;border:1px solid var(--line,#ccc);border-radius:8px;background:transparent;color:inherit}
#pl-lock button{font:inherit;font-size:14px;font-weight:600;padding:9px;border:0;border-radius:8px;background:#257de0;color:#fff;cursor:pointer}
#pl-lock button:disabled{opacity:.6;cursor:wait}#pl-msg{min-height:1.2em;color:#e04848!important;opacity:1!important}
</style>
<div id="pl-lock"><form id="pl-form" autocomplete="on">
<h2>Passcode required</h2><p>Enter the passcode to open the dashboard. This browser will remember it.</p>
<input type="text" name="username" value="dashboard" autocomplete="username" hidden>
<input type="password" id="pl-pw" autocomplete="current-password" placeholder="Passcode" required>
<button id="pl-btn" type="submit">Unlock</button><p id="pl-msg"></p></form></div>
<script>
window.PAGE_LOCK=(()=>{
const KEY_STORE="__KEY_STORE__",FILE="data.enc.json",el=id=>document.getElementById(id);
const b64d=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0)),b64e=b=>btoa(String.fromCharCode(...new Uint8Array(b)));
let ENC=null,RAW=null;
document.body.classList.add("pl-locked");
const getEnc=async()=>{const r=await fetch(FILE+"?cb="+Date.now(),{cache:"no-store"});if(!r.ok)throw new Error("dashboard data not published yet (HTTP "+r.status+")");return r.json()};
const derive=async(pw,enc)=>{const base=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveBits"]);return crypto.subtle.deriveBits({name:"PBKDF2",hash:"SHA-256",salt:b64d(enc.salt),iterations:enc.iterations},base,256)};
const aes=async(raw,iv,ct)=>crypto.subtle.decrypt({name:"AES-GCM",iv},await crypto.subtle.importKey("raw",raw,"AES-GCM",false,["decrypt"]),ct);
const open=async(raw,enc)=>JSON.parse(new TextDecoder().decode(await aes(raw,b64d(enc.iv),b64d(enc.ct))));
const saved=enc=>{try{const k=JSON.parse(localStorage.getItem(KEY_STORE)||"null");return k&&k.salt===enc.salt?b64d(k.key):null}catch(e){return null}};
const lock=msg=>{document.body.classList.add("pl-locked");el("pl-msg").textContent=msg||"";el("pl-pw").focus()};
const unlocked=()=>document.body.classList.remove("pl-locked");
function data(){return new Promise(async(resolve,reject)=>{
  try{ENC=await getEnc()}catch(e){lock("Could not load: "+e.message);return reject(e)}
  const k=saved(ENC);
  if(k){try{const d=await open(k,ENC);RAW=k;unlocked();watch();return resolve(d)}catch(e){localStorage.removeItem(KEY_STORE)}}
  lock(sessionStorage.getItem(KEY_STORE+"-changed")?"The passcode has changed. Enter the new one.":"");sessionStorage.removeItem(KEY_STORE+"-changed");
  el("pl-form").onsubmit=async ev=>{ev.preventDefault();const btn=el("pl-btn");btn.disabled=true;btn.textContent="Checking…";el("pl-msg").textContent="";
    try{const raw=await derive(el("pl-pw").value,ENC),d=await open(raw,ENC);
      localStorage.setItem(KEY_STORE,JSON.stringify({salt:ENC.salt,key:b64e(raw)}));el("pl-pw").value="";RAW=raw;unlocked();watch();resolve(d)}
    catch(e){el("pl-msg").textContent=e.name==="OperationError"?"Wrong passcode.":"Could not open: "+e.message}
    finally{btn.disabled=false;btn.textContent="Unlock"}};
})}
let watching=false;
function watch(){if(watching)return;watching=true;setInterval(async()=>{try{const e=await getEnc();
  if(e.salt!==ENC.salt){localStorage.removeItem(KEY_STORE);sessionStorage.setItem(KEY_STORE+"-changed","1");location.reload()}
  else if(e.fp!==ENC.fp||JSON.stringify(e.files||{})!==JSON.stringify(ENC.files||{}))location.reload()}catch(err){}},600e3)}
async function download(name,mime){
  if(!RAW)throw new Error("locked");
  const r=await fetch(name+".enc?cb="+(ENC.files&&ENC.files[name]?ENC.files[name].fp.slice(0,12):Date.now()));if(!r.ok)throw new Error("HTTP "+r.status);
  const b=new Uint8Array(await r.arrayBuffer()),blob=new Blob([await aes(RAW,b.slice(0,12),b.slice(12))],{type:mime||"application/octet-stream"});
  if(/iPhone|iPad|iPod/.test(navigator.userAgent)&&navigator.canShare){const f=new File([blob],name,{type:blob.type});if(navigator.canShare({files:[f]})){navigator.share({files:[f],title:name}).catch(()=>{});return}}
  const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000)}
function saveText(name,text,mime){const blob=new Blob([text],{type:mime||"text/plain"});
  if(/iPhone|iPad|iPod/.test(navigator.userAgent)&&navigator.canShare){const f=new File([blob],name,{type:blob.type});if(navigator.canShare({files:[f]})){navigator.share({files:[f],title:name}).catch(()=>{});return}}
  const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},1000)}
document.addEventListener("click",ev=>{const a=ev.target.closest("[data-enc]");if(!a)return;ev.preventDefault();
  const t=a.textContent;a.textContent="Decrypting…";download(a.dataset.enc,a.dataset.mime).catch(e=>alert("Download failed: "+e.message)).finally(()=>{a.textContent=t})});
return{data,download,saveText};
})();
</script>
"""

HEAD_META = ('<meta name="robots" content="noindex, nofollow, noarchive">\n'
             '<meta name="referrer" content="no-referrer">\n')


def lock_html(key_store):
    return LOCK_HTML.replace("__KEY_STORE__", key_store)
