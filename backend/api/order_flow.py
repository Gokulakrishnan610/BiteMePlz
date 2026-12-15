"""Made-to-order status steps (shop-defined), shared by serializers and views."""
import re

# Icon keys the app can draw (frontend: src/lib/orderStages.tsx)
ALLOWED_ICONS = {
    'check-circle', 'thumbs-up', 'chef-hat', 'cooking-pot', 'flame', 'soup', 'pizza', 'coffee',
    'utensils', 'hand-platter', 'timer', 'clock', 'package', 'package-check', 'shopping-bag',
    'bell', 'bell-ring', 'bike', 'truck', 'map-pin', 'sparkles', 'smile',
}
MAX_STAGES = 10
MAX_LABEL = 40

DEFAULT_STAGES = [
    {'key': 'accepted', 'label': 'Order accepted', 'icon': 'check-circle'},
    {'key': 'cooking', 'label': 'Started cooking', 'icon': 'chef-hat'},
    {'key': 'ready', 'label': 'Food ready for pickup', 'icon': 'bell-ring'},
]


def clean_stages(raw):
    """Validate and normalise a list of steps. Raises ValueError with a readable message."""
    if raw in (None, ''):
        return []
    if not isinstance(raw, list):
        raise ValueError('Status steps must be a list.')
    if len(raw) > MAX_STAGES:
        raise ValueError(f'At most {MAX_STAGES} status steps.')
    out, used = [], set()
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ValueError('Invalid status step.')
        label = str(item.get('label') or '').strip()
        if not label:
            raise ValueError(f'Status step {i + 1} needs a name.')
        if len(label) > MAX_LABEL:
            raise ValueError(f'Status step names can be at most {MAX_LABEL} characters.')
        icon = str(item.get('icon') or '').strip()
        if icon not in ALLOWED_ICONS:
            icon = 'check-circle'
        key = re.sub(r'[^a-z0-9]+', '-', str(item.get('key') or label).lower()).strip('-')[:30] or f'step-{i + 1}'
        base, n = key, 2
        while key in used:
            key = f'{base}-{n}'
            n += 1
        used.add(key)
        out.append({'key': key, 'label': label, 'icon': icon})
    return out
