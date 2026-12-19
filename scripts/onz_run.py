"""Short local commands for the Warsaw facade batch and review stills."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe")


def check(condition, message):
    if not condition:
        raise SystemExit(message)


def sheet(paths):
    import os
    with os.add_dll_directory(str(Path(sys.executable).parents[2] / "bin")):
        from PIL import Image
        columns = min(2, len(paths))
        canvas = Image.new("RGB", (360*columns, 216*((len(paths)+1)//2)), "#202226")
        for i, path in enumerate(paths):
            with Image.open(path) as im:
                im.thumbnail((360, 216))
                canvas.paste(im, (360*(i%2)+(360-im.width)//2, 216*(i//2)+(216-im.height)//2))
        return canvas


def available_gib():
    # MEMORYSTATUSEX starts with two DWORDs followed by seven DWORDLONGs.
    memory = (ctypes.c_ulonglong*8)()
    memory[0] = ctypes.sizeof(memory)
    check(ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)), "Memory check failed")
    return memory[2]/2**30


def run(mode, manifest, tag, shots):
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    context = spec.get("profile")=="warsaw_context"
    check(mode!="resume" or context,"Resume requires a context manifest")
    verify = mode == "verify"
    check(bool(shots) != verify, "Pass views only for preview or final.")
    valid = set(spec["views"]) | ({"control"} if "detail" in spec["views"] else set())
    check(set(shots)<=valid and len(shots)==len(set(shots)), "Choose distinct views from "+str(sorted(valid)))
    scene = OUT / (tag+".blend")
    report = OUT / "diagnostics" / (tag+".json")
    source = scene if verify else OUT / spec["base"]
    check(source.is_file() and BLENDER.is_file(), f"Check Blender or {source}")
    if verify and not context:
        check(report.is_file(), f"Missing {report}")
    elif not verify:
        targets = [scene,report]+[OUT/"renders"/f"{tag}_{v}.png" for v in shots if mode!="resume"]
        for path in targets:
            check(not path.exists(), f"Choose a fresh tag. Found {path}")
    low = available_gib()
    floor = float(os.environ.get("ONZ_MIN_FREE_GIB", "4.1"))   # user may lower the guard for unattended runs
    check(low >= (5 if verify else 5.75)-(4.1-floor), f"Low free RAM for Blender ({low:.2f} GiB)")
    logs = OUT / "logs"
    logs.mkdir(exist_ok=True)
    log = logs / f"{tag}_{mode}_{time.time_ns()}.txt"
    cmd = [BLENDER,"-b","--factory-startup","--disable-autoexec",source,"--python-exit-code","1",
           "-P",ROOT/"scripts"/("onz_context_render.py" if context else "facade_batch.py"),"--",manifest,tag,mode,*shots]
    start = time.monotonic()
    with log.open("xb") as stream, subprocess.Popen(
            cmd,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT) as job:
        while job.poll() is None:
            low = min(low,available_gib())
            if low<floor:
                job.terminate()
                job.wait()
                raise SystemExit(f"Stopped Blender to preserve free RAM ({low:.2f} GiB). See {log}")
            time.sleep(.25)
        code = job.returncode
    print(f"Minimum sampled free memory {low:.2f} GiB")
    print(f"{mode} exit {code}, {time.monotonic()-start:.1f}s, {log.relative_to(ROOT)}")
    if code:
        lines = log.read_text(encoding="utf-8",errors="replace").splitlines()
        first = max((i for i,line in enumerate(lines) if "Traceback (" in line),default=-12)
        print("\n".join(lines[first:])[-1200:])
        raise SystemExit(code)
    with log.open(encoding="utf-8",errors="replace") as stream:
        checks = [line.strip() for line in stream if line.startswith(("Batch checked","Verified packed","Details ","Context "))]
    if context:
        print(" | ".join(checks))
    if not context and mode!="final":
        print(f"{len(checks)} checks", " | ".join(x[14:] for x in checks)[:380])
    if shots:
        print(f"output/renders/{tag}_{{{','.join(shots)}}}.png")
    if mode in ("final","resume"):
        print(scene.relative_to(ROOT),manifest.name if context else report.relative_to(ROOT))
        run("verify",manifest,tag,[])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=["preview","final","verify","sheet","resume"])
    parser.add_argument("tag")
    parser.add_argument("inputs",nargs="+",help="Manifest then views, or 1–4 render stems for sheet")
    args = parser.parse_args()
    check(re.fullmatch(r"[a-zA-Z0-9_]+",args.tag),"Invalid output tag")
    if args.mode=="sheet":
        check(len(args.inputs)<=4 and all(Path(s).name==s for s in args.inputs),"Use 1–4 render stems")
        dest = OUT/"diagnostics"/(args.tag+".jpg")
        check(not dest.exists(), f"Choose a fresh sheet name. Found {dest}")
        image = sheet([OUT/"renders"/(s+".png") for s in args.inputs])
        with dest.open("xb") as stream:
            image.save(stream,"JPEG",quality=90)
        print(dest)
    else:
        run(args.mode,Path(args.inputs[0]).resolve(),args.tag,args.inputs[1:])


if __name__=="__main__":
    main()
