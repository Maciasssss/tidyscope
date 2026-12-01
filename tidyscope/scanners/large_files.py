"""The largest files and their types."""
from __future__ import annotations

import heapq

from ..i18n import _
from ..scanners.walk import walk_files


FILE_KINDS = {
    _("obraz płyty"): ".iso .img",
    _("instalator / program"): ".exe .msi .msix .appx",
    _("archiwum"): ".zip .rar .7z .tar .gz .xz .bz2",
    _("wideo"): ".mp4 .mkv .avi .mov .wmv .webm .m4v",
    _("audio"): ".mp3 .wav .flac .m4a .ogg .aac",
    _("zdjęcie / grafika"): ".jpg .jpeg .png .heic .raw .cr2 .nef .tif .tiff .psd .gif .webp",
    _("dysk maszyny wirtualnej"): ".vhd .vhdx .vmdk .vdi .qcow2",
    _("model AI"): ".safetensors .ckpt .gguf .pt .pth .onnx .bin .h5",
    _("kopia zapasowa"): ".bak .backup",
    _("zrzut pamięci"): ".dmp .mdmp",
    _("log"): ".log .etl",
    _("dokument"): ".pdf .docx .doc .pptx .xlsx",
    _("poczta Outlook"): ".pst .ost",
}


EXT_TO_KIND = {ext: kind for kind, exts in FILE_KINDS.items() for ext in exts.split()}


KIND_INFO = {  # file type -> (risk, what happens)
    _("zrzut pamięci"): ("safe", _("Nic ważnego — to zapis pamięci po awarii programu, potrzebny tylko do diagnozy.")),
    _("log"): ("safe", _("Nic ważnego — to dziennik działania programu.")),
    _("instalator / program"): ("check", _("Jeśli program jest już zainstalowany, instalator nie jest potrzebny. "
                                      "Jeśli to program „przenośny” (bez instalacji), przestanie działać.")),
    _("obraz płyty"): ("check", _("Zniknie obraz płyty (np. instalacja systemu albo gry). Zwykle da się go pobrać ponownie.")),
    _("archiwum"): ("check", _("Zniknie archiwum. Sprawdź, czy masz jego zawartość rozpakowaną.")),
    _("model AI"): ("check", _("Zniknie model AI. Zwykle da się go pobrać ponownie, ale bywa duży.")),
    _("kopia zapasowa"): ("check", _("Zniknie kopia zapasowa — upewnij się, że już jej nie potrzebujesz.")),
}


def find_large_files(root: str, limit: int, skip_system: bool, cancel, progress):
    heap: list = []
    for path, st in walk_files(root, skip_system, cancel, progress, _("Przeglądam")):
        item = (st.st_size, path, st.st_mtime, st.st_atime)
        if len(heap) < limit:
            heapq.heappush(heap, item)
        elif item[0] > heap[0][0]:
            heapq.heapreplace(heap, item)
    return sorted(heap, reverse=True)
