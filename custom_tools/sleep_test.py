import time, json

def run(args):
    n = int(args.get("seconds", 10))
    time.sleep(n)
    return {"ok": True, "slept": n}
