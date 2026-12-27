"""Read-only-by-default terminal view for tenant-authorized operators."""
import argparse
from getpass import getpass
from uuid import UUID,uuid4

import httpx


def display(items):
    print("ID                                    STATE           ATTEMPT   CYCLE    REV  CODE                   REPLAY")
    for row in items:
        print(f"{row['id']}  {row['status']:14}  {row['attempt']:7}  {row.get('cycle_used','-'):>6}  "
              f"{row.get('revision','-'):>5}  {row.get('code') or '-':21}  {'yes' if row.get('replayable') else '-'}")
        print("   event",row["event_id"],"job",row.get("job_id") or "-", "PAUSED" if row.get("paused") else "")
        print("   correlation",row["correlation_id"]," deadline",row.get("deadline") or "-",
              " available",row.get("available_at") or "-")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("base",help="Private HTTPS base including /internal/v1")
    parser.add_argument("kind",choices=["outbox","jobs","alerts"])
    parser.add_argument("--state")
    parser.add_argument("--retry",type=UUID)
    parser.add_argument("--revision",type=int)
    parser.add_argument("--reason",choices=["dependency_restored","capacity_restored","timeout_resolved"])
    parser.add_argument("--key",type=UUID)
    parser.add_argument("--ca",help="Trusted lab CA bundle")
    args=parser.parse_args()
    if not args.base.startswith("https://"):
        parser.error("HTTPS required")
    if args.retry and (args.kind=="alerts" or not args.reason or not args.revision):
        parser.error("A job or event, revision and remediation reason are required")
    token=getpass("Short-lived operator token: ")
    with httpx.Client(headers={"Authorization":"Bearer "+token},timeout=5,
                      verify=args.ca or True,trust_env=False) as c:
        url=args.base.rstrip("/")+"/"+args.kind
        if args.retry:
            k=args.key or uuid4()
            print("Request key",k)
            response=c.post(url+"/"+str(args.retry)+"/retry",headers={"Idempotency-Key":str(k)},
                            json={"expected_revision":args.revision,"reason":args.reason})
            response.raise_for_status()
            print("Scheduled",response.json()["id"])
            return
        params={"state":args.state} if args.state else {}
        while True:
            response=c.get(url,params=params)
            response.raise_for_status()
            result=response.json()
            display(result["items"])
            if not result["next_cursor"]:
                break
            params["cursor"]=result["next_cursor"]


if __name__=="__main__":
    main()
