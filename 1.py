import re
import subprocess
import argparse
import os

def open_bbedit_with_sftp(selected_text):
    # Match the IP address and file path from the provided input
    match = re.search(r'\[.*\(([\w\d\s\.]+)\)\s.*\]\s+(.*)', selected_text)

    if match:
        # Extract the IP address
        raw_captured = match.group(1)
        ip_address = re.sub(r'\b\w*[a-zA-Z]+\w*\b', '', raw_captured).strip()

        # Extract the file path from the match
        file_path = match.group(2).strip()

        # Handle both relative and absolute paths
        if not os.path.isabs(file_path):
            # If the file path is relative, resolve it to an absolute path
            file_path = os.path.join(os.getcwd(), file_path)

        # Create the SFTP URL for BBEdit
        sftp_url = f"sftp://{ip_address}/{file_path}"
        ssh_command = f"ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null {ip_address}"

        # Run the BBEdit command
        bbedit_command = ["/usr/local/bin/bbedit", sftp_url]
        subprocess.run(bbedit_command)
        print(" ")

    else:
        print("Invalid selection. Could not parse IP and file path.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Open a file in BBEdit via SFTP.")
    parser.add_argument('selected_text', nargs='?', default=None, help='The selected text to extract the IP and file path from')
    args = parser.parse_args()

    if args.selected_text:
        selected_text = args.selected_text

        # Strip away common commands like cd, cat, nano, etc.
        final = selected_text.replace('cd', '').replace('cat', '').replace('nano', '').replace('vi', '').replace('vim', '').strip()

        # Call the function to open the file in BBEdit
        open_bbedit_with_sftp(final)
