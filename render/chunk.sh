#!/bin/bash
# Split out/hq/<id>.mp4 into 3.5 MB parts (out/chunks/<id>.partNN) so the browser upload tool, which caps
# each call at 3.8 MB, can carry a full-quality file. The parts are stitched back together in the page.
id=$1; cd "$(dirname "$0")/../out"; rm -f chunks/$id.part*; split -b 3500000 -d hq/$id.mp4 chunks/$id.part
ls chunks/$id.part* | wc -l; md5sum hq/$id.mp4 | cut -c1-32; wc -c < hq/$id.mp4 | tr -d " "
