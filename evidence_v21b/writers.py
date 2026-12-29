"""Non-limiting Windows job. No kill-on-close, breakaway or package changes."""
import ctypes as c
import json
import subprocess
import sys
import time
from ctypes import wintypes as w
from .archive import need, utc


def wait_empty(active, deadline=60):
    end=time.monotonic()+deadline
    while active():
        if time.monotonic()>=end:
            raise RuntimeError('unresolved active log writers')
        time.sleep(.1)


class Job:
    def __init__(self):
        self.k=c.WinDLL('kernel32',use_last_error=True)
        self.k.CreateJobObjectW.restype=w.HANDLE
        self.k.OpenProcess.restype=w.HANDLE
        self.h=w.HANDLE(self.k.CreateJobObjectW(None,None))
        if not self.h.value:
            raise c.WinError(c.get_last_error())

    def pids(self):
        class List(c.Structure):
            _fields_=[('assigned',w.DWORD),('count',w.DWORD),('ids',c.c_size_t*512)]
        buf=List()
        if not self.k.QueryInformationJobObject(self.h,3,c.byref(buf),c.sizeof(buf),None):
            raise c.WinError(c.get_last_error())
        need(buf.assigned==buf.count,'incomplete job enumeration')
        return list(buf.ids[:buf.count])

    def close(self):
        self.k.CloseHandle(self.h)

    def run(self, command, env, folder, diagnostic):
        # A one-byte barrier prevents spawning any application before job assignment.
        bootstrap="import sys,subprocess;sys.exit(subprocess.call(sys.argv[1:]) if sys.stdin.buffer.read(1)==b'x' else 125)"
        args=[sys.executable,'-c',bootstrap,*command]
        with (folder/'launcher.log').open('xb') as out, (folder/'ownership.jsonl').open('x') as log:
            with subprocess.Popen(args,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT,env=env) as p:
                if not self.k.AssignProcessToJobObject(self.h,w.HANDLE(int(p._handle))):
                    p.stdin.close()
                    raise c.WinError(c.get_last_error())
                need(p.pid in self.pids(),'ownership unavailable')
                p.stdin.write(b'x')
                p.stdin.close()
                while True:
                    ids=self.pids()
                    data=observe(self.k,ids) if diagnostic else {}
                    print(json.dumps(dict(at=utc(),owned=ids,**data)),file=log,flush=True)
                    try:
                        p.wait(timeout=2 if diagnostic else 10)
                        break
                    except subprocess.TimeoutExpired:
                        continue
                wait_empty(self.pids)
                print(json.dumps(dict(at=utc(),owned=[],exit=p.returncode)),file=log)
        return p.returncode


def counts(k, pid):
    handle=w.HANDLE(k.OpenProcess(0x1000,False,pid))
    if not handle.value:
        return {}
    try:
        size=w.DWORD(1024)
        name=c.create_unicode_buffer(1024)
        handles=w.DWORD()
        times=(c.c_ulonglong*4)()
        result={}
        if k.QueryFullProcessImageNameW(handle,0,name,c.byref(size)):
            result['image']=name.value.split('\\')[-1]
        if k.GetProcessHandleCount(handle,c.byref(handles)):
            result['handles']=handles.value
        if k.GetProcessTimes(handle,*[c.byref(times,8*i) for i in range(4)]):
            result['created_filetime']=times[0]
        return result
    finally:
        k.CloseHandle(handle)


def observe(k, ids):
    from collections import Counter
    stats={pid:counts(k,pid) for pid in ids}
    k.CreateToolhelp32Snapshot.restype=w.HANDLE
    snap=w.HANDLE(k.CreateToolhelp32Snapshot(4,0))
    if snap.value!=w.HANDLE(-1).value:
        try:
            entry=(w.DWORD*7)(28)
            ok=k.Thread32First(snap,c.byref(entry))
            threads=Counter()
            while ok:
                threads[entry[3]]+=1
                ok=k.Thread32Next(snap,c.byref(entry))
            for pid in ids:
                stats[pid]['threads']=threads[pid]
        finally:
            k.CloseHandle(snap)
    ip=c.WinDLL('iphlpapi')
    for name,fn,kind,width in [('tcp4',ip.GetExtendedTcpTable,5,6),('udp4',ip.GetExtendedUdpTable,1,3)]:
        size=w.DWORD(0)
        fn(None,c.byref(size),False,2,kind,0)
        buf=(w.DWORD*(1+size.value//4))()
        if fn(buf,c.byref(size),False,2,kind,0)==0:
            counts_by_pid=Counter(buf[width*i] for i in range(1,buf[0]+1))
            for pid in ids:
                stats[pid][name]=counts_by_pid[pid]
    return dict(samples=stats)
