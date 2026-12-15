"""A Windows System Restore point before big changes (uninstalling programs, Windows cleanup, program updates).

Needs administrator rights and System Protection turned on for the system drive. Windows allows one new restore
point per 24 hours by default – if one already exists, Windows keeps it and we say so instead of pretending.
"""
from __future__ import annotations

import datetime as dt

from .i18n import _
from .utils.proc import run_powershell

CREATE_PS = (
    "Checkpoint-Computer -Description 'TidyScope' -RestorePointType 'MODIFY_SETTINGS' -WarningAction SilentlyContinue; "
    "$p = Get-ComputerRestorePoint | Sort-Object SequenceNumber | Select-Object -Last 1; "
    "if ($p) { [Management.ManagementDateTimeConverter]::ToDateTime($p.CreationTime).ToString('yyyy-MM-dd HH:mm') }")


def describe_result(latest: str, now: dt.datetime | None = None) -> tuple[bool, str]:
    """(ok, message) from the time of the newest restore point after Checkpoint-Computer ran."""
    now = now or dt.datetime.now()
    try:
        when = dt.datetime.strptime(latest.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        return False, _("Windows nie utworzył punktu przywracania (sprawdź, czy Ochrona systemu jest włączona dla "
                        "dysku C:).")
    if now - when <= dt.timedelta(minutes=15):
        return True, _("Utworzono punkt przywracania systemu ({when}).").format(when=latest.strip())
    if now - when <= dt.timedelta(hours=24):
        return True, _("Windows ma już punkt przywracania z {when} — nowy można utworzyć raz na dobę, więc ten "
                       "posłuży do cofnięcia zmian.").format(when=latest.strip())
    return False, _("Windows nie utworzył nowego punktu przywracania (ostatni jest z {when}).").format(
        when=latest.strip())


def create() -> tuple[bool, str]:
    try:
        latest = run_powershell(CREATE_PS, timeout=600)
    except RuntimeError as exc:
        return False, str(exc)
    return describe_result(latest)
