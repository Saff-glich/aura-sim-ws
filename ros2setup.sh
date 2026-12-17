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

step="Semak Ubuntu, locale dan ruang disk"
log_file="$PWD/ros2setup.log"
trap 'status=$?; printf "\n[GAGAL] %s (kod %s). Semak mesej di atas atau fail log: %s\nJalankan semula bash ros2setup.sh selepas isu selesai.\n" "$step" "$status" "$log_file" >&2; exit "$status"' ERR

# shellcheck source=/etc/os-release
source /etc/os-release
arch=$(dpkg --print-architecture)
case "$ID:$VERSION_ID:$arch" in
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

if [[ "$(locale charmap 2>/dev/null || true)" != UTF-8 ]]; then
    export LC_ALL=C.UTF-8
fi

# Sahkan sudo sekali di awal supaya prompt kata laluan tidak terganggu oleh tee.
sudo -v
exec > >(tee -a "$log_file") 2>&1
echo "=== Mula setup AURA pada $(date) ==="

if [[ "$arch" == arm64 ]]; then
    ubuntu_mirror="http://ports.ubuntu.com/ubuntu-ports"
else
    ubuntu_mirror="http://archive.ubuntu.com/ubuntu"
fi

bootstrap_packages=(ca-certificates curl software-properties-common)
workshop_packages=(
    git nano terminator pkg-config ros-dev-tools
    ros-humble-desktop ros-humble-gazebo-ros-pkgs ros-humble-gazebo-ros2-control
    ros-humble-navigation2 ros-humble-nav2-bringup ros-humble-slam-toolbox
)
missing_packages=()
for package in "${workshop_packages[@]}"; do
    if [[ "$(dpkg-query -W -f='${db:Status-Status}' "$package" 2>/dev/null || true)" != installed ]]; then
        missing_packages+=("$package")
    fi
done

