"""Local fault-containment policy for the fixed calculation child.

Linux resource limits are process limits, not a security sandbox. Windows and
other platforms retain wall-clock and protocol limits without these OS quotas.
"""
import os
import sys

MEMORY_BYTES=1024*1024*1024
ENV_ALLOWLIST=frozenset(("PATH","SYSTEMROOT","WINDIR","TMP","TEMP","TMPDIR","LANG","LC_ALL","LC_CTYPE","TZ"))

def child_environment(source=None):
    source=os.environ if source is None else source
    return {k:v for k,v in source.items() if k.upper() in ENV_ALLOWLIST}

def resource_policy():
    return {"environment":"allowlist","linux_os_limits":sys.platform.startswith("linux"),
            "memory_bytes":MEMORY_BYTES if sys.platform.startswith("linux") else None,
            "cpu_seconds":"ceil(wall_deadline)+1 on Linux","file_bytes":16_000_000 if sys.platform.startswith("linux") else None}

def apply_limits(cpu_seconds,file_bytes):
    if type(cpu_seconds) is not int or not 1<=cpu_seconds<=301:
        raise ValueError("Invalid CPU budget")
    if type(file_bytes) is not int or not 1<=file_bytes<=16_000_000:
        raise ValueError("Invalid file budget")
    if not sys.platform.startswith("linux"):return False
    import resource
    def lower(which,requested):
        soft,hard=resource.getrlimit(which)
        bound=min([requested]+[v for v in (soft,hard) if v!=resource.RLIM_INFINITY])
        resource.setrlimit(which,(bound,bound))
    lower(resource.RLIMIT_AS,MEMORY_BYTES)
    lower(resource.RLIMIT_CPU,cpu_seconds)
    lower(resource.RLIMIT_FSIZE,file_bytes)
    lower(resource.RLIMIT_CORE,0)
    return True
