#!/usr/bin/env python3
"""
Celery Worker - Start Celery worker for background tasks
"""

from app.celery_config import celery
import os

# Set environment variables
os.environ.setdefault('FORKED_BY_MULTIPROCESSING', '1')

if __name__ == '__main__':
    celery.start(['worker', '--loglevel=info', '--concurrency=4'])