class PreferenceKeyReset(bytes):
    """In-process reset request, resolved against a backup before delivery.

    ``changes`` optionally carries plist bytes of preference edits that must
    be merged onto the same baseline in the same delivery (a resettable tweak
    can remove one key while other tweaks write sibling keys in that file).
    The marker stays distinct from ``PreferenceNullify``: keyed removals
    preserve every key GoldenNugget does not own.
    """

    def __new__(cls, paths, changes=None):
        paths = tuple(sorted(set(tuple(path) for path in paths)))
        if not paths or any(not path or any(not isinstance(key, str) or not key
                                           for key in path) for path in paths):
            raise ValueError('Preference reset requires explicit key paths.')
        if changes is not None and not isinstance(changes, (bytes, bytearray)):
            raise TypeError('Preference reset changes must be plist bytes.')
        instance = super().__new__(cls, b'')
        instance.paths = paths
        instance.changes = bytes(changes) if changes is not None else None
        return instance


class PreferenceNullify(bytes):
    """Whole-file reset payload: a valid empty plist delivered verbatim.

    Unlike a keyed reset this never needs a backup baseline, so a reset still
    works when no apply record exists or the preference file was created by a
    tweak. The marker keeps duplicate merges and the injector from treating
    the empty dict as an unreadable/incomplete preference edit.
    """
