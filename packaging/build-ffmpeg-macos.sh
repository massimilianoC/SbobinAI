#!/bin/sh
# Build the private FFmpeg of the macOS package: LGPL, no x264, no network support.
# Usage: build-ffmpeg-macos.sh SOURCES WORK OUTPUT   (sources are verified by build.py)
# H.264 comes from the system encoder (VideoToolbox), MP3 from a static LAME.
set -eu
sources=$1 work=$2 output=$3
minimum=-mmacosx-version-min=14.0
jobs=$(sysctl -n hw.ncpu)
rm -rf "$work" && mkdir -p "$work" "$output"
cd "$work"
tar xf "$sources/lame-3.100.tar.gz"
tar xf "$sources/ffmpeg-8.1.4.tar.xz"
(
    cd lame-3.100
    CFLAGS="-O2 $minimum" ./configure --prefix="$work/prefix" --build=arm-apple-darwin \
        --disable-shared --enable-static --disable-frontend --disable-gtktest --disable-decoder
    make -j"$jobs" install
) >lame.log 2>&1 || { tail -30 lame.log; exit 1; }
(
    cd ffmpeg-8.1.4
    ./configure --prefix=/ --arch=arm64 --cc=clang --disable-autodetect --disable-network \
        --disable-doc --disable-debug --disable-ffplay --disable-shared --enable-static \
        --enable-zlib --enable-videotoolbox --enable-audiotoolbox --enable-libmp3lame \
        --extra-cflags="$minimum -I../prefix/include" \
        --extra-ldflags="$minimum -L../prefix/lib"
    make -j"$jobs" ffmpeg ffprobe
) >ffmpeg.log 2>&1 || { tail -30 ffmpeg.log; exit 1; }
cp ffmpeg-8.1.4/ffmpeg ffmpeg-8.1.4/ffprobe "$output/"
cp ffmpeg-8.1.4/COPYING.LGPLv2.1 "$output/COPYING.LGPLv2.1-FFmpeg.txt"
cp lame-3.100/COPYING "$output/COPYING-LAME.txt"
strip -x "$output/ffmpeg" "$output/ffprobe"
