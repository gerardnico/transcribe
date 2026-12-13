import os
from typing import Optional, Sequence


def get_first_env(keys: Sequence[str], default: Optional[str] = None) -> Optional[str]:
    """
    Return the value of the first environment variable found in `keys`,
    matching names case-insensitively.

    Keys are checked in order and the search stops at the first one that is
    set to a non-empty value. If none are found, `default` is returned.
    """
    for key in keys:
        value = os.environ.get(key)
        if value:
            return value
        value = os.environ.get(key.lower())
        if value:
            return value
    return default
