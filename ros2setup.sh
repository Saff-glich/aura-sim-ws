#!/usr/bin/env bash
set -eEo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

if [[ "${1:-}" == --help ]]; then
    echo "Penggunaan: bash ros2setup.sh"
    echo "Pasang tool workshop ROS 2 Humble pada Ubuntu 22.04 dan bina workspace AURA."
    exit 0
fi

if (( $# != 0 )); then
    echo "Penggunaan: bash ros2setup.sh" >&2
    exit 2
fi

step="Semak Ubuntu dan locale"
trap 'status=$?; printf "\n[GAGAL] %s (kod %s). Semak mesej di atas dan jalankan semula bash ros2setup.sh selepas isu selesai.\n" "$step" "$status" >&2; exit "$status"' ERR

# shellcheck source=/etc/os-release
source /etc/os-release
case "$ID:$VERSION_ID:$(dpkg --print-architecture)" in
    ubuntu:22.04:amd64|ubuntu:22.04:arm64) ;;
    *)
        echo "[GAGAL] Installer memerlukan Ubuntu 22.04 (amd64 atau arm64)." >&2
        exit 1
        ;;
esac
if (( EUID == 0 )); then
    echo "[GAGAL] Jalankan bash ros2setup.sh sebagai pengguna biasa. Skrip menggunakan sudo untuk apt." >&2
    exit 1
fi

if [[ "$(locale charmap 2>/dev/null)" != UTF-8 ]]; then
    export LC_ALL=C.UTF-8
fi
printf '[1/4] %s [OK]\n' "$step"

bootstrap_packages=(ca-certificates curl software-properties-common)
workshop_packages=(
    git nano terminator pkg-config ros-dev-tools
    ros-humble-desktop ros-humble-gazebo-ros-pkgs ros-humble-gazebo-ros2-control
    ros-humble-navigation2 ros-humble-nav2-bringup ros-humble-slam-toolbox
)
missing_packages=()
for package in "${workshop_packages[@]}"; do
    if [[ "$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null)" != installed ]]; then
        missing_packages+=("$package")
    fi
done

step="Sediakan repositori apt dan pasang tool workshop"
printf '[2/4] %s\n' "$step"
if (( ${#missing_packages[@]} > 0 )); then
    apt_options=(-o Acquire::Retries=3)
    apt_update() {
        sudo apt-get "${apt_options[@]}" -o APT::Update::Error-Mode=any update
    }
    apt_install() {
        sudo apt-get "${apt_options[@]}" --no-remove install -y "$@"
    }

    apt_update
    apt_install "${bootstrap_packages[@]}"
    sudo add-apt-repository --yes --no-update universe

    if [[ -z "$(apt-cache madison ros-humble-desktop)" ]]; then
        # Follow the ROS Humble installation guide for the Jammy source and keyring.
        download_dir=$(mktemp -d)
        trap 'rm -f -- "$download_dir/ros2-apt-source.deb"; rmdir -- "$download_dir"' EXIT
        releases=https://github.com/ros-infrastructure/ros-apt-source/releases
        latest_url=$(curl -fsSL --retry 3 -o /dev/null -w '%{url_effective}' "$releases/latest")
        release_tag=${latest_url##*/}
        curl -fsSL --retry 3 -o "$download_dir/ros2-apt-source.deb" \
            "$releases/download/$release_tag/ros2-apt-source_${release_tag}.jammy_all.deb"
        sudo dpkg -i "$download_dir/ros2-apt-source.deb"
    fi

    apt_update
    apt_install "${missing_packages[@]}"
else
    echo "Semua pakej utama workshop sudah dipasang."
fi

step="Pasang dependency repo dan bina AURA"
printf '[3/4] %s\n' "$step"
bash setup.sh

step="Semak pemasangan"
printf '[4/4] %s\n' "$step"
bash check_setup.sh
echo "Setup AURA selesai. Buka README.md untuk arahan terminal."
