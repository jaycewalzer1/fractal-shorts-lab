#!/bin/bash
# Two-pass re-encode of out/<id>.mp4 to fit an upload size cap (default 3.6 MB). Usage: render/fit.sh <id> [bytes]
id=$1; cap=${2:-3600000}; cd "$(dirname "$0")/../out"; mkdir -p upload
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 $id.mp4)
vb=$(python3 -c "print(int($cap*8/$dur*0.97)-96000)")
ffmpeg -y -loglevel error -i $id.mp4 -c:v libx264 -preset slow -b:v $vb -pass 1 -passlogfile /tmp/p_$id -an -f null /dev/null
ffmpeg -y -loglevel error -i $id.mp4 -c:v libx264 -preset slow -b:v $vb -pass 2 -passlogfile /tmp/p_$id -pix_fmt yuv420p -c:a aac -b:a 96k -movflags +faststart upload/$id.mp4
ls -la upload/$id.mp4 | awk '{print $5, $9}'
