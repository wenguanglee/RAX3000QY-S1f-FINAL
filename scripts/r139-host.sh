#!/usr/bin/env bash
# Aligned with the approved R138 "Prepare Ubuntu 22.04 build environment" step.
set -euo pipefail
# This script removes packages and directories. Only allow GitHub-hosted runners.
if [[ "${GITHUB_ACTIONS:-}" != "true" || "${RUNNER_ENVIRONMENT:-}" != "github-hosted" ]]; then
  echo 'REFUSE_NON_GITHUB_HOSTED_RUNNER: run only on GitHub-hosted ubuntu-22.04 runners' >&2
  exit 2
fi
export DEBIAN_FRONTEND=noninteractive
df -hT
sudo apt-get remove -y '^dotnet-.*' '^llvm-.*' 'php.*' '^mongodb-.*' '^mysql-.*' \
  azure-cli google-cloud-sdk google-chrome-stable firefox powershell mono-devel libgl1-mesa-dri || true
sudo rm -rf /usr/share/dotnet /usr/local/graalvm /usr/local/.ghcup \
  /usr/local/share/powershell /usr/local/share/chromium /usr/local/lib/android
sudo -E apt-get -qq update
sudo -E apt-get install -y ack antlr3 asciidoc autoconf automake autopoint binutils bison build-essential \
  bzip2 ccache clang cmake cpio curl device-tree-compiler ecj fastjar flex gawk gettext gcc-multilib \
  g++-multilib git gnutls-dev gperf haveged help2man intltool lib32gcc-s1 libc6-dev-i386 libelf-dev \
  libglib2.0-dev libgmp3-dev libltdl-dev libmpc-dev libmpfr-dev libncurses5-dev libncursesw5 \
  libncursesw5-dev libpython3-dev libreadline-dev libssl-dev libtool lld llvm lrzsz mkisofs msmtp \
  nano ninja-build p7zip p7zip-full patch pkgconf python2.7 python3 python3-pip python3-ply \
  python3-pyelftools qemu-utils re2c rsync scons squashfs-tools subversion swig \
  texinfo uglifyjs upx-ucl unzip vim wget xmlto xxd zlib1g-dev
sudo -E apt-get -qq autoremove --purge
sudo -E apt-get -qq clean
