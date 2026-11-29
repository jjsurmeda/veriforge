#!/usr/bin/env bash
# Pause (stop) the running AWS beta instance without destroying stacks or data.
#
#   ./stop.sh              gracefully stop containers and stop the EC2 instance
#   ./stop.sh --backup     take a DB backup to S3 before stopping
#   ./stop.sh --start      start a previously stopped EC2 instance back up
#   ./stop.sh --dry-run    print what it would do, call no AWS API
#
# Stopping pauses EC2 compute billing (~$0.04/h -> $0/h) while keeping the EBS
# volume, CloudFront distribution, ECR images, and SSM parameters intact.
# To tear down all billable resources completely, use ./down.sh (or ./down.sh --all).

set -euo pipefail

INFRA_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$INFRA_DIR/.." && pwd)"
cd "$REPO_ROOT"

REGION="${AWS_REGION:-ap-southeast-1}"
PROJECT_TAG="veriforge"

BACKUP=0
START=0
DRY_RUN=0
for arg in "$@"; do
  case "$arg" in
    --backup) BACKUP=1 ;;
    --start) START=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown argument: $arg" >&2; sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
  esac
done

say() { printf '%s\n' "$*"; }
step() { say ""; say "==> $*"; }
die() { printf 'FAIL: %s\n' "$*" >&2; exit 1; }
run() { if [ "$DRY_RUN" -eq 1 ]; then printf '  would run: %s\n' "$*"; else "$@"; fi; }

# ----------------------------------------------------------------- resume ---

if [ "$START" -eq 1 ]; then
  step "finding stopped instance tagged project=$PROJECT_TAG in $REGION"
  if [ "$DRY_RUN" -eq 1 ]; then
    say "  would run: aws ec2 describe-instances --region $REGION --filters Name=tag:project,Values=$PROJECT_TAG Name=instance-state-name,Values=stopped"
    say "  would run: aws ec2 start-instances --region $REGION --instance-ids <instance-id>"
    say "  would run: aws ec2 wait instance-running --region $REGION --instance-ids <instance-id>"
    exit 0
  fi

  INSTANCE_ID="$(aws ec2 describe-instances --region "$REGION" \
    --filters "Name=tag:project,Values=$PROJECT_TAG" "Name=instance-state-name,Values=stopped" \
    --query 'Reservations[0].Instances[0].InstanceId' --output text 2>/dev/null || true)"
  if [ -z "$INSTANCE_ID" ] || [ "$INSTANCE_ID" = "None" ]; then
    die "no stopped instance tagged project=$PROJECT_TAG found in $REGION"
  fi

  step "starting instance $INSTANCE_ID"
  aws ec2 start-instances --region "$REGION" --instance-ids "$INSTANCE_ID" >/dev/null
  aws ec2 wait instance-running --region "$REGION" --instance-ids "$INSTANCE_ID"
  say "    instance $INSTANCE_ID is running (containers auto-start; run ./infra/status.sh to verify /healthz)"
  exit 0
fi

# ------------------------------------------------------------------- stop ---

step "finding running instance tagged project=$PROJECT_TAG in $REGION"
if [ "$DRY_RUN" -eq 1 ]; then
  say "  would run: aws ec2 describe-instances --region $REGION --filters Name=tag:project,Values=$PROJECT_TAG Name=instance-state-name,Values=running"
  if [ "$BACKUP" -eq 1 ]; then
    say "  would run: aws ssm send-command --document-name AWS-RunShellScript /opt/veriforge/backup.sh"
  fi
  say "  would run: aws ssm send-command --document-name AWS-RunShellScript 'docker compose -f /opt/veriforge/compose.prod.yaml stop'"
  say "  would run: aws ec2 stop-instances --region $REGION --instance-ids <instance-id>"
  say "  would run: aws ec2 wait instance-stopped --region $REGION --instance-ids <instance-id>"
  exit 0
fi

INSTANCE_ID="$(aws ec2 describe-instances --region "$REGION" \
  --filters "Name=tag:project,Values=$PROJECT_TAG" "Name=instance-state-name,Values=running" \
  --query 'Reservations[0].Instances[0].InstanceId' --output text 2>/dev/null || true)"

if [ -z "$INSTANCE_ID" ] || [ "$INSTANCE_ID" = "None" ]; then
  say "    no running instance tagged project=$PROJECT_TAG in $REGION (already stopped or down)."
  exit 0
fi
say "    found $INSTANCE_ID"

if [ "$BACKUP" -eq 1 ]; then
  step "taking database backup before stopping"
  CMD="$(aws ssm send-command --region "$REGION" --instance-ids "$INSTANCE_ID" \
    --document-name AWS-RunShellScript \
    --parameters 'commands=[/opt/veriforge/backup.sh]' \
    --query 'Command.CommandId' --output text)"
  say "    waiting for backup (command $CMD)"
  for _ in $(seq 1 60); do
    STATUS="$(aws ssm get-command-invocation --region "$REGION" --command-id "$CMD" \
      --instance-id "$INSTANCE_ID" --query Status --output text 2>/dev/null || echo "Pending")"
    case "$STATUS" in
      Success) say "    backup uploaded"; break ;;
      Failed|Timeout|Cancelled|Aborted)
        die "backup reported $STATUS; aborting stop so you can inspect" ;;
    esac
    sleep 5
  done
fi

step "gracefully stopping containers on $INSTANCE_ID"
STOP_CMD="$(aws ssm send-command --region "$REGION" --instance-ids "$INSTANCE_ID" \
  --document-name AWS-RunShellScript \
  --parameters 'commands=["docker compose -f /opt/veriforge/compose.prod.yaml stop || true"]' \
  --query 'Command.CommandId' --output text 2>/dev/null || true)"
if [ -n "$STOP_CMD" ]; then
  for _ in $(seq 1 24); do
    STATUS="$(aws ssm get-command-invocation --region "$REGION" --command-id "$STOP_CMD" \
      --instance-id "$INSTANCE_ID" --query Status --output text 2>/dev/null || echo "Pending")"
    case "$STATUS" in
      Success|Failed|Timeout|Cancelled|Aborted)
        say "    container stop finished ($STATUS)"
        break ;;
    esac
    sleep 5
  done
fi

step "stopping EC2 instance $INSTANCE_ID"
aws ec2 stop-instances --region "$REGION" --instance-ids "$INSTANCE_ID" >/dev/null
aws ec2 wait instance-stopped --region "$REGION" --instance-ids "$INSTANCE_ID"

step "done"
say "  instance $INSTANCE_ID is stopped. EC2 compute billing is paused."
say "  Resume with:  ./infra/stop.sh --start"
say "  Destroy all:  ./infra/down.sh --all"
