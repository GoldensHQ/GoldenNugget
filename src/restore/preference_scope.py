"""Preference baselines shared by upload capture, pruning and injection."""

DAEMON_OVERRIDE_PATH = 'com.apple.xpc.launchd/disabled.plist'

# Hoisted out of ``is_preference_parent``: that predicate runs for every
# manifest row during prune, and rebuilding the mapping per row was pure
# overhead.
_PREFERENCE_PARENTS = {
    'HomeDomain': ('', 'Library', 'Library/Preferences'),
    'ManagedPreferencesDomain': ('', 'mobile', 'root'),
    'SystemPreferencesDomain': ('', 'FeatureFlags'),
    'DatabaseDomain': ('', 'com.apple.xpc.launchd'),
}


def is_preference_file(domain, path):
    if path.startswith('/'):
        path = path[1:]
    return ((domain == 'HomeDomain' and path.startswith('Library/Preferences/') and path.endswith('.plist'))
            or (domain == 'ManagedPreferencesDomain' and path.endswith('.plist'))
            or (domain == 'SystemPreferencesDomain' and path == 'FeatureFlags/Global.plist')
            or (domain == 'DatabaseDomain' and path == DAEMON_OVERRIDE_PATH))


def is_preference_parent(domain, path):
    return path in _PREFERENCE_PARENTS.get(domain, ())


def is_preference_upload(tree):
    """Whether a device upload name belongs to a preference file or directory.

    The pruning keep-set also retains preference parent directory rows
    (``is_preference_parent``); capture must accept the same rows or a
    restored file can be skipped because its directory chain is absent.
    """
    tree = tree.strip('/')
    for domain in ('HomeDomain', 'ManagedPreferencesDomain', 'SystemPreferencesDomain', 'DatabaseDomain'):
        if tree == domain:
            return is_preference_parent(domain, '')
        prefix = domain + '/'
        if tree.startswith(prefix):
            path = tree[len(prefix):]
            return (is_preference_file(domain, path)
                    or is_preference_parent(domain, path))
    for prefix, domain, relative_prefix in (
        ('Library/Preferences/', 'HomeDomain', 'Library/Preferences/'),
        ('Library/', 'HomeDomain', 'Library/'),
        ('Managed Preferences/', 'ManagedPreferencesDomain', ''),
        ('preferences/', 'SystemPreferencesDomain', ''),
        ('db/', 'DatabaseDomain', ''),
    ):
        root = prefix.rstrip('/')
        if tree == root:
            return is_preference_parent(domain, relative_prefix.rstrip('/'))
        if tree.startswith(prefix):
            path = relative_prefix + tree[len(prefix):]
            return (is_preference_file(domain, path)
                    or is_preference_parent(domain, path))
    return False
