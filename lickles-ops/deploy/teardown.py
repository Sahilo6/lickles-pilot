"""Removes everything deploy.py made. Run from lickles-ops/:

    .venv/bin/python deploy/teardown.py           # asks before deleting
    .venv/bin/python deploy/teardown.py --yes

The bucket (with its copy of the workbooks) and the Parameter Store entries go too.
The workbooks on this laptop in data/real/ are not touched.
"""
from __future__ import annotations

import sys
import time

import boto3
from botocore.exceptions import ClientError

NAME, REGION = "lickles-ops", "ap-south-1"
sess = boto3.Session(region_name=REGION)
ACCOUNT = sess.client("sts").get_caller_identity()["Account"]
BUCKET = f"{NAME}-{ACCOUNT}-{REGION}"
ecr, s3, ssm, iam, ecs, logs = (sess.client(x) for x in ("ecr", "s3", "ssm", "iam", "ecs", "logs"))


def step(what, fn):
    try:
        fn()
        print(f"[teardown] {what}: removed")
    except ClientError as e:
        print(f"[teardown] {what}: {e.response['Error']['Code']}")


def service():
    for page in ecs.get_paginator("list_services").paginate(cluster="default"):
        for arn in page["serviceArns"]:
            if arn.rsplit("/", 1)[-1] == NAME:
                ecs.delete_express_gateway_service(serviceArn=arn)
                for _ in range(60):          # the load balancer goes with the service
                    time.sleep(15)
                    try:
                        st = ecs.describe_express_gateway_service(serviceArn=arn)["service"]["status"]["statusCode"]
                    except ClientError:
                        return
                    if st == "INACTIVE":
                        return
                return


def bucket():
    b = boto3.resource("s3", region_name=REGION).Bucket(BUCKET)
    b.objects.all().delete()
    b.delete()


def params():
    names = [p["Name"] for page in ssm.get_paginator("get_parameters_by_path").paginate(Path=f"/{NAME}/")
             for p in page["Parameters"]]
    for i in range(0, len(names), 10):
        ssm.delete_parameters(Names=names[i:i + 10])


def role(name):
    def go():
        for p in iam.list_attached_role_policies(RoleName=name)["AttachedPolicies"]:
            iam.detach_role_policy(RoleName=name, PolicyArn=p["PolicyArn"])
        for p in iam.list_role_policies(RoleName=name)["PolicyNames"]:
            iam.delete_role_policy(RoleName=name, PolicyName=p)
        iam.delete_role(RoleName=name)
    return go


if __name__ == "__main__":
    if "--yes" not in sys.argv:
        if input(f"Delete the {NAME} service, image, bucket {BUCKET}, parameters and roles? Type yes: ").strip() != "yes":
            sys.exit("Nothing deleted.")
    step("ECS service and its load balancer", service)
    step("ECR repository and images", lambda: ecr.delete_repository(repositoryName=NAME, force=True))
    step("S3 bucket", bucket)
    step("Parameter Store entries", params)
    for r in ("task", "exec", "infra"):
        step(f"role {NAME}-{r}", role(f"{NAME}-{r}"))
    print("[teardown] Check the ECS and EC2 load balancer pages once to confirm nothing is left running.")
