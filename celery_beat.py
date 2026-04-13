#!/usr/bin/env python3
"""
Celery Beat - Start Celery beat for scheduled tasks
"""

from app.celery_config import celery

if __name__ == '__main__':
    celery.start(['beat', '--loglevel=info'])