if (( ${#missing_packages[@]} > 0 )); then
    free_mb=$(df -Pm / | awk 'NR==2 {print $4}')
    if [[ "$free_mb" =~ ^[0-9]+$ ]] && (( free_mb < 3500 )); then
        echo "[GAGAL] Ruang disk pada / terlalu sedikit (${free_mb} MB). Sediakan sekurang-kurangnya ~6-8 GB kosong." >&2
        exit 1
    elif [[ "$free_mb" =~ ^[0-9]+$ ]] && (( free_mb < 7000 )); then
        echo "[AMARAN] Ruang disk pada / agak terhad (${free_mb} MB). Disyorkan sekurang-kurangnya 8 GB kosong."
    fi
fi
printf '[1/4] %s [OK]\n' "$step"

# --- Fungsi auto-heal APT & dpkg ---
apt_options=(
    -o Acquire::Retries=5
    -o Acquire::http::Timeout=30
    -o Acquire::https::Timeout=30
    -o DPkg::Lock::Timeout=180
)
backup_dir=""

ensure_backup_dir() {
    if [[ -z "$backup_dir" ]]; then
        backup_dir=$(mktemp -d /tmp/ros2setup-apt-backup.XXXXXX)
    fi
}

collect_apt_files() {
    apt_files=()
    if [[ -f /etc/apt/sources.list ]]; then
        apt_files+=(/etc/apt/sources.list)
    fi
    if [[ -d /etc/apt/sources.list.d ]]; then
        while IFS= read -r -d '' f; do
            apt_files+=("$f")
        done < <(find /etc/apt/sources.list.d -maxdepth 1 -type f \( -name '*.list' -o -name '*.sources' \) -print0)
    fi
}

wait_for_apt_lock() {
    command -v fuser >/dev/null 2>&1 || return 0
    local max_wait=180
    local waited=0
    local lock_files=(
        /var/lib/dpkg/lock
        /var/lib/dpkg/lock-frontend
        /var/lib/apt/lists/lock
        /var/cache/apt/archives/lock
    )
    while true; do
        local locked=0
        for lock in "${lock_files[@]}"; do
            if [[ -e "$lock" ]] && sudo fuser "$lock" >/dev/null 2>&1; then
                locked=1
                break
            fi
        done
        (( locked == 0 )) && return 0
        if (( waited >= max_wait )); then
            echo "[GAGAL] Lock apt/dpkg masih digunakan proses lain selepas ${max_wait}s." >&2
            return 1
        fi
        if (( waited == 0 )); then
            echo "APT/dpkg sedang digunakan proses lain. Menunggu hingga selesai..."
        fi
        sleep 5
        waited=$(( waited + 5 ))
    done
}

fix_bad_ubuntu_url() {
    local pattern='^[[:space:]]*(deb(-src)?|URIs:).*https?://ubuntu\.com(/ubuntu(-ports)?)?/?([[:space:]]|$)'
    collect_apt_files
    if (( ${#apt_files[@]} > 0 )) && grep -qE "$pattern" "${apt_files[@]}" 2>/dev/null; then
        echo "[AUTO-FIX] Mengesan URL repositori Ubuntu tidak sah (ubuntu.com). Membetulkan ke $ubuntu_mirror..."
        ensure_backup_dir
        for f in "${apt_files[@]}"; do
            if grep -qE "$pattern" "$f" 2>/dev/null; then
                sudo cp -a "$f" "$backup_dir/"
                sudo sed -i -E "/^[[:space:]]*(deb(-src)?|URIs:)/ s#https?://ubuntu\.com(/ubuntu(-ports)?)?/?([[:space:]]|\$)#${ubuntu_mirror}\3#g" "$f" ||
                    { echo "[GAGAL] Tidak dapat membaiki $f" >&2; exit 1; }
            fi
        done
        echo "[AUTO-FIX] Backup fail asal disimpan di: $backup_dir"
        return 0
    fi
    return 1
}

backup_conflicting_ros_sources() {
    collect_apt_files
    local found=0
    for f in "${apt_files[@]}"; do
        if [[ "$f" == /etc/apt/sources.list.d/* ]] && grep -qE 'packages\.ros\.org/ros2' "$f" 2>/dev/null; then
            ensure_backup_dir
            echo "[AUTO-FIX] Mengalihkan konfigurasi ROS 2 lama/berkonflik: $f"
            sudo mv "$f" "$backup_dir/"
            found=1
        fi
    done
    (( found == 1 )) && return 0
    return 1
}

install_ros2_apt_source() {
    local download_dir releases latest_url release_tag
    download_dir=$(mktemp -d)
    releases=https://github.com/ros-infrastructure/ros-apt-source/releases
    if ! latest_url=$(curl -fsSL --retry 5 --retry-delay 3 -o /dev/null -w '%{url_effective}' "$releases/latest"); then
        rm -rf -- "$download_dir"
        return 1
    fi
    release_tag=${latest_url##*/}
    if ! curl -fsSL --retry 5 --retry-delay 3 -o "$download_dir/ros2-apt-source.deb" \
        "$releases/download/$release_tag/ros2-apt-source_${release_tag}.jammy_all.deb"; then
        rm -rf -- "$download_dir"
        return 1
    fi
    if ! sudo dpkg --force-confmiss -i "$download_dir/ros2-apt-source.deb"; then
        rm -rf -- "$download_dir"
        return 1
    fi
    rm -rf -- "$download_dir"
}

repair_dpkg() {
    wait_for_apt_lock
    sudo dpkg --configure -a
    sudo apt-get "${apt_options[@]}" install -f -y
}

apt_update_heal() {
    local apt_log attempt rc critical_err
    apt_log=$(mktemp)
    for attempt in 1 2 3; do
        wait_for_apt_lock
        rc=0
        sudo apt-get "${apt_options[@]}" update 2>&1 | tee "$apt_log" || rc=$?

        critical_err=0
        if grep -qE '(^(Err:|E:|W:).*(https?://ubuntu\.com|packages\.ros\.org/ros2|Signed-By|Hash Sum mismatch|Problem with MergeList|Unable to parse package file)|NO_PUBKEY|EXPKEYSIG)' "$apt_log"; then
            critical_err=1
        fi

        if (( rc == 0 && critical_err == 0 )); then
            rm -f -- "$apt_log"
            return 0
        fi

        if (( attempt == 3 )); then
            rm -f -- "$apt_log"
            echo "[AMARAN] apt-get update masih ada ralat. Teruskan; pemasangan pakej akan jadi semakan sebenar."
            return 0
        fi

        echo "[AUTO-FIX] apt-get update bermasalah (cubaan $attempt/3). Mencuba pembaikan automatik..."
        fix_bad_ubuntu_url || true

        if grep -qE 'Hash Sum mismatch|Problem with MergeList|Unable to parse package file' "$apt_log"; then
            echo "[AUTO-FIX] Membersihkan cache senarai apt yang rosak..."
            sudo rm -rf /var/lib/apt/lists/*
        fi

        if grep -qE 'Signed-By|NO_PUBKEY|EXPKEYSIG|GPG error.*packages\.ros\.org' "$apt_log"; then
            if backup_conflicting_ros_sources && command -v curl >/dev/null 2>&1; then
                install_ros2_apt_source || true
            fi
        fi

        if grep -qE 'dpkg was interrupted' "$apt_log"; then
            repair_dpkg || true
        fi

        sleep 3
    done
}

apt_install_heal() {
    wait_for_apt_lock
    if sudo apt-get "${apt_options[@]}" --no-remove install -y "$@"; then
        return 0
    fi
    echo "[AUTO-FIX] Pemasangan pakej gagal. Membaiki dpkg/dependency dan mencuba semula..."
    repair_dpkg || true
    apt_update_heal || true
    sudo apt-get "${apt_options[@]}" --no-remove install -y "$@"
}
# --- Tamat fungsi auto-heal ---

step="Sediakan repositori apt dan pasang tool workshop"
printf '[2/4] %s\n' "$step"
if (( ${#missing_packages[@]} > 0 )); then
    fix_bad_ubuntu_url || true

    if [[ -n "$(sudo dpkg --audit 2>/dev/null || true)" ]]; then
        echo "[AUTO-FIX] Mengesan dpkg tidak lengkap. Membaiki..."
        repair_dpkg
    fi

    apt_update_heal
    apt_install_heal "${bootstrap_packages[@]}"
    sudo add-apt-repository --yes --no-update universe

    if [[ -z "$(apt-cache madison ros-humble-desktop)" ]]; then
        if ! install_ros2_apt_source; then
            echo "[AUTO-FIX] Muat turun ros2-apt-source gagal. Mencuba semula..."
            sleep 5
            install_ros2_apt_source
        fi
    fi

    apt_update_heal

    if [[ -z "$(apt-cache madison ros-humble-desktop)" ]]; then
        echo "[AUTO-FIX] ros-humble-desktop masih tidak dijumpai. Menetapkan semula sumber ROS 2..."
        backup_conflicting_ros_sources || true
        install_ros2_apt_source
        apt_update_heal
    fi

    apt_install_heal "${missing_packages[@]}"
else
    echo "Semua pakej utama workshop sudah dipasang."
fi

step="Pasang dependency repo dan bina AURA"
printf '[3/4] %s\n' "$step"
if ! bash setup.sh; then
    echo "[AUTO-FIX] setup.sh gagal (mungkin timeout rosdep). Mencuba semula sekali lagi..."
    sleep 5
    bash setup.sh
fi

step="Semak pemasangan"
printf '[4/4] %s\n' "$step"
bash check_setup.sh
echo "Setup AURA selesai. Buka README.md untuk arahan terminal."
