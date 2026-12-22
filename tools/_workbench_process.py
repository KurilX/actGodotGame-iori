"""Windows venv shims may launch a second PID. Identify the actual server process."""
import os
from pathlib import Path
import runpy
import sys


def main():
    receipt = Path(sys.argv[1])
    entry = Path(sys.argv[2]).resolve()
    tools = Path(__file__).resolve().parent
    if entry.parent != tools or entry.name not in {
        "hub_server.py","layout_server.py","sheet_studio_server.py","video_kframe_server.py","ark_gen_server.py"
    }:
        raise ValueError("unexpected station entrypoint")
    # The launcher chooses a fresh per-run name. Write before executing the station.
    with receipt.open("x", encoding="ascii") as fp:
        fp.write(str(os.getpid()))
    sys.argv = [str(entry), *sys.argv[3:]]
    runpy.run_path(str(entry), run_name="__main__")


if __name__ == "__main__":
    main()
