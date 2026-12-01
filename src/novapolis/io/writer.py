"""Écriture des résultats (CSV / JSON) dans results/.

Règles communes :
- les dossiers parents sont créés au besoin ;
- ``math.inf`` s'écrit ``inf`` (pas de chemin) et ``-math.inf`` s'écrit ``-inf`` (circuit
  absorbant) : jamais un grand nombre fini ;
- un chemin (liste de sites) s'écrit ``A>B>C`` dans un CSV, reste une liste en JSON ;
- l'encodage est UTF-8, le séparateur ``,`` (comme les données d'entrée).

Responsable : Noam
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
from typing import Any, Iterable, Mapping

PATH_SEPARATOR = ">"


def format_value(value: Any) -> str:
    """Représentation texte d'une valeur pour un CSV (inf, -inf, chemins, booléens, flottants)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, float):
        if math.isnan(value):
            return "nan"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        return f"{value:.6g}" if abs(value) < 1e15 else repr(value)
    if isinstance(value, (list, tuple)):
        return PATH_SEPARATOR.join(str(x) for x in value)
    return str(value)


def write_csv(rows: Iterable[Mapping[str, Any]], path: str | Path, fieldnames: list[str] | None = None) -> Path:
    """Écrit une liste de dictionnaires en CSV et renvoie le chemin écrit.

    ``fieldnames`` fixe l'ordre des colonnes ; par défaut, l'ordre d'apparition des clés.
    Une table vide avec ``fieldnames`` donne un fichier avec seulement l'en-tête.
    """
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="raise")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: format_value(row.get(k)) for k in fieldnames})
    return path


def _json_safe(obj: Any) -> Any:
    if isinstance(obj, float) and (math.isinf(obj) or math.isnan(obj)):
        return format_value(obj)  # JSON n'a pas d'infini : on écrit la chaîne "inf" / "-inf"
    if isinstance(obj, Mapping):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        items = sorted(obj, key=str) if isinstance(obj, (set, frozenset)) else obj
        return [_json_safe(x) for x in items]
    return obj


def write_json(obj: Any, path: str | Path) -> Path:
    """Écrit ``obj`` en JSON indenté (UTF-8, accents conservés) et renvoie le chemin écrit."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(_json_safe(obj), f, ensure_ascii=False, indent=2)
        f.write("\n")
    return path


def format_table(
    rows: Iterable[Mapping[str, Any]],
    fieldnames: list[str] | None = None,
    max_rows: int | None = None,
    max_width: int | None = 70,
) -> str:
    """Table texte alignée pour l'affichage console (utilisée par cli.py).

    Les cellules plus longues que ``max_width`` caractères sont tronquées (``…``) ; ``None`` = jamais.
    """
    rows = list(rows)
    if fieldnames is None:
        fieldnames = []
        for row in rows:
            for key in row:
                if key not in fieldnames:
                    fieldnames.append(key)
    shown = rows if max_rows is None else rows[:max_rows]
    def cut(text: str) -> str:
        return text if max_width is None or len(text) <= max_width else text[: max_width - 1] + "…"

    cells = [[cut(format_value(r.get(k))) for k in fieldnames] for r in shown]
    widths = [max([len(h)] + [len(c[i]) for c in cells]) for i, h in enumerate(fieldnames)]
    lines = ["  ".join(h.ljust(w) for h, w in zip(fieldnames, widths))]
    lines.append("  ".join("-" * w for w in widths))
    lines += ["  ".join(c.ljust(w) for c, w in zip(row, widths)) for row in cells]
    if max_rows is not None and len(rows) > max_rows:
        lines.append(f"... ({len(rows) - max_rows} lignes de plus)")
    return "\n".join(lines)
