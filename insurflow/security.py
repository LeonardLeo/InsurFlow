"""Local research workspace identities and short-lived sessions.

No default accounts, no plaintext password storage, no network deployment claim.
"""
import argparse
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time

ITERATIONS=600000
ROLES=("viewer","analyst","reviewer")
USERNAME=re.compile(r"[a-z][a-z0-9_.-]{2,31}")
SESSION_SECONDS=3600

def password_hash(password,salt):
    return hashlib.pbkdf2_hmac("sha256",password.encode("utf-8"),bytes.fromhex(salt),ITERATIONS).hex()

def new_user(username,password,role):
    if not isinstance(username,str) or not USERNAME.fullmatch(username) or role not in ROLES:
        raise ValueError("Invalid username or role")
    if not isinstance(password,str) or not 12<=len(password)<=128:
        raise ValueError("Use a password of 12 to 128 characters")
    salt=secrets.token_hex(16)
    return {"role":role,"salt":salt,"hash":password_hash(password,salt)}

def create_config(path,users):
    if not users:
        raise ValueError("At least one account is required")
    config={"schema":1,"audit_key":secrets.token_hex(32),"users":users}
    # Exclusive creation; never overwrite credentials or rotate the audit key silently.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(config,f,indent=2)
        f.write("\n")

class Access:
    def __init__(self,config,clock=time.monotonic,ttl=SESSION_SECONDS):
        if not isinstance(config,dict) or set(config)!={"schema","audit_key","users"} or config["schema"]!=1:
            raise ValueError("Invalid access configuration")
        if not isinstance(config["audit_key"],str) or not re.fullmatch(r"[0-9a-f]{64}",config["audit_key"]):
            raise ValueError("Invalid audit key")
        users=config["users"]
        if not isinstance(users,dict) or not 1<=len(users)<=100:
            raise ValueError("Invalid account inventory")
        for name,u in users.items():
            if not USERNAME.fullmatch(name) or not isinstance(u,dict) or set(u) not in ({"role","salt","hash"},{"role","salt","hash","disabled"}) or type(u.get("disabled",False)) is not bool or u["role"] not in ROLES or not re.fullmatch(r"[0-9a-f]{32}",u["salt"]) or not re.fullmatch(r"[0-9a-f]{64}",u["hash"]):
                raise ValueError("Invalid account record")
        self.users={k:dict(v) for k,v in users.items()}
        self.audit_key=bytes.fromhex(config["audit_key"])
        self.clock=clock
        self.ttl=ttl
        self.lock=threading.RLock()
        self.sessions={}
        self.failures=[]
        self.dummy_salt=secrets.token_hex(16)
    @classmethod
    def from_file(cls,path):
        path=Path(path)
        if os.name!="nt" and path.stat().st_mode & 0o077:
            raise ValueError("Credential file must be readable only by its owner (chmod 600)")
        return cls(json.loads(path.read_text(encoding="utf-8")))
    def login(self,username,password):
        if not isinstance(username,str) or not isinstance(password,str) or len(username)>32 or len(password)>128:
            return None
        # Global local-process limit, not a distributed brute-force defence.
        with self.lock:
            now=self.clock()
            self.failures=[t for t in self.failures if now-t<60]
            if len(self.failures)>=10:
                return None
            u=self.users.get(username)
            candidate=password_hash(password,u["salt"] if u else self.dummy_salt)
            if not hmac.compare_digest(candidate,u["hash"] if u else "0"*64) or u is None or u.get("disabled",False):
                self.failures.append(now)
                return None
            self.sessions={k:v for k,v in self.sessions.items() if v[1]>now}
            if len(self.sessions)>=1000:
                return None
            token=secrets.token_urlsafe(32)
            identity={"username":username,"role":u["role"]}
            self.sessions[hashlib.sha256(token.encode()).hexdigest()]=(identity,now+self.ttl)
            return token
    def identify(self,token):
        if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",token):
            return None
        key=hashlib.sha256(token.encode()).hexdigest()
        with self.lock:
            row=self.sessions.get(key)
            if row is None:
                return None
            if row[1]<=self.clock():
                self.sessions.pop(key,None)
                return None
            return dict(row[0])
    def logout(self,token):
        if isinstance(token,str):
            with self.lock:
                self.sessions.pop(hashlib.sha256(token.encode()).hexdigest(),None)

def permits(role,action):
    return role in ROLES and (action=="read" or (action=="model" and role in ("analyst","reviewer"))
            or (action=="record" and role=="analyst") or (action=="review" and role=="reviewer"))

def main():
    p=argparse.ArgumentParser(description="Create a local credential file; existing files are never overwritten.")
    p.add_argument("path")
    p.add_argument("--account",action="append",required=True,help="username:role; repeat for each account")
    a=p.parse_args()
    users={}
    for spec in a.account:
        name,sep,role=spec.partition(":")
        if not sep or name in users or not USERNAME.fullmatch(name) or role not in ROLES:
            p.error("Each account must be a unique username:viewer|analyst|reviewer")
        password=getpass.getpass("Password for "+name+": ")
        if password!=getpass.getpass("Confirm password: "):
            p.error("Passwords do not match")
        users[name]=new_user(name,password,role)
    create_config(a.path,users)
    print("Created credential file. Keep it outside version control and back it up securely.")

if __name__=="__main__":
    main()
