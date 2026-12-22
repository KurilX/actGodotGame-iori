"""Portable start/stop contract on Windows; never touches an existing service."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import pytest

TOOLS=Path(__file__).resolve().parents[1]
pytestmark=pytest.mark.skipif(sys.platform!="win32",reason="Windows launcher")
PORTS=[8760,8777,8778,8779,8791]
SCRIPTS=["hub_server.py","layout_server.py","sheet_studio_server.py","video_kframe_server.py","ark_gen_server.py"]


def test_relocated_port_conflict_ownership_and_explicit_interpreter(tmp_path):
    project=tmp_path/"moved workbench"/"tools";project.mkdir(parents=True)
    launcher=project/"start_workbenches.ps1"
    # Replace only fixed service ports in the disposable copy; real workstation ports are never used.
    source=(TOOLS/launcher.name).read_text(encoding="ascii")
    shutil.copyfile(TOOLS/"_workbench_process.py",project/"_workbench_process.py")
    # Tiny non-production listeners, not the real stations. Track child PIDs by private files.
    fake=("import os,pathlib,socket,sys,time\n"
          "with socket.socket() as s:\n"
          " s.bind(('127.0.0.1',int(sys.argv[-1])));s.listen()\n"
          " pathlib.Path(__file__).with_suffix('.pid').write_text(str(os.getpid()))\n"
          " time.sleep(90)\n")
    for name in SCRIPTS:(project/name).write_text(fake)
    env={**os.environ,"LOCALAPPDATA":str(tmp_path/"state")}
    shell=shutil.which("pwsh") or shutil.which("powershell")
    def run(*args):
        return subprocess.run([shell,"-NoProfile","-File",str(launcher),*args],env=env,
                              capture_output=True,text=True,timeout=100)
    sockets=[]
    try:
        for port in PORTS:
            s=socket.socket();sockets.append(s);s.bind(("127.0.0.1",0))
            source=source.replace(f"Port={port};",f"Port={s.getsockname()[1]};")
        launcher.write_text(source,encoding="ascii")
        external=sockets[0];external.listen()
        for s in sockets[1:]:s.close()
        bad=run("-Check","-Python",str(tmp_path/"missing.exe"))
        assert bad.returncode!=0 and "[blocked]" in bad.stdout
        check=run("-Check","-Python",sys.executable)
        assert check.returncode==0 and "external/conflict" in check.stdout and "[ready] sheet" in check.stdout,check.stdout+check.stderr
        up=run("-Python",sys.executable)
        assert up.returncode==0 and up.stdout.count("[up]")==4,up.stdout+up.stderr
        first={p.name:p.read_bytes() for p in project.glob("*.pid")}
        again=run("-Python",sys.executable);assert again.returncode==0 and again.stdout.count("[keep]")==5
        assert {p.name:p.read_bytes() for p in project.glob("*.pid")}==first
        down=run("-Stop");assert down.returncode==0 and down.stdout.count("[stop]")==4
        assert external.fileno()>=0
        client=socket.create_connection(external.getsockname(),timeout=2);client.close()
    finally:
        for s in sockets:s.close()
        # Test processes have a 90s maximum lifetime even if the launcher fails.
