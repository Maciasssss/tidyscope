"""The texts around deleting: the confirmation question (what exactly will happen) and the report afterwards.

Kept apart from the controller (single responsibility): App decides *when* to ask and runs the deletion; this module
only knows *what to say*. Plain functions of their inputs – easy to test without a window.
"""
from __future__ import annotations

import os

from ..config import DELETE_LOG, PIP_RESTORE
from ..i18n import _
from ..models import Mode
from ..utils.format import human, plural, shorten


def deletion_question(rows: list[dict], recycle: bool, admin: bool, hidden: int = 0) -> tuple[str, bool]:
    """(the question, whether it's a big change that deserves a restore point first)."""
    n, total = len(rows), sum(r.get("size") or 0 for r in rows)
    to_bin = recycle
    modes = {r.get("mode", "whole") for r in rows}
    how = []
    if "contents" in modes:
        how.append(_("Cache i pliki tymczasowe zostaną usunięte od razu (bez Kosza) — programy odtworzą je same."))
    if "whole" in modes:
        how.append(_("Pliki i foldery trafią do Kosza — w razie pomyłki możesz je stamtąd przywrócić.") if to_bin else
                   _("UWAGA: opcja Kosza jest wyłączona — pliki i foldery zostaną usunięte NA ZAWSZE."))
    if "command" in modes:
        how.append(_("Uruchomię polecenia: ") + "; ".join(
            " ".join([os.path.basename(r["command"][0]), *r["command"][1:]]) for r in rows if r.get("command")))
    if any(r.get("mode") == Mode.UNINSTALL and not r.get("uninstall_url") for r in rows):
        how.append(_("Uruchomię deinstalatory programów — każdy może pokazać własne okno i zapytać o potwierdzenie. "
                     "Programów nie da się przywrócić z Kosza (trzeba je zainstalować ponownie)."))
    silent = [r["title"] for r in rows if r.get("mode") == Mode.UNINSTALL and r.get("silent")]
    if silent:
        how.append(_("UWAGA: te deinstalatory nie pytają o nic — zaczną usuwać od razu: ") + ", ".join(silent[:6]))
    launchers = sorted({r.get("source") or "?" for r in rows if r.get("uninstall_url")})
    if launchers:
        how.append(_("Gry przekażę do odinstalowania aplikacji {names} — odinstalujesz je w jej oknie (zapyta o "
                     "potwierdzenie).").format(names=", ".join(launchers)))
    if modes & {"pip", "npm"}:
        how.append(_("Pakiety odinstaluję (pip / npm). Ich lista trafi do {name} — przywrócisz je jednym kliknięciem "
                     "w zakładce Historia.").format(name=PIP_RESTORE.name))
        needed = [r["pkg"] for r in rows if r.get("pkg", {}).get("required_by")]
        if needed:
            how.append(_("Potrzebują ich inne pakiety: ") + "; ".join(
                f"{p['name']} ← {', '.join(p['required_by'][:2])}" for p in needed[:4]))
    # uninstalling programs and Windows commands can't be undone from the Recycle Bin → offer a restore point
    big_change = any((r.get("mode") == Mode.UNINSTALL and not r.get("uninstall_url")) or r.get("mode") == "command"
                     for r in rows)
    if big_change and not admin:
        how.append(_("Wskazówka: w trybie administratora TidyScope zaproponuje przed takimi zmianami punkt "
                     "przywracania systemu."))
    careful = [r for r in rows if r.get("risk") == "careful"]
    lines = [f"• {shorten(r['title'], 110)}" for r in rows[:10]]
    if n > 10:
        lines.append(_("… i jeszcze {value}").format(value=n - 10))
    msg = (_("Usunąć {n} {word} o łącznym rozmiarze {size}?\n\n").format(
        n=n, word=plural(n, 'pozycję', 'pozycje', 'pozycji'), size=human(total)) + "\n".join(lines) + "\n\n"
        + "\n".join(how))
    if careful:
        msg += (_("\n\nUWAGA: {count} {word} na czerwono (Ostrożnie). Upewnij się, że ich nie potrzebujesz.").format(
            count=len(careful), word=plural(len(careful), 'pozycja jest oznaczona', 'pozycje są oznaczone',
                                            'pozycji jest oznaczonych')))
    if hidden:
        msg += (_("\n\nUWAGA: {hidden} z zaznaczonych {word} przez wyszukiwanie — nie widzisz ich teraz na liście, a "
                  "też zostaną usunięte.").format(hidden=hidden, word=plural(
                      hidden, 'pozycji jest ukryta', 'pozycji jest ukrytych', 'pozycji jest ukrytych')))
    return msg, big_change


