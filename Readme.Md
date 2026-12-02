# Open a remote file in BBEdit from a terminal selection

Select one line containing the SSH prompt and a command with one filename, then choose **bbeditbysftp** from the application's **Services** menu. On this Mac the saved shortcut is **⌘B**. You can also copy the line and run `/usr/bin/python3 bbedit.py` from the project directory to use the clipboard.

```text
[root@server (192.0.2.10) /etc] cat hosts
[gagan@server (IPv4 192.0.2.10) /var/www]$ vim 'config/site settings.ini'
[deploy@server (192.0.2.10) ~/app]# sudo vi ../settings.ini
[ubuntu@server (192.0.2.10) /tmp] less ~/notes.txt
[ec2-user@server (192.0.2.10) /tmp] cat /etc/hosts
```

The parser uses the username from the prompt and the IPv4 address inside parentheses. The display hostname is used in diagnostics. Prompt endings `]`, `]$` and `]#` work, with optional spaces. If setting up your shell prompt on another system, use the same layout and put the full working directory or its `~` form before the closing bracket. Select the prompt and command without any output below it.

Use an absolute path, a path relative to the prompt directory, or `~/path`. Quote filenames with spaces or escape the spaces with backslashes. Supported commands are `cat`, `nano`, `vi`, `vim`, `nvim`, `view`, `less`, `more`, `edit`, and `bbedit`. You can also provide the filename directly. The selection supports one file, an optional bare `sudo` prefix, and an optional `--` separator. BBEdit connects as the prompt user and uses that user's filesystem permissions. Editor flags, shell expansions, pipes, and named-user paths like `~other/file` are outside this workflow. Paths are normalized lexically, so avoid `..` across symlinked directories.

The first example produces `sftp://root@192.0.2.10//etc/hosts`. Keep the two slashes after the host for absolute remote paths. Spaces and URL special characters in filenames are percent-encoded.

## Current Quick Action

The installed Quick Action is `~/Library/Services/bbeditbysftp.workflow`. It receives text from any application and has one **Run Shell Script** action using **/bin/bash** and **Pass input as arguments**. The script below is the installed action verbatim. The project copy in [automator/run-shell-script.sh](automator/run-shell-script.sh) uses `$HOME` so it can be pasted directly on a new Mac.

```bash
export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/usr/local/bin:/usr/local/sbin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

umask 077
LOG="$HOME/bbedit-debug.log"

/usr/bin/python3 -u \
  "/Users/gsingh/PycharmProjects/bbeditpython/bbedit.py" \
  "$@" > "$LOG" 2>&1

status=$?

if [ "$status" -ne 0 ]; then
    cat "$LOG" >&2
fi

exit "$status"
```

The log at `~/bbedit-debug.log` is overwritten on each run and may contain internal IPs, usernames, and paths. The umask protects newly created logs. The older `sftp via bbedit.workflow` export, if present locally, predates this action.

## SSH and AWS on this Mac

The Python helper calls `/usr/bin/ssh` in batch mode only when it needs to resolve the remote `~`. It defaults to `StrictHostKeyChecking=yes`, which requires a trusted key in the applicable host-key store. BBEdit opens the SFTP URL separately and uses its own SSH connection settings. Set host-key policy for that connection through the applicable SSH host entry and verify it in BBEdit.

The local SSH config has an AWS EC2 Instance Connect `open-tunnel` proxy. Some local entries specify `StrictHostKeyChecking no` and discard user host keys with `UserKnownHostsFile /dev/null`. The local `~/.ssh/known_hosts` exists, but its applicability depends on the host entry, port, and any host-key alias. For strict verification, use a persistent host-key file and verify the server fingerprint out of band before enrolling it. An interactive `ssh -o StrictHostKeyChecking=ask user@IP` from Terminal can enroll a verified key if the matching configuration writes to a persistent file.

To opt in to trust on first use for the Python home lookup, add `export BBEDIT_STRICT_HOST_KEY_CHECKING=accept-new` before the Python invocation in the Quick Action, or prefix a Terminal invocation with that variable. This automatically trusts unknown keys and rejects changed keys when keys are stored and checked. BBEdit's SFTP connection needs its own matching SSH configuration for this policy. See [OpenSSH host-key settings](https://man.openbsd.org/ssh_config#StrictHostKeyChecking).

The workflow adds Homebrew and standard macOS binary directories to PATH. AWS CLI was found at `/opt/homebrew/bin/aws`. If you use an SSM `aws ssm start-session` proxy, it also needs the [AWS Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-getting-started-enable-ssh-connections.html). The plugin was absent from the workflow PATH on this Mac. The installed config's EC2 Instance Connect proxy uses a different AWS CLI command. If BBEdit itself reports `aws: not found`, check the environment of its own SFTP connection and use the local AWS CLI's absolute path in the relevant proxy command if needed.

## Move to another Mac

1. Put the project at `~/PycharmProjects/bbeditpython` or edit the Python path in the workflow. Install BBEdit and ensure `/Applications/BBEdit.app/Contents/Helpers/bbedit_tool` and `/usr/bin/python3` are available. The Python script uses the standard library.
2. Restore the relevant local SSH host entries, approved credentials, and verified host keys through your normal secure transfer or enrollment process. Match the SSH entry against the **IP** in the selection. For AWS proxies, set up the local AWS CLI, the required profile or login, and the Session Manager plugin if using SSM.
3. In Automator, create a **Quick Action** that receives **text** in **any application**. Add **Run Shell Script**, set its shell to **/bin/bash**, select **as arguments**, and paste the project script. Save it as **bbeditbysftp**.
4. In **System Settings → Keyboard → Keyboard Shortcuts → Services**, assign a shortcut. Try the Services menu first if the terminal application intercepts the shortcut or the service is unavailable.
5. Run the offline checks below. Then choose a known readable file on a configured host for a manual BBEdit check.

## Offline checks

From the project directory, run these commands.

```bash
/usr/bin/python3 -B -m unittest discover -s tests -v
/bin/bash -n automator/run-shell-script.sh
/usr/bin/python3 -B bbedit.py --dry-run '[deploy@server (192.0.2.10) /var/www]$ cat "config/site settings.ini"'
```

Expect `sftp://deploy@192.0.2.10//var/www/config/site%20settings.ini`. Use an absolute filename or an absolute prompt directory with a relative filename for an offline dry run. Dry runs skip BBEdit and still resolve the remote home over SSH if the path requires it. The test suite mocks clipboard, SSH, and BBEdit calls.

If the selection is rejected, check for a single prompt line with an IPv4 address and one file path. If SSH reports host-key verification failure, check the key store for the exact destination or its configured alias. If SSH authentication fails during a home lookup, check that the necessary local credentials are accessible with batch mode. Check `~/bbedit-debug.log` for Python and proxy errors, and the BBEdit connection dialog for SFTP errors.
