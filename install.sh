#!/bin/sh
set -eu
SKILL_NAME="manage-contract-performance-evidence-skill"
SOURCE_DIR="$(cd "$(dirname "$0")" && pwd)"
PLATFORM="codex"
CUSTOM_PATH=""
DRY_RUN=false
while [ "$#" -gt 0 ]; do
  case "$1" in
    --platform) PLATFORM="$2"; shift 2 ;;
    --path) CUSTOM_PATH="$2"; shift 2 ;;
    --dry-run) DRY_RUN=true; shift ;;
    -h|--help) echo "Usage: ./install.sh [--platform codex|claude-code|copilot|universal] [--path DIR] [--dry-run]"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done
if [ -n "$CUSTOM_PATH" ]; then TARGET_ROOT="$CUSTOM_PATH"; else
  case "$PLATFORM" in
    codex) TARGET_ROOT="${CODEX_HOME:-$HOME/.codex}/skills" ;;
    claude-code) TARGET_ROOT="$HOME/.claude/skills" ;;
    copilot) TARGET_ROOT="$HOME/.copilot/skills" ;;
    universal) TARGET_ROOT="$HOME/.agents/skills" ;;
    *) echo "Unsupported platform: $PLATFORM" >&2; exit 1 ;;
  esac
fi
TARGET="$TARGET_ROOT/$SKILL_NAME"
if [ -e "$TARGET" ]; then echo "Refusing to overwrite existing installation: $TARGET" >&2; exit 1; fi
if $DRY_RUN; then echo "Would install $SOURCE_DIR to $TARGET"; exit 0; fi
mkdir -p "$TARGET_ROOT"
cp -R "$SOURCE_DIR" "$TARGET"
echo "Installed $SKILL_NAME to $TARGET"
