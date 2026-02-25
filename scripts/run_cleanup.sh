#!/bin/bash
# Wrapper script for cleanup.py
# Used by launchd to run the cleanup task

set -e

# Project directory
PROJECT_DIR="$(dirname "$0")/.. "
cd "$PROJECT_DIR"

# Activate virtual environment
source .venv/bin/activate

# Run cleanup script
python scripts/cleanup.py

# Deactivate
deactivate
