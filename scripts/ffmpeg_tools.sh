#!/usr/bin/env bash
set -euo pipefail

probe_duration() {
  ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$1"
}

generate_hls() {
  local input="$1"
  local output_dir="$2"
  mkdir -p "$output_dir"
  ffmpeg -y -i "$input" -c:v copy -c:a copy -f hls \
    -hls_time 6 -hls_list_size 0 -hls_segment_filename "$output_dir/segment_%05d.ts" \
    "$output_dir/index.m3u8"
}
