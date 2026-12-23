"""Puts the app on AWS (ECS Express Mode, Mumbai). Run from lickles-ops/:

    .venv/bin/python deploy/deploy.py            # first time, and again after any code change

What it makes, all named lickles-ops:
  - an ECR repository and one container image (no client data inside)
  - a private, encrypted S3 bucket with the three workbooks under real/
  - no app password: removed on 23 Dec 2026 so the client can open the link directly.
    To put one back, store /lickles-ops/LICKLES_PASSWORD in Parameter Store and restart the task.
  - three IAM roles (task, execution, infrastructure)
  - one ECS Express Mode service: 0.5 vCPU, 1 GB, ARM64, exactly one task, HTTPS address
  - an ECR rule that keeps the last 3 images, and 14 days of logs

deploy/pause.py switches the app off between demos and on again.
deploy/teardown.py removes all of it.
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

NAME = "lickles-ops"
REGION = "ap-south-1"
HERE = Path(__file__).resolve().parent.parent
PREFIX = f"/{NAME}/"
TAGS = [{"key": "app", "value": NAME}]

sess = boto3.Session(region_name=REGION)
ACCOUNT = sess.client("sts").get_caller_identity()["Account"]
BUCKET = f"{NAME}-{ACCOUNT}-{REGION}"
ecr, s3, ssm, iam, ecs, logs = (sess.client(x) for x in ("ecr", "s3", "ssm", "iam", "ecs", "logs"))
# Measured on 21 Dec 2026 with a full robot fetch: peak memory 352 MB, and every check passed
# at 0.5 vCPU. At 0.25 vCPU a fetch timed out, so 0.5 vCPU and 1 GB is the smallest safe size.
CPU, MEMORY = "512", "1024"
KEEP_IMAGES, LOG_DAYS = 3, 14


def say(msg):
    print(f"[deploy] {msg}", flush=True)


def sh(*cmd, stdin: bytes | None = None):
    subprocess.run(cmd, check=True, input=stdin, cwd=HERE)


def image() -> str:
    try:
        ecr.create_repository(repositoryName=NAME, imageScanningConfiguration={"scanOnPush": True},
                              encryptionConfiguration={"encryptionType": "AES256"})
        say("ECR repository made")
    except ClientError as e:
        if e.response["Error"]["Code"] != "RepositoryAlreadyExistsException":
            raise
    registry = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com"
    tag = time.strftime("%Y%m%d-%H%M%S")
    uri = f"{registry}/{NAME}:{tag}"
    token = ecr.get_authorization_token()["authorizationData"][0]["authorizationToken"]
    user, _, pw = base64.b64decode(token).decode().partition(":")
    sh("docker", "login", "--username", user, "--password-stdin", registry, stdin=pw.encode())
    say("building the image (the first build takes a few minutes)")
    sh("docker", "build", "--platform", "linux/arm64", "-t", uri, ".")
    sh("docker", "push", uri)
    say(f"image pushed, tag {tag}")
    return uri


def bucket():
    try:
        s3.head_bucket(Bucket=BUCKET)
    except ClientError:
        s3.create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": REGION})
        say("S3 bucket made")
    s3.put_public_access_block(Bucket=BUCKET, PublicAccessBlockConfiguration={
        "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
    s3.put_bucket_encryption(Bucket=BUCKET, ServerSideEncryptionConfiguration={
        "Rules": [{"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}]})
    s3.put_bucket_policy(Bucket=BUCKET, Policy=json.dumps({"Version": "2012-10-17", "Statement": [{
        "Sid": "HttpsOnly", "Effect": "Deny", "Principal": "*", "Action": "s3:*",
        "Resource": [f"arn:aws:s3:::{BUCKET}", f"arn:aws:s3:::{BUCKET}/*"],
        "Condition": {"Bool": {"aws:SecureTransport": "false"}}}]}))
    data = HERE / "data" / "real"
    for f in sorted(data.glob("*.xlsx")):
        s3.upload_file(str(f), BUCKET, f"real/{f.name}", ExtraArgs={"ServerSideEncryption": "AES256"})
    say(f"workbooks copied to the private bucket: {len(list(data.glob('*.xlsx')))}")


def role(name: str, service: str, managed: list[str], inline: dict | None = None) -> str:
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": service},
                                                     "Action": "sts:AssumeRole"}]}
    try:
        arn = iam.create_role(RoleName=name, AssumeRolePolicyDocument=json.dumps(trust),
                              Tags=[{"Key": "app", "Value": NAME}])["Role"]["Arn"]
        say(f"role {name} made")
        time.sleep(8)      # new roles take a moment to be usable
    except ClientError as e:
        if e.response["Error"]["Code"] != "EntityAlreadyExists":
            raise
        arn = iam.get_role(RoleName=name)["Role"]["Arn"]
    for m in managed:
        iam.attach_role_policy(RoleName=name, PolicyArn=m)
    if inline:
        iam.put_role_policy(RoleName=name, PolicyName=f"{NAME}-access", PolicyDocument=json.dumps(inline))
    return arn


def roles() -> dict:
    task_policy = {"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": f"arn:aws:s3:::{BUCKET}/*"},
        {"Effect": "Allow", "Action": "s3:ListBucket", "Resource": f"arn:aws:s3:::{BUCKET}"},
        {"Effect": "Allow", "Action": "ssm:GetParametersByPath",
         "Resource": f"arn:aws:ssm:{REGION}:{ACCOUNT}:parameter/{NAME}"},
        {"Effect": "Allow", "Action": "ssm:GetParametersByPath",
         "Resource": f"arn:aws:ssm:{REGION}:{ACCOUNT}:parameter/{NAME}/*"},
        {"Effect": "Allow", "Action": "bedrock:InvokeModel", "Resource": [
            "arn:aws:bedrock:*::foundation-model/anthropic.claude-haiku-*",
            f"arn:aws:bedrock:*:{ACCOUNT}:inference-profile/*anthropic.claude-haiku-*"]},
    ]}
    return {
        "task": role(f"{NAME}-task", "ecs-tasks.amazonaws.com", [], task_policy),
        "exec": role(f"{NAME}-exec", "ecs-tasks.amazonaws.com",
                     ["arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"]),
        "infra": role(f"{NAME}-infra", "ecs.amazonaws.com",
                      ["arn:aws:iam::aws:policy/service-role/AmazonECSInfrastructureRoleforExpressGatewayServices"]),
    }


def find_service() -> str | None:
    for page in ecs.get_paginator("list_services").paginate(cluster="default"):
        for arn in page["serviceArns"]:
            if arn.rsplit("/", 1)[-1] == NAME:
                return arn
    return None


def service(uri: str, r: dict) -> str:
    container = {
        "image": uri, "containerPort": 8080,
        "environment": [{"name": "LICKLES_S3_BUCKET", "value": BUCKET},
                        {"name": "LICKLES_SSM_PREFIX", "value": PREFIX},
                        {"name": "AWS_DEFAULT_REGION", "value": REGION}],
    }
    common = dict(primaryContainer=container, executionRoleArn=r["exec"], taskRoleArn=r["task"],
                  healthCheckPath="/healthz", cpu=CPU, memory=MEMORY,
                  # the data is held in memory, so there must be exactly one task
                  scalingTarget={"minTaskCount": 1, "maxTaskCount": 1,
                                 "autoScalingMetric": "AVERAGE_CPU", "autoScalingTargetValue": 80})
    try:
        ecs.create_cluster(clusterName="default")
    except ClientError:
        pass
    arn = find_service()
    if arn:
        ecs.update_express_gateway_service(serviceArn=arn, **common)
        say("service updated with the new image")
    else:
        arn = ecs.create_express_gateway_service(serviceName=NAME, cluster="default", cpuArchitecture="ARM64",
                                                 infrastructureRoleArn=r["infra"], tags=TAGS, **common)["service"]["serviceArn"]
        say("service made; AWS now sets up the load balancer and HTTPS (about 5 to 10 minutes)")
    return arn


def tidy():
    """Old images and logs cost a little every month. Keep only what is useful."""
    rule = {"rules": [{"rulePriority": 1, "description": f"keep the last {KEEP_IMAGES} images",
                       "selection": {"tagStatus": "any", "countType": "imageCountMoreThan",
                                     "countNumber": KEEP_IMAGES},
                       "action": {"type": "expire"}}]}
    ecr.put_lifecycle_policy(repositoryName=NAME, lifecyclePolicyText=json.dumps(rule))
    for page in logs.get_paginator("describe_log_groups").paginate(logGroupNamePrefix=f"/aws/ecs/default/{NAME}"):
        for g in page["logGroups"]:
            if g.get("retentionInDays") != LOG_DAYS:
                logs.put_retention_policy(logGroupName=g["logGroupName"], retentionInDays=LOG_DAYS)
    say(f"kept the last {KEEP_IMAGES} images and {LOG_DAYS} days of logs")


def wait_url(arn: str) -> str:
    import urllib.error
    import urllib.request
    url, deadline = "", time.time() + 1500
    while time.time() < deadline:
        svc = ecs.describe_express_gateway_service(serviceArn=arn)["service"]
        for cfg in svc.get("activeConfigurations", []):
            for path in cfg.get("ingressPaths", []):
                url = path["endpoint"]
        if url:
            full = url if url.startswith("http") else f"https://{url}"
            try:
                if urllib.request.urlopen(full.rstrip("/") + "/healthz", timeout=8).status == 200:
                    return full
            except (urllib.error.URLError, OSError):
                pass
        time.sleep(20)
    return url


if __name__ == "__main__":
    if not (HERE / "data" / "real" / "tracker.xlsx").exists():
        sys.exit("The three workbooks must be in data/real/ first.")
    uri = image()
    bucket()
    r = roles()
    arn = service(uri, r)
    tidy()
    say("waiting for the address to answer")
    url = wait_url(arn)
    say(f"address: {url or 'not ready yet; run deploy/status.py in a few minutes'}")
    say("no password: anyone with the address can open the app")
