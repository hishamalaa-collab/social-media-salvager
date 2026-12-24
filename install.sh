#!/bin/bash
# Social Media Salvager: installer for macOS
# Shows every part and its size first, and downloads nothing until you say yes.
# Everything goes into one folder: ~/Library/Application Support/SocialMediaSalvager
#
#   bash install.sh [--model FOLDER] [--plan] [--yes] [--no-setup]
#   --plan shows what would be downloaded and the space it takes, then stops; changes nothing
#   --no-setup installs only; an AI assistant uses it, then asks the four questions itself
set -euo pipefail

[ "$(uname -s)" = "Darwin" ] || { echo "This installer is for macOS. On Windows, use install.ps1."; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
APP="${SMS_HOME:-$HOME/Library/Application Support/SocialMediaSalvager}"
TOOLS="$APP/tools"; TMP="$APP/downloads"; MODEL=""; YES=""; PLAN=""; NOSETUP=""
while [ $# -gt 0 ]; do
  case "$1" in
    --model) [ $# -ge 2 ] || { echo "--model needs a folder"; exit 2; }; MODEL="$2"; shift 2 ;;
    --yes) YES=1; shift ;;
    --plan) PLAN=1; shift ;;
    --no-setup) NOSETUP=1; shift ;;
    *) echo "Not understood: $1"; exit 2 ;;
  esac
done
stop() { echo; echo "The installation stopped: $1"; echo "You can run the installer again; finished parts are kept."; exit 1; }
is_model() { [ -f "$1/model.bin" ] && [ -f "$1/config.json" ] && [ -f "$1/tokenizer.json" ]; }

case "$(uname -m)" in
  arm64)
    UV=uv-aarch64-apple-darwin; UVH=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1
    ND=node-v26.15.1-darwin-arm64; NDH=61736b6519adcc3142aba5a7cffe0763cd750f96b58a27ea4c95f109d9fe6515 ;;
  *) stop "this version needs a Mac with Apple silicon (M1 or later)." ;;
esac

