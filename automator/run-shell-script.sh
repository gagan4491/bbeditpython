export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/local/sbin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

umask 077
LOG="$HOME/bbedit-debug.log"

/usr/bin/python3 -u \
  "$HOME/PycharmProjects/bbeditpython/bbedit.py" \
  "$@" > "$LOG" 2>&1

status=$?

if [ "$status" -ne 0 ]; then
    cat "$LOG" >&2
fi

exit "$status"
