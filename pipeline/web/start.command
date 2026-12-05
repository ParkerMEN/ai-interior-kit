#!/bin/bash
# macOS: двойной щелчок открывает 3D-прогулку в браузере.
cd "$(dirname "$0")" || exit 1
exec python3 start.py