# what is already here
PY=""; for p in "$(command -v python3.12 || true)" /opt/homebrew/bin/python3.12; do [ -n "$p" ] && [ -x "$p" ] && { PY="$p"; break; }; done
NODE=""; n="$(command -v node || true)"
if [ -n "$n" ] && [ "$("$n" -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)" -ge 22 ] && command -v npm >/dev/null; then NODE="$n"; fi
FOUND_MODEL=""
if [ -n "$MODEL" ]; then is_model "$MODEL" || stop "no speech model in $MODEL"; FOUND_MODEL="$(cd "$MODEL" && pwd)"
else for d in "${HF_HOME:-$HOME/.cache/huggingface}"/hub/models--Systran--faster-whisper-small/snapshots/*; do is_model "$d" && { FOUND_MODEL="$d"; break; }; done; fi

# the parts, in MB. Downloads are measured; the space on disk is an estimate on a Mac.
DOWN=0; DISK=0
row() { printf "  %-38s %10s %10s   %s\n" "$1" "$2" "$3" "$4"; }
part() { # name, download, disk, reason to skip
  if [ -n "$4" ]; then row "$1" - - "$4"; else row "$1" "$2 MB" "$3 MB" ""; DOWN=$((DOWN+$2)); DISK=$((DISK+$3)); fi; }
here() { [ -e "$1" ] && echo "already installed by SMS" || true; }
echo; echo "Social Media Salvager"; echo "Capture once. Decide what it's worth."; echo
row Part Download "On disk" ""
part "Setup helper (uv)" 15 40 "$(here "$TOOLS/uv")"
part "Python 3.12" 23 70 "${PY:+found, skipping}$([ -z "$PY" ] && here "$APP/python")"
part "Capture and speech packages" 97 400 "$(here "$APP/venv/bin/social-media-salvager")"
part "Speech model (Whisper small)" 486 486 "${FOUND_MODEL:+found, skipping}$([ -z "$FOUND_MODEL" ] && here "$APP/models/small/model.bin")"
part "Node (runs the page reader)" 59 200 "${NODE:+found, skipping}$([ -z "$NODE" ] && here "$TOOLS/node/bin/node")"
part "Defuddle (reads web pages)" 3 12 "$(here "$TOOLS/defuddle/node_modules/defuddle/dist/cli.js")"
row "Text on screen" - - "macOS reads it, nothing to install"
row Total "$DOWN MB" "$DISK MB" ""
echo; echo "  It all goes into $APP"
echo "  It also adds the command to ~/.local/bin."
echo "  To remove everything later: social-media-salvager --uninstall"; echo
if [ -n "$PLAN" ]; then echo "That is the plan. Nothing was downloaded or changed."; exit 0; fi
if [ -z "$YES" ]; then
  read -r -p "Download and install? (yes / no) " a
  case "$a" in y|Y|yes|YES|Yes) ;; *) echo "Nothing was downloaded or changed."; exit 0 ;; esac
fi

get() { # url, file, sha256
  [ -f "$2" ] || { curl --fail --location --silent --show-error --proto '=https' --proto-redir '=https' --retry 3 -o "$2.part" "$1" || stop "could not download $1"; mv "$2.part" "$2"; }
  [ "$(shasum -a 256 "$2" | cut -d' ' -f1)" = "$3" ] || { rm -f "$2"; stop "$1 is not the file expected (checksum)"; }
}
mkdir -p "$TOOLS" "$TMP"; echo "The uninstaller removes this folder." > "$APP/installed-by-sms"
VPY="$APP/venv/bin/python"
[ -x "$VPY" ] && "$VPY" -m salvager --stop >/dev/null 2>&1 || true

if [ ! -x "$TOOLS/uv" ]; then
  echo "Setup helper ..."; get "https://github.com/astral-sh/uv/releases/download/0.14.0/$UV.tar.gz" "$TMP/uv.tgz" "$UVH"
  tar -xzf "$TMP/uv.tgz" -C "$TMP"; cp "$TMP/$UV/uv" "$TOOLS/uv"
fi
export UV_PYTHON_INSTALL_DIR="$APP/python" UV_CACHE_DIR="$TMP/uv-cache" UV_NO_CONFIG=1 UV_LINK_MODE=copy
echo "Python ..."
if [ -z "$PY" ]; then "$TOOLS/uv" python install 3.12 --no-bin --quiet || stop "Python did not install"; fi
"$VPY" -c 'print(1)' >/dev/null 2>&1 || "$TOOLS/uv" venv --clear --quiet --python "${PY:-3.12}" "$APP/venv" || stop "Python did not install"
echo "Packages ..."
"$TOOLS/uv" pip install --quiet --python "$VPY" --require-hashes --only-binary :all: -r "$SRC/requirements.lock" || stop "the packages did not install"
"$TOOLS/uv" pip install --quiet --python "$VPY" --no-deps --reinstall-package social-media-salvager "$SRC" || stop "Social Media Salvager did not install"

if [ -z "$NODE" ] && [ ! -x "$TOOLS/node/bin/node" ]; then
  echo "Node ..."; get "https://nodejs.org/dist/v26.15.1/$ND.tar.gz" "$TMP/node.tgz" "$NDH"
  tar -xzf "$TMP/node.tgz" -C "$TMP"; rm -rf "$TOOLS/node"; mv "$TMP/$ND" "$TOOLS/node"
fi
if [ ! -f "$TOOLS/defuddle/node_modules/defuddle/dist/cli.js" ]; then
  echo "Page reader ..."; mkdir -p "$TOOLS/defuddle"; cp "$SRC/page-reader/"package*.json "$TOOLS/defuddle/"
  ( cd "$TOOLS/defuddle"; [ -n "$NODE" ] || export PATH="$TOOLS/node/bin:$PATH"
    npm ci --ignore-scripts --no-audit --no-fund --no-update-notifier --loglevel=error --cache "$TMP/npm-cache" ) || stop "the page reader did not install"
fi
if [ -z "$FOUND_MODEL" ] && [ ! -f "$APP/models/small/model.bin" ]; then
  echo "Speech model (the big one; a few minutes on a normal connection) ..."; M="$APP/models/small"; mkdir -p "$M"
  U=https://huggingface.co/Systran/faster-whisper-small/resolve/536b0662742c02347bc0e980a01041f333bce120
  get $U/config.json "$M/config.json" b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828
  get $U/tokenizer.json "$M/tokenizer.json" fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab
  get $U/vocabulary.txt "$M/vocabulary.txt" 34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913
  get $U/model.bin "$M/model.bin" 3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671
fi

mkdir -p "$HOME/.local/bin"
ln -sf "$APP/venv/bin/social-media-salvager" "$HOME/.local/bin/social-media-salvager"
S=social-media-salvager
if ! command -v sms >/dev/null || [ -L "$HOME/.local/bin/sms" ]; then ln -sf "$APP/venv/bin/social-media-salvager" "$HOME/.local/bin/sms"; S=sms; fi
[ -z "$MODEL" ] || "$VPY" -c 'import sys; from salvager import config as c; x = c.load(); x.data["speech"]["model_dir"] = sys.argv[1]; c.save(x)' "$FOUND_MODEL"
rm -rf "$TMP"
echo; echo "Installed. Space used: $(du -sh "$APP" | cut -f1)"
if [ -n "$NOSETUP" ]; then echo "Setup comes next: $HOME/.local/bin/social-media-salvager --setup"
elif [ -n "$YES" ]; then "$VPY" -m salvager --setup --defaults; else "$VPY" -m salvager --setup; fi
case ":$PATH:" in *":$HOME/.local/bin:"*) echo; echo "Type: $S" ;;
  *) echo; echo "Add this line to ~/.zshrc, open a new terminal, then type: $S"; echo '  export PATH="$HOME/.local/bin:$PATH"' ;; esac
