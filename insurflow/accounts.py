"""Offline owner-operated account lifecycle; preserve audit identity and key."""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .security import Access,new_user,USERNAME,ROLES
from .http_input import read_object

def load(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file():raise ValueError("Credential file must be a regular file")
    if os.name!="nt" and (path.stat().st_mode&0o077 or path.stat().st_uid!=os.geteuid()):
        raise ValueError("Credential file must belong to the owner and be owner-only")
    with path.open("rb") as f:raw=f.read(1000001)
    if len(raw)>1000000:raise ValueError("Credential file exceeds size limit")
    config=read_object(raw)
    Access(config)
    return config,hashlib.sha256(raw).hexdigest()

def status(path):
    c,revision=load(path)
    return {"revision":revision,"accounts":[{"username":k,"role":u["role"],"enabled":not u.get("disabled",False)}
            for k,u in sorted(c["users"].items())],
            "note":"Offline credential inventory. Running workspaces must be stopped before changes and restarted afterwards."}

def change(path,expected,action,username,password=None,role=None):
    path=Path(path)
    if action not in ("add","reset","disable") or not isinstance(username,str) or not USERNAME.fullmatch(username):
        raise ValueError("Invalid account action or username")
    lock=path.with_name(path.name+".admin-lock")
    fd=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    os.close(fd)
    temp=None
    try:
        config,revision=load(path)
        if expected!=revision:raise ValueError("Credential revision changed; inspect status before retrying")
        users=config["users"]
        if action=="add":
            if username in users:raise ValueError("Username already reserved; historical identities are not reused")
            if len(users)>=100:raise ValueError("Account inventory full")
            users[username]=new_user(username,password,role)
        else:
            if username not in users:raise ValueError("Unknown account")
            if users[username].get("disabled",False):raise ValueError("Disabled identities are retained permanently")
            if role is not None:raise ValueError("Existing role cannot be reassigned")
            if action=="reset":
                users[username]=new_user(username,password,users[username]["role"])
            else:
                if password is not None:raise ValueError("Disable does not accept a password")
                if sum(not u.get("disabled",False) for u in users.values())<=1:raise ValueError("Cannot disable last enabled account")
                users[username]["disabled"]=True
        Access(config)
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,prefix="."+path.name+".",delete=False) as f:
            temp=Path(f.name)
            if os.name!="nt":os.fchmod(f.fileno(),0o600)
            json.dump(config,f,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
        if load(path)[1]!=expected:raise ValueError("Credential file changed before replacement")
        os.replace(temp,path);temp=None
        # Same-directory replacement is atomic; sync directory on POSIX where supported.
        if os.name!="nt":
            d=os.open(path.parent,os.O_RDONLY)
            try:os.fsync(d)
            finally:os.close(d)
        return status(path)
    finally:
        if temp is not None:temp.unlink(missing_ok=True)
        lock.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("status")
    for action in ("add","reset","disable"):
        s=sub.add_parser(action);s.add_argument("username");s.add_argument("--expected",required=True)
        s.add_argument("--offline",action="store_true",required=True,help="Confirm all workspaces using this file are stopped")
        if action=="add":s.add_argument("--role",required=True,choices=ROLES)
    a=p.parse_args()
    if a.action=="status":result=status(a.path)
    else:
        password=None
        if a.action in ("add","reset"):
            password=getpass.getpass("New password: ")
            if password!=getpass.getpass("Confirm password: "):p.error("Passwords do not match")
        result=change(a.path,a.expected,a.action,a.username,password,getattr(a,"role",None))
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
