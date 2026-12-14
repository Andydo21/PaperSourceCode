"""Short or unusual numbered headings in heading_depth_audit_v2.txt, to read for false sections."""
import re
import sys

for line in open(sys.argv[1] if len(sys.argv) > 1 else 'heading_depth_audit_v2.txt', encoding='utf-8'):
    title = line.split('| ', 1)[1].strip()
    if re.match(r'\d', title) and (len(title.split()) <= 2 or re.search(r'[^\x00-\x7f]|[=<>$\\]', title)):
        print(line.strip()[:110])