def deletion_report(res) -> str:
    """What happened – shown after the deletion (res: deletion.DeletionReport)."""
    failed = len(res.failed)
    if res.to_bin:
        text = _("Przeniesiono do Kosza. Miejsce zwolni się po opróżnieniu Kosza.")  # to_bin: at least one item is there
    elif res.handed_over and not res.freed:
        text = _("Przekazano do odinstalowania — dokończ w oknie aplikacji.")
    else:
        text = _("Gotowe. Zwolniono {size}.").format(size=human(res.freed))
    if res.cancelled:
        text = _("Przerwano na Twoją prośbę.") + " " + text
        if res.not_started:
            text += _("\n\nNie zacząłem usuwać: {count} {word}.").format(count=res.not_started, word=plural(
                res.not_started, 'element', 'elementy', 'elementów'))
        if res.interrupted:
            text += _("\n\nPrzerwane w połowie: ") + ", ".join(shorten(str(p), 90) for p in res.interrupted[:5])
    if res.left_running:
        text += _("\n\nPrzestałem czekać, ale te deinstalatory nadal działają — dokończ albo anuluj w ich oknie: ") + \
            ", ".join(res.left_running[:6])
    if res.no_copy:
        text += _("\n\nZostawiłem {count} {word}, bo kopia, która miała zostać, zniknęła albo się zmieniła:\n").format(
            count=len(res.no_copy), word=plural(len(res.no_copy), 'plik', 'pliki', 'plików')) + "\n".join(res.no_copy[:5])
    if res.now_needed:
        text += _("\n\nZostawiłem {count} {word}, bo od czasu szukania coś się w nich zmieniło (folder nie jest już "
                  "pusty albo skrót znów działa):\n").format(
            count=len(res.now_needed), word=plural(len(res.now_needed), 'element', 'elementy', 'elementów')) + \
            "\n".join(res.now_needed[:5])
    if res.handed_over:
        text += _("\n\nPrzekazano do odinstalowania (dokończ w oknie aplikacji; miejsce zwolni się, gdy ona "
                  "skończy): ") + ", ".join(f"{name} ({src})" for name, src in res.handed_over[:6])
    if res.not_removed:
        text += _("\n\nDeinstalator się zakończył, ale te programy nadal są na dysku (może anulowano "
                  "deinstalację) — nie liczę ich jako usuniętych: ") + ", ".join(res.not_removed[:6])
    if failed:
        text += (_("\n\nPominięto {failed} {word} — były w użyciu albo brakowało uprawnień (to normalne np. dla "
                   "plików tymczasowych).").format(failed=failed, word=plural(
                       failed, 'element', 'elementy', 'elementów')))
    if res.skipped:
        text += _("\n\nNie ruszyłem {count} chronionych elementów.").format(count=len(res.skipped))
    if res.critical:
        text += (_("\n\nNie ruszyłem {count} miejsc systemowych (dysk, Windows, folder konta, Program Files albo "
                   "pliki samego TidyScope) — tych program nie usuwa nigdy.").format(count=len(res.critical)))
    if res.backups:
        text += _("\n\nZapisałem listy pakietów usuniętych venv:\n") + "\n".join(res.backups[:5])
    if res.errors:
        text += _("\n\nNie udało się:\n") + "\n".join(res.errors[:3])
    text += _("\n\nWszystko zapisano w pliku {name}.").format(name=DELETE_LOG.name)
    return text
