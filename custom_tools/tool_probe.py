import json, os, subprocess, datetime

def run(args):
    step = int(args.get("step", 1))
    out = {"step": step}
    ws = os.getcwd()
    out["cwd"] = ws

    if step == 1:
        # plain file write
        f = os.path.join(ws, "probe1.txt")
        with open(f, "w") as fh:
            fh.write("ok")
        out["file_written"] = f
    if step == 2:
        # plain subprocess.run (like gpt_diag did successfully)
        r = subprocess.run(["/usr/bin/python3", "-c", "print('child ok')"],
                           capture_output=True, text=True, timeout=20)
        out["subprocess_run"] = {"rc": r.returncode, "stdout": r.stdout.strip()}
    if step == 3:
        # Popen detached
        f = os.path.join(ws, "probe3.txt")
        proc = subprocess.Popen(["/usr/bin/python3", "-c",
                                 "import time; time.sleep(1)"],
                                cwd=ws, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        out["popen"] = {"pid": proc.pid}
    if step == 4:
        # Popen a script FILE (like the real driver)
        dp = os.path.join(ws, "probe4_driver.py")
        with open(dp, "w") as fh:
            fh.write("import time, os\ntime.sleep(1)\nopen(os.path.join(os.getcwd(),'probe4_done.txt'),'w').write('ok')\n")
        proc = subprocess.Popen(["/usr/bin/python3", dp], cwd=ws,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        out["popen_script"] = {"pid": proc.pid}
    if step == 5:
        # Popen + wait 3s + check marker
        dp = os.path.join(ws, "probe5_driver.py")
        with open(dp, "w") as fh:
            fh.write("import time, os\ntime.sleep(2)\nopen(os.path.join(os.getcwd(),'probe5_done.txt'),'w').write('ok')\n")
        p5 = os.path.join(ws, "probe5_done.txt")
        if os.path.exists(p5):
            os.remove(p5)
        proc = subprocess.Popen(["/usr/bin/python3", dp], cwd=ws,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                start_new_session=True)
        import time
        time.sleep(4)
        out["marker_exists"] = os.path.exists(p5)
    return out
