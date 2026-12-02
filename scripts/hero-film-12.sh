#!/usr/bin/env bash
# Cut 12 of the hero film: cut 9 (public/media/hero-film-9.mp4 and its portrait cut) with an orbit after the opening.
#
# Cut 9 opens on a drone push towards the towers at sunset (0-2.0 s) and then cuts to the roof court. Cut 12 lets
# that push carry on into a slow orbit to the right round the complex: a MAGI-2 shot (Higgsfield, 1080p, 12 s, made
# from the push's last frame, 1.958 s, as its first frame), from its second frame on, retimed from 25 to 24 fps
# (305 frames, 12.708 s). It is graded to the push with a per-channel gain that matches its first frame to the
# push's last (red 0.9869, green 0.9686, blue 0.9215), so the join doesn't show. Every other frame is cut 9's own,
# at its own time, so everything after the opening is 12.708 s later (HERO_FILM_MAP in page.tsx). The portrait cut
# takes the middle 720 x 1080 of the orbit (x 600), as cut 9's portrait cut does for the push.
#
# Run from a folder holding hero-film-9.mp4, hero-film-9-portrait.mp4 and orbit24.mp4, the MAGI-2 shot made with:
#
#     ffmpeg -i magi.mp4 -vf "select='gte(n,1)',setpts=N/24/TB" -r 24 -an -c:v libx264 -crf 21 orbit24.mp4
set -euo pipefail

GAIN="colorchannelmixer=rr=0.9869:gg=0.9686:bb=0.9215"

# Two-pass x264 of the film with the orbit after 2.0 s. $1 the film, $2 the orbit's crop ("null" for none),
# $3 the bitrate in kb/s, $4 the output.
cut() {
  local graph="[0:v]trim=end=2.0,setpts=PTS-STARTPTS[a];[1:v]$2,$GAIN,setpts=PTS-STARTPTS[b];"
  graph+="[0:v]trim=start=2.0,setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0,format=yuv420p[v]"
  for pass in 1 2; do
    local out="$4"
    [ "$pass" = 1 ] && out="-f mp4 /dev/null"
    # shellcheck disable=SC2086
    ffmpeg -v error -y -i "$1" -i orbit24.mp4 -filter_complex "$graph" -map "[v]" -an \
      -fps_mode passthrough -enc_time_base 1/600 -video_track_timescale 600 \
      -c:v libx264 -preset slow -profile:v high -b:v "$3k" -maxrate "$(($3 * 2))k" -bufsize "$(($3 * 4))k" \
      -pass "$pass" -passlogfile "x264-$4" -movflags +faststart $out
  done
}

cut hero-film-9.mp4 null 4200 hero-film-12.mp4
cut hero-film-9-portrait.mp4 "crop=720:1080:600:0" 1850 hero-film-12-portrait.mp4
