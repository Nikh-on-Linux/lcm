#!/bin/bash

# Stop script on first error
set -e

echo "--- Starting Ollama Setup for Ubuntu ---"

# 1. Check if curl is installed; install if missing
if ! command -v curl &> /dev/null; then
    echo "'curl' is not installed. Installing it now..."
    # Update package lists to ensure we get the latest version
    sudo apt-get update
    sudo apt-get install -y curl
else
    echo "'curl' is already installed. Proceeding..."
fi

# 2. Download and install Ollama
echo "Downloading and executing Ollama installer..."
curl -fsSL https://ollama.com/install.sh | sh

# 3. Pull the specific model
MODEL_NAME="gpt-oss:20b"

echo "Waiting for Ollama service to ensure it's ready..."
sleep 5

echo "Pulling model: $MODEL_NAME"
# Attempt to pull the model
if ollama pull "$MODEL_NAME"; then
    echo ""
    echo "---------------------------------------------------"
    echo "Success! $MODEL_NAME has been downloaded."
    echo "You can start chatting by running: ollama run $MODEL_NAME"
    echo "---------------------------------------------------"
else
    echo ""
    echo "Error: Failed to pull '$MODEL_NAME'."
    echo "Please check that the model name is correct and available in the Ollama library."
fi
