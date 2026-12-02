#!/usr/bin/env bash
# Cut 13 of the hero film: cut 9 (public/media/hero-film-9.mp4 and its portrait cut) with a slow climb after the
# opening.
#
# Cut 9 opens on a drone push towards the towers at sunset (0-2.0 s) and then cuts to the roof court. Cut 13 lets
# that push carry on into a slow climb that pulls back until the neighbourhood round the complex shows: a MAGI-2
# shot (Higgsfield, 1080p, 10 s, made from the push's last frame, 1.958 s, as its first frame), from its second
# frame on, slowed by half and motion-interpolated to 24 fps (356 frames, 14.833 s), as the shot moved too fast
# at its own speed. It is graded to the push with a per-channel gain that matches its first frame to the push's
# last (red 0.9789, green 0.9594, blue 0.9087), so the join doesn't show. Every other frame is cut 9's own, at its
# own time, so everything after the opening is 14.833 s later (HERO_FILM_MAP in page.tsx). The portrait cut takes
# the middle 720 x 1080 of the climb (x 600), as cut 9's portrait cut does for the push.
#
# Run from a folder holding hero-film-9.mp4, hero-film-9-portrait.mp4 and rise24.mp4, the MAGI-2 shot made with:
#
#     ffmpeg -i magi.mp4 -an -c:v libx264 -crf 21 -vf "select='gte(n,1)',setpts=(N/25)*1.5/TB,\
#         minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,format=yuv420p" rise24.mp4
set -euo pipefail

GAIN="colorchannelmixer=rr=0.9789:gg=0.9594:bb=0.9087"

# Two-pass x264 of the film with the climb after 2.0 s. $1 the film, $2 the climb's crop ("null" for none),
# $3 the bitrate in kb/s, $4 the output.
cut() {
  local graph="[0:v]trim=end=2.0,setpts=PTS-STARTPTS[a];[1:v]$2,$GAIN,setpts=PTS-STARTPTS[b];"
  graph+="[0:v]trim=start=2.0,setpts=PTS-STARTPTS[c];[a][b][c]concat=n=3:v=1:a=0,format=yuv420p[v]"
  for pass in 1 2; do
    local out="$4"
    [ "$pass" = 1 ] && out="-f mp4 /dev/null"
    # shellcheck disable=SC2086
    ffmpeg -v error -y -i "$1" -i rise24.mp4 -filter_complex "$graph" -map "[v]" -an \
      -fps_mode passthrough -enc_time_base 1/600 -video_track_timescale 600 \
      -c:v libx264 -preset slow -profile:v high -b:v "$3k" -maxrate "$(($3 * 2))k" -bufsize "$(($3 * 4))k" \
      -pass "$pass" -passlogfile "x264-$4" -movflags +faststart $out
  done
}

cut hero-film-9.mp4 null 4200 hero-film-13.mp4
cut hero-film-9-portrait.mp4 "crop=720:1080:600:0" 1850 hero-film-13-portrait.mp4
