#!/bin/bash

# Configuration
PROJECT_DIR="$(dirname "$0")"
LOG_FILE="$PROJECT_DIR/logs/scheduler.log"
DATE=$(date "+%Y-%m-%d %H:%M:%S")

# Ensure log directory exists
mkdir -p "$PROJECT_DIR/logs"

# Start logging
echo "[$DATE] --- Scheduled Run Started ---" >> "$LOG_FILE"

# Network Check (Wait for Online) for up to 60 seconds
MAX_RETRIES=30
RETRY_COUNT=0

echo "[$DATE] Checking network connectivity..." >> "$LOG_FILE"
# Ping Google DNS (8.8.8.8) to check connectivity
while ! ping -c 1 -W 2 8.8.8.8 > /dev/null 2>&1; do
    if [ $RETRY_COUNT -ge $MAX_RETRIES ]; then
        echo "[$DATE] Error: Network unreachable after $MAX_RETRIES attempts. Aborting." >> "$LOG_FILE"
        exit 1
    fi
    # Only log every 5th retry to keep logs clean
    if (( RETRY_COUNT % 5 == 0 )); then
        echo "[$DATE] Waiting for network... ($RETRY_COUNT/$MAX_RETRIES)" >> "$LOG_FILE"
    fi
    sleep 2
    ((RETRY_COUNT++))
done
echo "[$DATE] Network is online." >> "$LOG_FILE"

# Navigate to project directory
cd "$PROJECT_DIR" || {
    echo "[$DATE] Error: Could not change directory to $PROJECT_DIR" >> "$LOG_FILE"
    exit 1
}

# Activate virtual environment
if [ -f ".venv/bin/activate" ]; then
    source .venv/bin/activate
else
    echo "[$DATE] Error: .venv not found" >> "$LOG_FILE"
    exit 1
fi

# Run the main program
# redirect stdout and stderr to log file
python src/main.py >> "$LOG_FILE" 2>&1
EXIT_CODE=$?

echo "[$DATE] --- Run Finished with Exit Code $EXIT_CODE ---" >> "$LOG_FILE"
echo "" >> "$LOG_FILE" # Add empty line for readability

exit $EXIT_CODE
