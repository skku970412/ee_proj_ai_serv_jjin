#!/usr/bin/env python3
import json, subprocess, os, time, socket, getpass, shutil, sys

ARTIFACT = os.environ.get("ARTIFACT", "artifacts/artifact.json")

def sh(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.STDOUT).strip()
    except subprocess.CalledProcessError as e:
        return ""

def pyver():
    return sh(f'{sys.executable} -V')

def pyshow(mod):
    code = f"import {mod}; print(getattr({mod}, '__version__', 'unknown'))"
    try:
        out = subprocess.check_output([sys.executable, "-c", code], text=True).strip()
        return out
    except Exception:
        return ""

def main():
    if not os.path.exists(ARTIFACT):
        os.makedirs(os.path.dirname(ARTIFACT), exist_ok=True)
        with open(ARTIFACT, "w") as f: f.write("{}")

    data = {}
    try:
        data = json.load(open(ARTIFACT, "r"))
    except Exception:
        data = {}

    data.setdefault("meta", {})
    data["meta"]["created_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    data["meta"]["host"] = socket.gethostname()
    data["meta"]["user"] = getpass.getuser()

    data.setdefault("env", {})
    data["env"]["python"] = pyver()
    data["env"]["vllm"] = pyshow("vllm")
    data["env"]["lmcache"] = pyshow("lmcache")
    data["env"]["driver"] = sh("nvidia-smi --query-gpu=driver_version --format=csv,noheader | head -n1")
    data["env"]["cuda"] = sh("nvidia-smi | head -n1")

    # GPU list
    gpus = sh("nvidia-smi -L")
    data.setdefault("hardware", {})
    data["hardware"]["gpus"] = gpus.splitlines() if gpus else []

    with open(ARTIFACT, "w") as f:
        json.dump(data, f, indent=2)
    print("Updated", ARTIFACT)

if __name__ == "__main__":
    main()
