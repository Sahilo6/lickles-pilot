"""Switch the app off between demos, and on again. Run from lickles-ops/:

    .venv/bin/python deploy/pause.py off      # stops the app server; the address stays the same
    .venv/bin/python deploy/pause.py on       # starts it again (about 2 to 4 minutes)
    .venv/bin/python deploy/pause.py          # says whether it is on or off

Off stops the Fargate task, which is the part billed by the hour for the app itself.
The load balancer and its addresses stay, so the HTTPS address does not change, and they
are still billed while the app is off. The workbooks, fetched files and saved login stay in
S3. When the app comes back on it starts again from sales to 14 Dec, as after any restart.
"""
from __future__ import annotations

import sys
import time
import urllib.error
import urllib.request

import boto3

NAME, REGION = "lickles-ops", "ap-south-1"
ecs = boto3.client("ecs", region_name=REGION)


def service_arn() -> str:
    for page in ecs.get_paginator("list_services").paginate(cluster="default"):
        for arn in page["serviceArns"]:
            if arn.rsplit("/", 1)[-1] == NAME:
                return arn
    sys.exit("No lickles-ops service. Run deploy/deploy.py first.")


def state(arn: str) -> tuple[int, int, str]:
    svc = ecs.describe_services(cluster="default", services=[arn])["services"][0]
    url = ""
    for cfg in ecs.describe_express_gateway_service(serviceArn=arn)["service"].get("activeConfigurations", []):
        for path in cfg.get("ingressPaths", []):
            url = path["endpoint"]
    if url and not url.startswith("http"):
        url = f"https://{url}"
    return svc["desiredCount"], svc["runningCount"], url


def scale(arn: str, n: int):
    ecs.update_express_gateway_service(serviceArn=arn, scalingTarget={
        "minTaskCount": n, "maxTaskCount": n,
        "autoScalingMetric": "AVERAGE_CPU", "autoScalingTargetValue": 80})


def answers(url: str) -> bool:
    try:
        return urllib.request.urlopen(url.rstrip("/") + "/healthz", timeout=8).status == 200
    except (urllib.error.URLError, OSError):
        return False


if __name__ == "__main__":
    want = (sys.argv[1:] or ["status"])[0]
    arn = service_arn()
    desired, running, url = state(arn)
    if want == "status":
        print(f"The app is {'ON' if running else 'OFF'} ({running} task running).")
        print(f"Address: {url}")
        sys.exit(0)
    if want not in ("on", "off"):
        sys.exit(__doc__)
    n = 1 if want == "on" else 0
    if desired == n and running == n:
        print(f"Already {want}.")
        sys.exit(0)
    scale(arn, n)
    print(f"Switching {want}...", flush=True)
    deadline = time.time() + 900
    while time.time() < deadline:
        time.sleep(15)
        desired, running, url = state(arn)
        if n == 0 and running == 0:
            print("Off. The address stays the same; run 'pause.py on' before the next demo.")
            sys.exit(0)
        if n == 1 and running == 1 and answers(url):
            print(f"On. {url} (sales start again at 14 Dec)")
            sys.exit(0)
    sys.exit(f"Still switching after 15 minutes: {running} running. Check the ECS console.")
