'''
Applying speed presets: Safe / Normal / Fast set the delays, breaks and limits of config/settings.py together.
"custom" keeps the values from config/settings.py (and the dashboard's Setup) as they are.

Chosen in the dashboard's Run tab (APPLY_AND_PRAY_SPEED), or in a popup when the bot is started directly and `apply_speed = "ask"`.
'''
import os

SPEEDS: dict[str, dict] = {
    "safe": {
        "label": "Safe",
        "about": "slow, like a careful person: about 10-15 applications an hour, 30 a day",
        "delay_after_application": (8, 15), "delay_after_skipped_job": (3, 6), "delay_before_opening_job": (2, 5),
        "delay_between_form_pages": (1, 3), "delay_before_submit": (2, 5), "delay_between_result_pages": (3, 6),
        "delay_between_searches": (10, 20), "break_every_applications": 10, "break_minutes": (3, 6),
        "max_applications_per_hour": 15, "max_applications_per_day": 30,
    },
    "normal": {
        "label": "Normal",
        "about": "about 20-25 applications an hour, 50 a day",
        "delay_after_application": (3, 6), "delay_after_skipped_job": (0.5, 2), "delay_before_opening_job": (0.5, 1.5),
        "delay_between_form_pages": (0.5, 1.5), "delay_before_submit": (1, 2), "delay_between_result_pages": (1, 3),
        "delay_between_searches": (3, 8), "break_every_applications": 20, "break_minutes": (1, 2),
        "max_applications_per_hour": 25, "max_applications_per_day": 50,
    },
    "fast": {
        "label": "Fast",
        "about": "as fast as the pages load: up to 40 applications an hour, 80 a day. Higher risk of LinkedIn noticing",
        # Pauses where a person also pauses (after sending, a short break), almost none while only reading jobs
        "delay_after_application": (1, 3), "delay_between_form_pages": (0.2, 0.8), "delay_after_skipped_job": (0, 0.5),
        "delay_before_opening_job": (0, 0.5), "delay_before_submit": (0.5, 1), "delay_between_result_pages": (0.5, 1.5),
        "delay_between_searches": (1, 3), "break_every_applications": 30, "break_minutes": (0.5, 1),
        "max_applications_per_hour": 40, "max_applications_per_day": 80,
    },
}
CHOICES = ("safe", "normal", "fast", "custom")


def chosen_speed(setting: str) -> str:
    '''The speed for this run: the dashboard's choice, else `apply_speed` from the settings ("ask" stays "ask").'''
    value = (os.environ.get("APPLY_AND_PRAY_SPEED") or setting or "safe").strip().lower()
    return value if value in CHOICES or value == "ask" else "safe"


def apply_speed(namespace: dict, speed: str) -> str:
    '''Writes the preset's values into `namespace` (the bot's globals). Returns a line for the log.'''
    preset = SPEEDS.get(speed)
    if not preset:
        return (f'Speed: your own delays from the settings (after each application {namespace.get("delay_after_application")}s, '
                f'{namespace.get("max_applications_per_hour")} an hour, {namespace.get("max_applications_per_day")} a day)')
    for name, value in preset.items():
        if name not in ("label", "about"): namespace[name] = value
    return f'Speed: {preset["label"]} ({preset["about"]})'


def ask_text() -> str:
    return ("How fast should the bot apply?\n\n"
            + "\n".join(f"{p['label']}: {p['about']}." for p in SPEEDS.values())
            + "\nMy settings: your own delays from config/settings.py.\n\n"
            "Faster means more applications, but LinkedIn is more likely to notice. Start with Normal.")


BUTTONS = {"Safe": "safe", "Normal": "normal", "Fast": "fast", "My settings": "custom"}
