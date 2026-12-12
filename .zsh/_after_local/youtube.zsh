_ai_youtube_playlist() {
  case "$1" in
    *[?\&]v=*|*youtu.be/*|*/(live|shorts|embed|v|e)/*) return 1 ;;
    *[?\&]list=*) return 0 ;;
    *) return 1 ;;
  esac
}

_ai_youtube_track() {
  setopt localoptions pipefail
  local url="$1" requested="${2:-}" track
  # yt-dlp marks original audio formats with preference 10. Its inferred language
  # can come from the first dubbed caption when YouTube offers several -orig tracks.
  track=$(command yt-dlp "${@:3}" --simulate --no-playlist --no-warnings --ignore-no-formats-error --dump-single-json -- "$url" |
    command jq -r --arg requested "$requested" '
      def tracks: (. // {}) | keys_unsorted | map(select(test("\\A[A-Za-z0-9]+(-[A-Za-z0-9]+)*\\z")));
      (.subtitles | tracks) as $manual
      | (.automatic_captions | tracks) as $automatic
      | if $requested != "" then
          ($manual + $automatic) as $tracks
          | [
              ($tracks[] | select(. == $requested)),
              ($tracks[] | select(. == ($requested + "-orig"))),
              ($tracks[] | select(startswith($requested + "-")))
            ]
        else
          ($automatic | map(select(endswith("-orig")))) as $original
          | (first(.formats[]? | select(.language_preference == 10) | .language)
              // (if ($original | length) < 2 then .language else null end)
              // "") as $audio
          | [
              ($manual[] | select(. == $audio)),
              ($original[] | select(. == ($audio + "-orig"))),
              ($automatic[] | select(. == $audio)),
              (if ($original | length) == 1 then $original[0] else empty end),
              $manual[],
              ($original[] | select(. == "en-orig")),
              $original[],
              $automatic[]
            ]
        end
      | .[0] // empty
    ') || {
    print -u2 -r -- "Could not inspect YouTube subtitles for $url"
    return 1
  }
  if [[ -z "$track" ]]; then
    print -u2 -r -- "No YouTube subtitles found for ${requested:-$url}"
    return 1
  fi
  print -r -- "$track"
}

if has yt-dlp; then
  yt_search() {
    local query="$*" results
    if [[ -z "${query//[[:space:]]/}" ]]; then
      print -u2 -r -- "Usage: yt_search <search terms>"
      return 2
    fi
    results=$(command yt-dlp --ignore-config --no-cache-dir --flat-playlist --dump-single-json -- "ytsearch5:$query") || {
      print -u2 -r -- "YouTube search failed."
      return 1
    }
    command jq -er '
      if (.entries | type) != "array" then error("Invalid YouTube search result")
      elif .entries == [] then "No YouTube videos found."
      else
        reduce .entries[] as $video ([];
          if any(.[]; .id == $video.id) then . else . + [$video] end)
        | .[:5][]
        | if (.id and .title) then
            ([.title, .channel, .upload_date] | map(select(. != null)) | join(" — ")),
            "https://www.youtube.com/watch?v=\(.id)"
          else error("Invalid YouTube video") end
      end
    ' <<< "$results" || {
      print -u2 -r -- "Could not read YouTube search results."
      return 1
    }
  }

  yt_extract() {
    local url="${1:-}" requested="" track tmpdir
    local -a original=("$@") language timestamps
    local -a options=(--ignore-config --no-cache-dir)
    if [[ -z "$url" ]]; then
      print -u2 -r -- "Expected a YouTube URL."
      return 2
    fi
    shift
    zparseopts -D - g:=language -language:=language -transcript-with-timestamps=timestamps || return 2

    # Preserve playlist exports and explicit Fabric options for existing callers.
    if (( $# )) || _ai_youtube_playlist "$url" || [[ "$url" == -* ]]; then
      if has fabric; then
        _ai_fabric_youtube '' "${original[@]}"
        return
      fi
      print -u2 -r -- "Playlist exports and additional options require Fabric."
      print -u2 -r -- "Usage: yt_extract URL [--language CODE] [--transcript-with-timestamps]"
      return 2
    fi

    if (( ${#language} )); then
      requested="${language[-1]#=}"
      if [[ ! "$requested" =~ '^[A-Za-z0-9]+(-[A-Za-z0-9]+)*$' ]]; then
        print -u2 -r -- "Invalid subtitle language: $requested"
        return 2
      fi
    fi
    track=$(_ai_youtube_track "$url" "$requested" "${options[@]}") || return 1

    tmpdir=$(command mktemp -d "${TMPDIR:-/tmp}/yt-extract.XXXXXXXXXX") || return 1
    {
      command yt-dlp "${options[@]}" --quiet --no-playlist --skip-download --ignore-no-formats-error \
        --write-subs --write-auto-subs --sub-format json3 --sub-langs "^${track}$" \
        -o "$tmpdir/subs.%(ext)s" -- "$url" || return 1
      if [[ ! -s "$tmpdir/subs.$track.json3" ]]; then
        print -u2 -r -- "No YouTube subtitles found for $track."
        return 1
      fi
      command jq -er --arg timestamps "$timestamps" '
        [.events[] | select(.segs)
          | ([.segs[].utf8] | join("") | gsub("\\s+"; " ") | trim) as $text
          | select($text != "")
          | if $timestamps != "" then
              (.tStartMs / 1000 | floor | strftime("[%H:%M:%S] ")) + $text
            else $text end]
        | if length == 0 then error("Empty YouTube subtitles")
          elif $timestamps != "" then .[] else join(" ") end
      ' "$tmpdir/subs.$track.json3"
    } always {
      command rm -rf -- "$tmpdir"
    }
  }
fi

if has fabric; then
  _ai_fabric_youtube() {
    local pattern="$1" url="${2:-}" option track
    if [[ -z "$url" ]]; then
      print -u2 -r -- "Expected a YouTube URL."
      return 2
    fi
    shift 2

    local -a args=(--stream)
    if [[ -n "$pattern" ]]; then
      args+=(--pattern "$pattern")
    fi
    if [[ "$pattern" == youtube_summary ]]; then
      args+=(--transcript-with-timestamps)
    fi
    args+=(--youtube "$url" "$@")

    case "$url" in
      -h|--help|--version) command fabric "$url" "$@"; return ;;
    esac
    if _ai_youtube_playlist "$url"; then
      command fabric "${args[@]}"
      return
    fi
    for option in "$@"; do
      case "$option" in
        --yt-dlp-args|--yt-dlp-args=*|-g*|--language|--language=*|--config|--config=*|--playlist|--comments|--metadata|--visual|-h|--help|--version)
          command fabric "${args[@]}"
          return
          ;;
      esac
    done

    track=$(_ai_youtube_track "$url") || return 1
    command fabric "${args[@]}" "--yt-dlp-args=--sub-langs ^${track}$ --write-subs --ignore-no-formats-error"
  }

  alias yt_summarize='_ai_fabric_youtube youtube_summary'
  alias yt_wisdom='_ai_fabric_youtube extract_wisdom'
fi
