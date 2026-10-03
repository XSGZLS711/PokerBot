"""Development-only overrides (NOT shipped in the upload; tools/package.py skips this file).

POKERBOT_TUNE="key=val,key=val"  overrides entries of params.P for experiments
POKERBOT_DEBUG=1                 prints each decision and thinking time to stderr
"""

import os


def apply(params):
    for item in filter(None, os.environ.get("POKERBOT_TUNE", "").split(",")):
        key, value = item.split("=")
        if key in params:
            params[key] = float(value)
    if os.environ.get("POKERBOT_DEBUG"):
        params["debug"] = 1.0
