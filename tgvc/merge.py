"""Трёхстороннее слияние текстов построчно (база / наши / их)."""

from difflib import SequenceMatcher


def _sync_regions(base, a, b):
    am = SequenceMatcher(None, base, a, autojunk=False).get_matching_blocks()
    bm = SequenceMatcher(None, base, b, autojunk=False).get_matching_blocks()
    ia = ib = 0
    out = []
    while ia < len(am) and ib < len(bm):
        abase, amatch, alen = am[ia]
        bbase, bmatch, blen = bm[ib]
        i = max(abase, bbase)
        j = min(abase + alen, bbase + blen)
        if i < j:
            asub = amatch + (i - abase)
            bsub = bmatch + (i - bbase)
            out.append((i, j, asub, asub + (j - i), bsub, bsub + (j - i)))
        if abase + alen < bbase + blen:
            ia += 1
        else:
            ib += 1
    out.append((len(base), len(base), len(a), len(a), len(b), len(b)))
    return out


def merge_lines(base: list[str], ours: list[str], theirs: list[str],
                ours_label: str = "наши", theirs_label: str = "их") -> tuple[list[str], int]:
    """Возвращает (строки результата, число конфликтов)."""
    result: list[str] = []
    conflicts = 0
    iz = ia = ib = 0
    for zmatch, zend, amatch, aend, bmatch, bend in _sync_regions(base, ours, theirs):
        a_chunk, b_chunk, z_chunk = ours[ia:amatch], theirs[ib:bmatch], base[iz:zmatch]
        if a_chunk or b_chunk or z_chunk:
            if a_chunk == b_chunk or b_chunk == z_chunk:
                result += a_chunk
            elif a_chunk == z_chunk:
                result += b_chunk
            else:
                conflicts += 1
                nl = lambda chunk: chunk + ["\n"] if chunk and not chunk[-1].endswith("\n") else chunk
                result.append(f"<<<<<<< {ours_label}\n")
                result += nl(a_chunk)
                result.append("=======\n")
                result += nl(b_chunk)
                result.append(f">>>>>>> {theirs_label}\n")
        result += base[zmatch:zend]
        iz, ia, ib = zend, aend, bend
    return result, conflicts


def is_text(data: bytes) -> bool:
    if b"\0" in data[:8192]:
        return False
    try:
        data.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False
