#!/usr/bin/env bash
set -eo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ ! -r /opt/ros/humble/setup.bash || ! -r install/local_setup.bash ]]; then
    echo "Jalankan bash ros2setup.sh dahulu untuk memasang dan membina AURA." >&2
    exit 1
fi

source /opt/ros/humble/setup.bash
source install/local_setup.bash
if ! yolo_share=$(ros2 pkg prefix --share aura_yolo) ||
    [[ "$yolo_share" != "$(pwd -P)/install/"* || ! -r "$yolo_share/requirements.txt" ]]; then
    echo "Bina package aura_yolo dalam workspace ini dengan bash setup.sh dahulu." >&2
    exit 1
fi

# Keep ONNX Runtime and its NumPy version local to the YOLO process.
PYTHONNOUSERSITE=1 /usr/bin/python3 -m pip install --disable-pip-version-check --only-binary=:all: --upgrade \
    --target "$yolo_share/python" -r "$yolo_share/requirements.txt"
echo "YOLO CPU sedia. Mulakan dengan ros2 launch aura_yolo yolo.launch.py."
