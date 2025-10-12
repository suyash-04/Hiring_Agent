
import re

def extract_email_address(sender_str):
    """Extract the email address from a sender string like 'Name <email@domain.com>'."""
    match = re.search(r'<(.+?)>', sender_str)
    return match.group(1) if match else sender_str.strip()