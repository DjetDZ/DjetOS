#!/bin/bash
# Moteur d'IA locale (llama.cpp, licence MIT), compilé pour tous les processeurs x86-64
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"; C=$PWD/cache/ia; [ -x "$C/llama-server" ] && exit 0
URL=https://files.pythonhosted.org/packages/6c/50/e3eba8a25c3927659da15d80bdc3f5ce8692f4f7cda16eeabde5185e1164/llama_cpp_python-0.3.38.tar.gz
SHA=0570c9736b5e2a239b651da18687238eeba7fc2369dcdfd8cbb009dc1321e23f
apt-get install -y cmake ninja-build g++ >/dev/null; T=$(mktemp -d); curl -fsSL --retry 3 -o "$T/s.tgz" "$URL"; echo "$SHA  $T/s.tgz" | sha256sum -c -
tar xzf "$T/s.tgz" -C "$T"; S=$(ls -d "$T"/llama_cpp_python-*/vendor/llama.cpp)
cmake -S "$S" -B "$S/b" -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON -DGGML_NATIVE=OFF -DGGML_BACKEND_DL=ON -DGGML_CPU_ALL_VARIANTS=ON -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_SERVER=ON -DLLAMA_BUILD_UI=OFF -DLLAMA_OPENSSL=OFF -DCMAKE_INSTALL_RPATH='$ORIGIN' -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON >/dev/null
ninja -C "$S/b" llama-server | tail -1
mkdir -p "$C"; cp -a "$S"/b/bin/llama-server "$S"/b/bin/*.so* "$C/"; strip --strip-unneeded "$C"/llama-server "$C"/*.so* 2>/dev/null || true; cp "$S/LICENSE" "$C/LICENSE"; rm -rf "$T"; du -sh "$C"
