"""Read-only installed catalogue check using the runtime's visibility gates."""
import sys
from pathlib import Path


def main(home, release):
    # Use the serving release's registry, including when control is newer.
    sys.path.insert(0, str(release))
    from ai_router import availability, catalogue, model_policy
    if hasattr(catalogue, 'installed_scope'):
        allowed, available, rows = catalogue.installed_scope(home)
        return 0 if catalogue.check(home / 'mixed-models.json', allowed=allowed,
                                    available=available, source=rows) else 1
    # Older serving releases restore their own in-memory model list.
    key, region = availability.current_key(home), availability.current_region(home)
    if key:
        availability.restore(home, 'openrouter', key, region)
    available = availability.effective_ids(home, key, region)
    return 0 if catalogue.check(
        home / 'mixed-models.json', allowed=model_policy.load(home)[2],
        available=available) else 1


if __name__ == '__main__':
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])))
