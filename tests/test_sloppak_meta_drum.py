"""extract_meta() must surface a Drums arrangement for packs whose editor
stripped the drum arrangement down to a top-level `drum_tab` (feedBack#1027).

The player's arrangement picker (post-#1017) synthesises a Drums placeholder
when a `drum_tab` is present with no drum arrangement, but the library scanner
path (`extract_meta`) reads only `manifest["arrangements"]`. A drum+bass pack
indexes with no drum arrangement — the library and the picker disagreed. This
pins the reader-side fix: extract_meta appends a metadata-only Drums entry when
the manifest opts into a drum_tab and no arrangement entry is drum-named.
"""

from __future__ import annotations

from pathlib import Path

import yaml

import sloppak as sloppak_mod


def _write_manifest(root: Path, manifest: dict, with_drum_tab_file: bool = True) -> Path:
    """Build a directory-form sloppak carrying only a manifest.yaml.

    extract_meta reads the manifest alone, so the arrangement .json files are
    not required — the manifest's `arrangements[]` descriptors are what matter.
    The tmp_path leaf name keeps each sloppak filename unique per test, avoiding
    the module-level source-dir cache being poisoned across tests.
    """
    pak = root / f"{root.name}.sloppak"
    pak.mkdir()
    (pak / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    if with_drum_tab_file:
        (pak / "drum_tab.json").write_text(
            '{"version": 1, "name": "Drums", "hits": [{"t": 0.5, "p": "kick", "v": 110}]}'
        )
    return pak


def _arrangement_names(pak: Path) -> list[str]:
    return [a["name"] for a in sloppak_mod.extract_meta(pak)["arrangements"]]


# ── The fix: drum_tab present, no drum-named arrangement ─────────────────────

def test_drum_bass_pack_surfaces_drums_in_meta(tmp_path: Path):
    """A bass + drum_tab pack (drum arrangement stripped on save) must advertise
    a Drums arrangement in the library index."""
    manifest = {
        "title": "Drum Bass",
        "artist": "Tester",
        "duration": 10.0,
        "arrangements": [
            {"id": "bass", "name": "Bass", "file": "arrangements/bass.json", "type": "bass"},
        ],
        "drum_tab": "drum_tab.json",
        "stems": [{"id": "full", "file": "stems/full.ogg"}],
    }
    pak = _write_manifest(tmp_path, manifest)
    names = _arrangement_names(pak)
    assert "Bass" in names
    assert "Drums" in names, (
        f"drum+bass pack with a drum_tab must surface Drums in the index, got {names}"
    )
    # Exactly one Drums entry — the placeholder must not be duplicated.
    assert names.count("Drums") == 1


def test_drum_only_pack_surfaces_drums_in_meta(tmp_path: Path):
    """A drum-only pack (no pitched arrangements) also surfaces Drums — matching
    the loader's drum-only synthetic placeholder."""
    manifest = {
        "title": "Drum Only",
        "artist": "Tester",
        "duration": 5.0,
        "arrangements": [],
        "drum_tab": "drum_tab.json",
        "stems": [],
    }
    pak = _write_manifest(tmp_path, manifest)
    names = _arrangement_names(pak)
    assert names == ["Drums"], f"drum-only pack must index a single Drums arrangement, got {names}"


# ── No double-append when a drum arrangement already exists ──────────────────

def test_no_duplicate_drums_when_type_drums_arrangement_present(tmp_path: Path):
    """If the manifest already carries a `type: drums` arrangement, extract_meta
    must not append a second Drums entry."""
    manifest = {
        "title": "Full Band",
        "artist": "Tester",
        "duration": 10.0,
        "arrangements": [
            {"id": "bass", "name": "Bass", "file": "arrangements/bass.json", "type": "bass"},
            {"id": "drums", "name": "Drums", "file": "arrangements/drums.json", "type": "drums"},
        ],
        "drum_tab": "drum_tab.json",
        "stems": [{"id": "full", "file": "stems/full.ogg"}],
    }
    pak = _write_manifest(tmp_path, manifest)
    names = _arrangement_names(pak)
    assert names.count("Drums") == 1, f"must not duplicate Drums, got {names}"


def test_no_duplicate_drums_when_drum_named_arrangement_present(tmp_path: Path):
    """A drum-named arrangement (keyword sniff, no explicit type) also counts as
    already advertising drums, so no placeholder is appended."""
    manifest = {
        "title": "Named Drums",
        "artist": "Tester",
        "duration": 10.0,
        "arrangements": [
            {"id": "bass", "name": "Bass", "file": "arrangements/bass.json", "type": "bass"},
            {"id": "kit", "name": "Drum Kit", "file": "arrangements/kit.json"},
        ],
        "drum_tab": "drum_tab.json",
        "stems": [{"id": "full", "file": "stems/full.ogg"}],
    }
    pak = _write_manifest(tmp_path, manifest)
    names = _arrangement_names(pak)
    # The existing "Drum Kit" entry already advertises drums, so the placeholder
    # must NOT be appended — there is no bare "Drums" entry in the index.
    assert "Drums" not in names, (
        f"a drum-named arrangement already exists — no Drums placeholder, got {names}"
    )


# ── No drum_tab, no placeholder ──────────────────────────────────────────────

def test_no_drums_without_drum_tab(tmp_path: Path):
    """A plain bass pack with no drum_tab must not invent a Drums arrangement."""
    manifest = {
        "title": "Bass Only",
        "artist": "Tester",
        "duration": 10.0,
        "arrangements": [
            {"id": "bass", "name": "Bass", "file": "arrangements/bass.json", "type": "bass"},
        ],
        "stems": [{"id": "full", "file": "stems/full.ogg"}],
    }
    pak = _write_manifest(tmp_path, manifest, with_drum_tab_file=False)
    names = _arrangement_names(pak)
    assert names == ["Bass"], f"no drum_tab means no Drums arrangement, got {names}"


def test_blank_drum_tab_string_does_not_surface_drums(tmp_path: Path):
    """A blank/whitespace `drum_tab:` value is treated as absent (matching the
    loader), so no placeholder is appended."""
    manifest = {
        "title": "Blank Tab",
        "artist": "Tester",
        "duration": 10.0,
        "arrangements": [
            {"id": "bass", "name": "Bass", "file": "arrangements/bass.json", "type": "bass"},
        ],
        "drum_tab": "   ",
        "stems": [{"id": "full", "file": "stems/full.ogg"}],
    }
    pak = _write_manifest(tmp_path, manifest, with_drum_tab_file=False)
    names = _arrangement_names(pak)
    assert names == ["Bass"], f"blank drum_tab must not surface Drums, got {names}"
