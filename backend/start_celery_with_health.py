#!/usr/bin/env python3
import os
import subprocess
import sys

def run_celery_worker():
    """Run Celery worker (Redis Cluster / Valkey safe)"""
    # Set log level based on environment
    env = os.getenv("ENVIRONMENT", "development").lower()
    log_level = "warning" if env == "production" else "info"
    log_level='info'
    
    cmd = [
        "celery", "-A", "celery_app", "worker", "--pool=solo",
        f"--loglevel={log_level}",
        # "--concurrency=2",
        "--max-tasks-per-child=10",

        # Required for ElastiCache Serverless (Valkey)
        "--without-gossip",
        "--without-mingle",
        "--without-heartbeat",
        # "--without-control",
    ]


    print(f"[INFO] Starting Celery worker: {' '.join(cmd)}", flush=True)
    sys.exit(subprocess.call(cmd))

if __name__ == "__main__":
    run_celery_worker()