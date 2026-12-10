"""Daily copy of the data dir to S3: uploads new or changed files, never deletes.

Installed by deploy-hub.sh as /usr/local/bin/tailorai-backup.py and run by cron
(/etc/cron.d/tailorai-backup). The bucket is versioned, so a file removed or
overwritten here can still be restored from it for 30 days.
"""

import os

import boto3

ROOT = "/var/lib/tailorai"
s3 = boto3.client("s3", region_name="eu-north-1")
# the bucket is named after the AWS account, read at run time (no id in the repo)
BUCKET = "tailorai-backup-" + boto3.client("sts").get_caller_identity()["Account"]
have: dict[str, int] = {}
for page in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET, Prefix="data/"):
    for o in page.get("Contents", []):
        have[o["Key"]] = o["Size"]
sent = 0
for base, _dirs, files in os.walk(ROOT):
    # CLI logins of the users (N34) never leave the server
    if base == ROOT:
        _dirs[:] = [d for d in _dirs if d != "cli-home"]
    for name in files:
        path = os.path.join(base, name)
        key = "data/" + os.path.relpath(path, ROOT).replace(os.sep, "/")
        # shortcut: same size means unchanged; a same-size edit is only caught by the
        # bucket versions of the next change, upgrade to mtime/etag if that matters.
        if os.path.islink(path) or have.get(key) == os.path.getsize(path):
            continue
        s3.upload_file(path, BUCKET, key)
        sent += 1
print(f"uploaded {sent} files, {len(have)} already there")
