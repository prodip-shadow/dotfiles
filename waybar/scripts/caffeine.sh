#!/usr/bin/env bash
# Waybar Caffeine module: two-way sync with Noctalia caffeine + hypridle management.

set -euo pipefail

PID_FILE="/tmp/waybar-caffeine.pid"
LAST_STATE_FILE="/tmp/waybar-caffeine-sync.state"

is_legacy_active() {
    if [[ -f "$PID_FILE" ]]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            return 0
        fi
        rm -f "$PID_FILE"
    fi
    return 1
}

stop_legacy_inhibitor() {
    if [[ -f "$PID_FILE" ]]; then
        local pid
        pid=$(cat "$PID_FILE" 2>/dev/null || true)
        [[ -n "$pid" ]] && kill "$pid" 2>/dev/null || true
        rm -f "$PID_FILE"
    fi
}

noctalia_caffeine_state() {
    command -v noctalia >/dev/null 2>&1 || {
        echo "unavailable"
        return 0
    }

    local status_json
    status_json=$(noctalia msg status 2>/dev/null || true)
    if [[ -z "$status_json" ]]; then
        echo "unavailable"
        return 0
    fi

    local parsed
    parsed=$(python3 -c '
import json, sys

raw = sys.stdin.read().strip()
if not raw:
    print("unknown")
    sys.exit(0)

try:
    data = json.loads(raw)
except Exception:
    print("unknown")
    sys.exit(0)

TARGET_KEYS = {"caffeine", "caffeine_enabled", "caffeine_active", "caffeineEnabled", "caffeineActive"}

def find_caffeine(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in TARGET_KEYS:
                if isinstance(v, bool):
                    return "on" if v else "off"
                if isinstance(v, dict):
                    for sub in ("enabled", "active", "on", "state"):
                        if sub in v:
                            val = v[sub]
                            if isinstance(val, bool):
                                return "on" if val else "off"
                            if isinstance(val, str):
                                return "on" if val.lower() in ("on", "true", "enabled", "active", "1") else "off"
            if k == "inhibitors" and isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        s = " ".join(str(x).lower() for x in item.values())
                        if "caffeine" in s:
                            return "on"
                    elif isinstance(item, str) and "caffeine" in item.lower():
                        return "on"
        for v in obj.values():
            res = find_caffeine(v)
            if res is not None:
                return res
    elif isinstance(obj, list):
        for item in obj:
            res = find_caffeine(item)
            if res is not None:
                return res
    return None

res = find_caffeine(data)
print(res if res is not None else "unknown")
' <<< "$status_json" 2>/dev/null || echo "unknown")

    if [[ "$parsed" == "on" || "$parsed" == "off" ]]; then
        echo "$parsed"
        return 0
    fi

    if command -v systemd-inhibit >/dev/null 2>&1; then
        if systemd-inhibit --list --no-legend 2>/dev/null | grep -qiE 'noctalia.*idle|caffeine'; then
            echo "on"
            return 0
        fi
    fi

    echo "off"
}

sync_hypridle() {
    local target="$1"
    local force_resume="${2:-0}"
    local prev=""
    [[ -f "$LAST_STATE_FILE" ]] && prev=$(cat "$LAST_STATE_FILE" 2>/dev/null || true)

    if [[ "$target" == "on" ]]; then
        pkill -x hypridle 2>/dev/null || true
        echo "on" > "$LAST_STATE_FILE"
    else
        if [[ "$prev" == "on" || "$force_resume" == "1" ]]; then
            if command -v hypridle >/dev/null 2>&1 && ! pgrep -x hypridle >/dev/null 2>&1; then
                setsid -f hypridle >/dev/null 2>&1
            fi
        fi
        echo "off" > "$LAST_STATE_FILE"
    fi
}

toggle_caffeine() {
    local state
    state=$(noctalia_caffeine_state)

    if [[ "$state" != "unavailable" ]]; then
        stop_legacy_inhibitor
        noctalia msg caffeine-toggle >/dev/null 2>&1 || true
        local new_state
        new_state=$(noctalia_caffeine_state)
        if [[ "$new_state" == "$state" ]]; then
            if [[ "$state" == "on" ]]; then
                new_state="off"
            else
                new_state="on"
            fi
        fi
        sync_hypridle "$new_state" 1
        pkill -RTMIN+8 waybar 2>/dev/null || true
        return 0
    fi

    if is_legacy_active; then
        stop_legacy_inhibitor
        sync_hypridle "off" 1
    else
        pkill -x hypridle 2>/dev/null || true
        if command -v systemd-inhibit >/dev/null 2>&1; then
            systemd-inhibit --what=idle:sleep --who="Waybar Caffeine" --why="Keep screen awake" sleep infinity >/dev/null 2>&1 &
        else
            sleep infinity >/dev/null 2>&1 &
        fi
        echo $! > "$PID_FILE"
        echo "on" > "$LAST_STATE_FILE"
    fi
    pkill -RTMIN+8 waybar 2>/dev/null || true
}

if [[ "${1:-}" == "toggle" ]]; then
    toggle_caffeine
    exit 0
fi

state=$(noctalia_caffeine_state)

if [[ "$state" == "on" ]]; then
    sync_hypridle "on"
    printf '{"text":"󰅶","tooltip":"Caffeine: ON (Synced with Noctalia)","class":"active"}\n'
elif [[ "$state" == "off" ]]; then
    sync_hypridle "off"
    printf '{"text":"󰛊","tooltip":"Caffeine: OFF (Synced with Noctalia)","class":"inactive"}\n'
else
    if is_legacy_active; then
        printf '{"text":"󰅶","tooltip":"Caffeine: ON (Screen will stay awake)","class":"active"}\n'
    else
        printf '{"text":"󰛊","tooltip":"Caffeine: OFF (Click to keep screen awake)","class":"inactive"}\n'
    fi
fi
