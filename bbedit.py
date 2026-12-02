#!/usr/bin/python3

import os
import re
import sys
import shlex
import ipaddress
import posixpath
import subprocess

from urllib.parse import quote


BBEDIT = "/Applications/BBEdit.app/Contents/Helpers/bbedit_tool"

SUPPORTED_COMMANDS = {
    "cat", "nano", "vi", "vim", "nvim",
    "view", "less", "more", "edit", "bbedit"
}


def get_selected_text(arguments):
    """
    Read selected text from arguments or macOS clipboard.
    """

    if arguments:
        return " ".join(arguments).strip()

    return subprocess.check_output(
        ["/usr/bin/pbpaste"],
        text=True
    ).strip()


def parse_selection(selected_text):
    """
    Extract username, hostname, IP, working directory
    and command from the selected terminal text.
    """

    # Remove ANSI terminal color codes
    selected_text = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]",
        "",
        selected_text
    ).strip()

    pattern = (
        r"^\[(?P<user>[^@\s]+)"
        r"@(?P<hostname>[^\s]+)"
        r"\s+\((?P<address>[^)]+)\)"
        r"\s+(?P<cwd>[^\r\n]+?)\]"
        r"\s*[$#]?\s*"
        r"(?P<command>[^\r\n]+)$"
    )

    match = re.fullmatch(pattern, selected_text)

    if not match:
        raise ValueError(
            "Invalid selection. Select the complete "
            "terminal prompt and command."
        )

    user = match.group("user")
    hostname = match.group("hostname")
    cwd = match.group("cwd").strip()
    command = match.group("command").strip()

    # Extract IPv4 address from inside parentheses
    ip_match = re.search(
        r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])",
        match.group("address")
    )

    if not ip_match:
        raise ValueError("No IPv4 address found.")

    ip = str(ipaddress.IPv4Address(ip_match.group()))

    return user, hostname, ip, cwd, command


def extract_filename(command):
    """
    Remove supported editor commands and optional sudo.
    Preserve the actual filename.
    """

    parts = shlex.split(command)

    if parts and parts[0] == "sudo":
        parts.pop(0)

    if parts and parts[0] in SUPPORTED_COMMANDS:
        parts.pop(0)

    if parts and parts[0] == "--":
        parts.pop(0)

    if len(parts) != 1 or parts[0].startswith("-"):
        raise ValueError(
            "Select a command containing exactly one file path."
        )

    return parts[0]


def get_remote_home(user, ip):
    """
    Detect the actual home directory on the remote server.
    Only needed for paths containing ~.
    """

    host_key_checking = os.environ.get("BBEDIT_STRICT_HOST_KEY_CHECKING", "yes")
    if host_key_checking not in {"yes", "accept-new"}:
        raise ValueError("BBEDIT_STRICT_HOST_KEY_CHECKING must be yes or accept-new.")

    result = subprocess.run(
        [
            "/usr/bin/ssh",
            "-o", "BatchMode=yes",
            "-o", "ConnectTimeout=8",
            "-o", f"StrictHostKeyChecking={host_key_checking}",
            "--",
            f"{user}@{ip}",
            'printf "%s\\n" "$HOME"'
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15
    )

    home = result.stdout.strip()

    if not home.startswith("/") or "\n" in home:
        raise ValueError(
            "Could not determine the remote home directory."
        )

    return home


def is_home_path(path):
    return path == "~" or path.startswith("~/")


def expand_home(path, home):
    """
    Expand ~ using the remote user's home directory.
    """

    if path == "~":
        return home

    if path.startswith("~/"):
        return posixpath.join(home, path[2:].lstrip("/"))

    return path


def resolve_file_path(user, ip, cwd, filename):
    """
    Resolve absolute, relative and home-directory paths.
    """

    # Case 1: Absolute filename
    if filename.startswith("/"):
        full_path = filename

    # Case 2: Filename relative to the remote home
    elif is_home_path(filename):
        home = get_remote_home(user, ip)
        full_path = expand_home(filename, home)

    # Case 3: Filename relative to current directory
    else:
        if filename.startswith("~"):
            raise ValueError("Named-user ~ paths are not supported.")

        if is_home_path(cwd):
            home = get_remote_home(user, ip)
            cwd = expand_home(cwd, home)

        if not cwd.startswith("/"):
            raise ValueError("Invalid remote working directory.")

        full_path = posixpath.join(cwd, filename)

    # Normalize duplicate slashes, ./ and ../
    full_path = posixpath.normpath(
        "/" + full_path.lstrip("/")
    )

    return full_path


def open_bbedit_with_sftp(selected_text, dry_run=False):

    user, hostname, ip, cwd, command = parse_selection(
        selected_text
    )

    filename = extract_filename(command)

    full_path = resolve_file_path(
        user,
        ip,
        cwd,
        filename
    )

    # Encode spaces and special characters in the URL
    encoded_path = quote(full_path, safe="/")
    encoded_user = quote(user, safe="")

    # Double slash indicates an absolute remote path
    sftp_url = (
        f"sftp://{encoded_user}@{ip}/{encoded_path}"
    )

    print("=" * 65)
    print("BBEdit Remote File")
    print("=" * 65)
    print(f"Username          : {user}")
    print(f"Hostname          : {hostname}")
    print(f"IP Address        : {ip}")
    print(f"Current Directory : {cwd}")
    print(f"Command           : {command}")
    print(f"Filename          : {filename}")
    print(f"Full Remote Path  : {full_path}")
    print(f"SFTP URL          : {sftp_url}")
    print("=" * 65)

    if dry_run:
        print("DRY RUN: BBEdit was not opened.")
        return

    subprocess.run(
        [BBEDIT, sftp_url],
        check=True
    )


def main():

    try:
        arguments = sys.argv[1:]

        dry_run = bool(
            arguments and arguments[0] == "--dry-run"
        )

        if dry_run:
            arguments.pop(0)

        selected_text = get_selected_text(arguments)

        if not selected_text:
            raise ValueError("No text selected.")

        open_bbedit_with_sftp(
            selected_text,
            dry_run=dry_run
        )

    except subprocess.CalledProcessError as error:
        print(f"ERROR: {error.stderr or error}")
        sys.exit(1)

    except (ValueError, OSError, subprocess.TimeoutExpired) as error:
        print(f"ERROR: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
